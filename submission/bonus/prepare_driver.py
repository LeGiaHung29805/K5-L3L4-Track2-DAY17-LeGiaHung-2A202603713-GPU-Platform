"""Fetch the same-version official NVIDIA notebook installer, verify Authenticode."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import shutil
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
URL = "https://us.download.nvidia.com/Windows/572.70/572.70-notebook-win10-win11-64bit-international-dch-whql.exe"
SIZE = 845036880


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(4 * 1024**2):
            digest.update(block)
    return digest.hexdigest()


def main():
    target = ROOT / "data/driver57270/572.70-notebook-win10-win11-64bit-international-dch-whql.exe"
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        pieces = target.parent / "chunks"
        pieces.mkdir(exist_ok=True)
        chunk_bytes = 8 * 1024**2
        ranges = [(i, start, min(SIZE - 1, start + chunk_bytes - 1))
                  for i, start in enumerate(range(0, SIZE, chunk_bytes))]

        def fetch(spec):
            index, start, end = spec
            piece = pieces / f"chunk_{index:04d}.bin"
            if piece.exists() and piece.stat().st_size == end - start + 1:
                return piece
            for attempt in range(3):
                try:
                    request = urllib.request.Request(URL, headers={"Range": f"bytes={start}-{end}"})
                    with urllib.request.urlopen(request, timeout=60) as response:
                        assert response.status == 206
                        assert response.headers["Content-Range"] == f"bytes {start}-{end}/{SIZE}"
                        data = response.read()
                    assert len(data) == end - start + 1
                    piece.write_bytes(data)
                    return piece
                except Exception:
                    if attempt == 2:
                        raise
            raise AssertionError("unreachable")

        with ThreadPoolExecutor(max_workers=4) as executor:
            jobs = [executor.submit(fetch, spec) for spec in ranges]
            for completed, future in enumerate(as_completed(jobs), 1):
                future.result()
                if completed % 8 == 0 or completed == len(jobs):
                    print(f"Verified range downloads {completed}/{len(jobs)}", flush=True)
        partial = target.with_suffix(".assembled")
        with partial.open("wb") as out:
            for index, start, end in ranges:
                out.write((pieces / f"chunk_{index:04d}.bin").read_bytes())
        assert partial.stat().st_size == SIZE
        partial.replace(target)
    assert target.stat().st_size == SIZE
    command = "$ErrorActionPreference='Stop'; $s=Get-AuthenticodeSignature -LiteralPath $args[0]; [pscustomobject]@{Status=[string]$s.Status; Subject=$s.SignerCertificate.Subject; Thumbprint=$s.SignerCertificate.Thumbprint; TimestampSubject=$s.TimeStamperCertificate.Subject} | ConvertTo-Json -Compress"
    # Pass the fixed path as an argument, not as interpolated PowerShell code.
    ps = ROOT / "data/driver57270/read_signature.ps1"
    ps.write_text(command + "\n", encoding="utf-8")
    # Use the same PowerShell7 family as the shell: inheriting its PSModulePath
    # into Windows PowerShell5.1 can break autoload of the Security module.
    shell = shutil.which("pwsh.exe")
    assert shell, "PowerShell7 is required for this preparation workflow"
    signature = json.loads(subprocess.check_output([shell, "-NoProfile", "-File", str(ps), str(target)], text=True))
    assert signature["Status"] == "Valid" and "NVIDIA Corporation" in signature["Subject"], signature
    result = {"prepared_utc": datetime.now(timezone.utc).isoformat(), "source_url": URL,
              "installer_path": target.relative_to(ROOT).as_posix(), "installer_bytes": SIZE,
              "installer_sha256": sha(target), "authenticode": signature,
              "target_driver": "572.70", "installation_performed": False,
              "source_documentation": "https://docs.nvidia.com/datacenter/tesla/driver-installation-guide/latest/windows.html",
              "script_sha256": sha(Path(__file__))}
    output = ROOT / "results/bonus/driver_setup/preparation.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    assert not output.exists()
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2), flush=True)


if __name__ == "__main__":
    main()
