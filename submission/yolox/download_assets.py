"""Download official YOLOX assets; keep large files outside the Git submission."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
URL = "https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0/yolox_tiny.pth"


def main():
    target = ROOT / "data/yolox/yolox_tiny.pth"
    if not target.exists():
        partial = target.with_suffix(".part")
        print("Downloading official weights...", flush=True)
        with urllib.request.urlopen(URL, timeout=120) as response, partial.open("wb") as out:
            while block := response.read(1024 * 1024):
                out.write(block)
        partial.replace(target)
    image = ROOT / "data/yolox/YOLOX/assets/dog.jpg"
    assets = []
    for path, url in [(target, URL), (image, "https://raw.githubusercontent.com/Megvii-BaseDetection/YOLOX/0.3.0/assets/dog.jpg")]:
        assets.append({"path": path.relative_to(ROOT).as_posix(), "url": url,
                       "bytes": path.stat().st_size, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    result = {"created_utc": datetime.now(timezone.utc).isoformat(),
              "source_tag": "0.3.0", "source_commit": "419778480ab6ec0590e5d3831b3afb3b46ab2aa3", "assets": assets}
    (ROOT / "results/yolox/assets.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2), flush=True)


if __name__ == "__main__":
    main()
