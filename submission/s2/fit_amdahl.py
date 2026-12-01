"""Fit Amdahl to the unchanged W1 scaling measurements using stdlib only.

Codex-assisted analysis, not another benchmark. Run at the repository root:
    python -m submission.s2.fit_amdahl
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path


def fit_serial_fraction(seconds):
    """Minimise squared error in T(n)/T(1), with 0 <= s <= 1.

    T(n)/T(1) = 1/n + s * (1 - 1/n), so the single coefficient
    has a closed-form least-squares solution before clipping to [0, 1].
    """
    if 1 not in seconds or len(seconds) < 2:
        raise ValueError("Need n=1 and at least one larger process count")
    if any(type(n) is not int or n < 1 or not math.isfinite(t) or t <= 0
           for n, t in seconds.items()):
        raise ValueError("Process counts and measured times must be positive")
    t1 = seconds[1]
    numerator = denominator = 0.0
    for n, t in seconds.items():
        coefficient = 1 - 1 / n
        numerator += coefficient * (t / t1 - 1 / n)
        denominator += coefficient * coefficient
    unconstrained = numerator / denominator
    return min(1.0, max(0.0, unconstrained)), unconstrained


def main():
    root = Path(__file__).resolve().parents[2]
    source = root / "results/s2/scale_w1_processes.json"
    raw = json.loads(source.read_text(encoding="utf-8"))
    seconds = {int(n): t for n, t in raw["seconds"].items()}
    s, unconstrained = fit_serial_fraction(seconds)
    rows = []
    for n in sorted(seconds):
        observed_ratio = seconds[n] / seconds[1]
        fitted_ratio = s + (1 - s) / n
        rows.append({"n": n, "seconds": seconds[n], "speedup": 1 / observed_ratio,
                     "efficiency": 1 / (observed_ratio * n),
                     "fitted_speedup": 1 / fitted_ratio,
                     "normalized_time_residual": observed_ratio - fitted_ratio})
    out = {
        "recorded_by": "Codex execution assistant",
        "kind": "derived fit; raw measurements unchanged",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "source": "results/s2/scale_w1_processes.json",
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "method": "unweighted least squares in T(n)/T(1), constrained to 0<=s<=1",
        "formula": "T(n)/T(1) = 1/n + s*(1-1/n)",
        "serial_fraction": s,
        "unconstrained_serial_fraction": unconstrained,
        "normalized_time_rmse": math.sqrt(sum(r["normalized_time_residual"] ** 2
                                                for r in rows) / len(rows)),
        "idealized_asymptotic_speedup": 1 / s if s > 0 else None,
        "rows": rows,
        "limitations": [
            "T(1) uses the process runner and includes startup/IPC.",
            "The fitted s includes effective overhead and is not pure algorithmic serial work.",
            "One measurement per n; no confidence interval; do not guarantee 1/s on other n.",
        ],
    }
    target = root / "results/s2/amdahl_fit.json"
    target.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8", newline="\n")
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
