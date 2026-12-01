"""Extract narrowly scoped historical driver-install evidence, without full OS logs."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess

from submission.bonus.paths import result_path

ROOT = Path(__file__).resolve().parents[2]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    current = subprocess.check_output(["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"], text=True).strip()
    assert current == "572.70", "This evidence extractor targets the observed driver; review for another machine"
    matches = []
    for path in sorted(Path("C:/Windows/INF").glob("setupapi.dev*.log")):
        original = path.read_bytes()
        text = original.decode("utf-16" if original.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8", errors="replace")
        boundaries = list(re.finditer(r"^>>>  \[", text, re.M))
        for index, boundary in enumerate(boundaries):
            end = boundaries[index + 1].start() if index + 1 < len(boundaries) else len(text)
            block = text[boundary.start():end]
            if ("32.0.15.7270" not in block or "[Exit status: SUCCESS]" not in block
                    or "NVIDIA GeForce RTX 3050 Ti Laptop GPU" not in block):
                continue
            first_line = text[:boundary.start()].count("\n") + 1
            excerpts = []
            for offset, line in enumerate(block.splitlines()):
                include = (line.startswith((">>>", "<<<")) or re.search(
                    r"^\s*cmd:|\{Setup Import Driver Package:|Provider: NVIDIA|Driver Version:|Signer Name\s*=|Registered driver package|\{Configure Driver: NVIDIA GeForce RTX 3050 Ti Laptop GPU", line))
                if include:
                    cleaned = re.sub(r" - PCI\\.*\]$", " - [DEVICE_INSTANCE_REDACTED]]", line)
                    cleaned = re.sub(r"C:\\Users\\[^\\]+", lambda _: r"C:\Users\[REDACTED]", cleaned, flags=re.I)
                    excerpts.append({"source_line": first_line + offset, "text": cleaned,
                                     "redacted": cleaned != line})
            matches.append({"source_file": path.as_posix(), "source_file_sha256": digest(original),
                            "section_sha256_utf8": digest(block.encode("utf-8")), "excerpt": excerpts})
    assert matches, "No matching successful historical installation found"
    inf = next(Path("C:/Program Files/NVIDIA Corporation/Installer2").glob("Display.Driver.*/nvaci.inf"))
    inf_bytes = inf.read_bytes()
    inf_text = inf_bytes.decode("utf-16" if inf_bytes.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8", errors="replace")
    driver_ver = next(line.strip() for line in inf_text.splitlines() if line.strip().lower().startswith("driverver"))
    result = {"collected_utc": datetime.now(timezone.utc).isoformat(), "driver_current": current,
              "script_sha256": digest(Path(__file__).read_bytes()), "historical_successful_installs": matches,
              "cached_inf": {"path": inf.as_posix(), "sha256": digest(inf_bytes), "DriverVer": driver_ver},
              "scope": "Historical Windows SetupAPI record of NVIDIA installer success on this local GPU; no driver install performed today",
              "limitations": "Log proves installation path, version, date and success, not the identity of the human who initiated it. TA determines whether historical evidence meets the self-install criterion.",
              "privacy": "Only relevant lines retained, with original line numbers and source hashes; PCI instance and user-home identity redacted; full machine log not published"}
    output = result_path("bonus/driver_install_evidence.json")
    assert not output.exists()
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2), flush=True)


if __name__ == "__main__":
    main()
