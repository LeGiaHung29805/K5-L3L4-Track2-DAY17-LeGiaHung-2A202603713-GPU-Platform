"""Allow reproduction into ignored data/ without overwriting published raw runs."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESULTS = (ROOT / os.environ.get("LAB_BONUS_RESULTS", "results")).resolve()


def result_path(relative):
    path = RESULTS / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    return path
