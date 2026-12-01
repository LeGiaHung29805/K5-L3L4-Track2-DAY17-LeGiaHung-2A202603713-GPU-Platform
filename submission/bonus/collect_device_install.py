"""Collect every current-session NVIDIA device-install block, including failures."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]


def main():
    source = Path("C:/Windows/INF/setupapi.dev.log")
    raw = source.read_bytes()
    text = raw.decode("utf-8", errors="replace")
    launch = json.loads((ROOT / "data/driver57270/uac_launch.json").read_text())
    start = datetime.fromisoformat(launch["launched_utc"].replace("Z", "+00:00")).astimezone()
    sections = []
    for match in re.finditer(r"^>>>  \[.*?(?=^>>>  \[|\Z)", text, re.M | re.S):
        block = match[0]
        if "nvaci" not in block.lower() and "VEN_10DE&DEV_25A0" not in block:
            continue
        stamp = re.search(r"Section start (\d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2}\.\d+)", block)
        if not stamp:
            continue
        when = datetime.strptime(stamp[1], "%Y/%m/%d %H:%M:%S.%f").replace(tzinfo=start.tzinfo)
        if when < start:
            continue
        first = text[:match.start()].count("\n") + 1
        excerpts = []
        for offset, line in enumerate(block.splitlines()):
            if line.startswith((">>>", "<<<")) or re.search(r"^\s*cmd:|already imported|Driver Version:|Install Device:|Install Device.*exit", line, re.I):
                clean = re.sub(r"PCI\\[^\s\]\"]+", "[DEVICE_INSTANCE_REDACTED]", line, flags=re.I)
                clean = re.sub(r"C:\\Users\\[^\\]+", lambda _: r"C:\Users\[REDACTED]", clean, flags=re.I)
                excerpts.append({"source_line": first + offset, "text": clean})
        sections.append({"section_start_local": stamp[1], "section_sha256_utf8": hashlib.sha256(block.encode()).hexdigest(),
                         "exit_success": "[Exit status: SUCCESS]" in block, "excerpt": excerpts})
    assert len(sections) >= 3 and any(s["exit_success"] for s in sections)
    result = {"collected_utc": datetime.now(timezone.utc).isoformat(), "session_started_utc": start.astimezone(timezone.utc).isoformat(),
              "source_file": source.as_posix(), "source_file_sha256": hashlib.sha256(raw).hexdigest(),
              "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "sections": sections,
              "driver_device_install_success_in_current_session": True,
              "scope": "Windows device-install stage success is distinct from NVIDIA post-install registry/CPL failure and PnPUtil no-op; preserve all matching sections"}
    target = ROOT / "results/bonus/driver_setup/windows_device_install.json"
    assert not target.exists()
    target.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
