"""Extract signed official package into data/ and hash the local install payload."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess

from submission.bonus.prepare_driver import sha

ROOT = Path(__file__).resolve().parents[2]


def main():
    prepared = json.loads((ROOT / "results/bonus/driver_setup/preparation.json").read_text())
    package = ROOT / prepared["installer_path"]
    assert sha(package) == prepared["installer_sha256"]
    extractor = ROOT / "data/driver57270/7zr.exe"
    extractor_hash = sha(extractor)
    assert extractor_hash == "256feca8e274e5da655e2a284fabafd9f554365eb164862089dacd4e8276d282"
    output = ROOT / "data/driver57270/extracted"
    output.mkdir(exist_ok=True)
    log = ROOT / "data/driver57270/extract.log"
    with log.open("w", encoding="utf-8") as stream:
        subprocess.run([str(extractor), "x", str(package), "-o" + str(output), "-y"],
                       stdout=stream, stderr=subprocess.STDOUT, check=True, timeout=300)
    setup = output / "setup.exe"
    assert setup.exists() and (output / "Display.Driver/nvaci.inf").exists()
    records = [{"path": p.relative_to(ROOT).as_posix(), "bytes": p.stat().st_size, "sha256": sha(p)}
               for p in sorted(output.rglob("*")) if p.is_file()]
    result = {"extracted_utc": datetime.now(timezone.utc).isoformat(), "source_installer_sha256": prepared["installer_sha256"],
              "extractor_url": "https://www.7-zip.org/a/7zr.exe", "extractor_sha256": extractor_hash,
              "script_sha256": sha(Path(__file__)), "setup_path": setup.relative_to(ROOT).as_posix(),
              "setup_sha256": sha(setup), "files": records,
              "scope": "Extraction only in project data/; no driver, services, PATH or registry installation"}
    path = ROOT / "results/bonus/driver_setup/extraction.json"
    assert not path.exists()
    path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: v for k, v in result.items() if k != "files"}, indent=2), flush=True)
    print("Files hashed:", len(records), flush=True)


if __name__ == "__main__":
    main()
