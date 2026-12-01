"""Explain the actual trailing-data warning using the PE certificate table."""
import hashlib
import json
from pathlib import Path
import re
import struct

ROOT = Path(__file__).resolve().parents[2]


def main():
    prepared = json.loads((ROOT / "results/bonus/driver_setup/preparation.json").read_text())
    package = ROOT / prepared["installer_path"]
    with package.open("rb") as stream:
        header = stream.read(16384)
        pe = struct.unpack_from("<I", header, 0x3C)[0]
        assert header[pe:pe + 4] == b"PE\0\0"
        optional = pe + 24
        magic = struct.unpack_from("<H", header, optional)[0]
        directories = optional + (112 if magic == 0x20B else 96)
        certificate_offset, certificate_bytes = struct.unpack_from("<II", header, directories + 4 * 8)
    text = (ROOT / "data/driver57270/extract.log").read_text(encoding="utf-8")
    archive_offset = int(re.search(r"^Offset = (\d+)", text, re.M)[1])
    archive_bytes = int(re.search(r"^Physical Size = (\d+)", text, re.M)[1])
    padding = certificate_offset - (archive_offset + archive_bytes)
    assert 0 <= padding <= 7
    assert certificate_offset + certificate_bytes == package.stat().st_size
    result = {"package_sha256": prepared["installer_sha256"], "authenticode_status": prepared["authenticode"]["Status"],
              "archive_offset": archive_offset, "archive_bytes": archive_bytes,
              "pe_certificate_offset": certificate_offset, "pe_certificate_bytes": certificate_bytes,
              "padding_bytes": padding, "trailing_warning_matches_pe_signature_table": True,
              "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    target = ROOT / "results/bonus/driver_setup/exe_tail.json"
    assert not target.exists()
    target.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
