"""Compare the identical frozen W1 workload with GIL on/off in Python 3.14t."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import sysconfig
import time

from submission.bonus.paths import result_path

ROOT = Path(__file__).resolve().parents[2]


def child(args):
    from lab.s2.workloads import w1_route_cost

    assert sys.version_info[:2] == (3, 14)
    assert sysconfig.get_config_var("Py_GIL_DISABLED") == 1
    gil = sys._is_gil_enabled()
    assert gil == bool(args.gil), "An import unexpectedly enabled the GIL"
    seeds = list(range(17, 17 + args.tasks))
    expected = [w1_route_cost(seed) for seed in seeds]
    rows = []
    modes = [0, 1, 2, 4]
    for repetition in range(args.repeats):
        order = modes[repetition:] + modes[:repetition]
        for workers in order:
            start = time.perf_counter()
            if workers == 0:
                actual = [w1_route_cost(seed) for seed in seeds]
            else:
                with ThreadPoolExecutor(max_workers=workers) as pool:
                    actual = list(pool.map(w1_route_cost, seeds))
            elapsed = time.perf_counter() - start
            assert actual == expected
            rows.append({"repetition": repetition, "threads": workers, "wall_s": elapsed, "correct": True})
    assert sys._is_gil_enabled() == gil
    medians = {str(n): statistics.median(r["wall_s"] for r in rows if r["threads"] == n) for n in modes}
    result = {"created_utc": datetime.now(timezone.utc).isoformat(), "python": sys.version,
              "executable_sha256": hashlib.sha256(Path(sys.executable).read_bytes()).hexdigest(),
              "gil_enabled_after_import_and_benchmark": gil, "Py_GIL_DISABLED": 1,
              "tasks": args.tasks, "steps_per_task": 800000, "repeats": args.repeats,
              "workload_sha256": hashlib.sha256((ROOT / "lab/s2/workloads.py").read_bytes()).hexdigest(),
              "result_sha256": hashlib.sha256(json.dumps(expected).encode()).hexdigest(),
              "includes_thread_pool_start_and_shutdown": True,
              "samples": rows, "median_s": medians,
              "speedup_vs_same_interpreter_sequential": {n: medians["0"] / v for n, v in medians.items()}}
    output = result_path(f"bonus/python314t_gil{args.gil}.json")
    assert not output.exists()
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ["python", "gil_enabled_after_import_and_benchmark", "median_s", "speedup_vs_same_interpreter_sequential"]}), flush=True)


def main(args):
    # uv also creates a version-alias junction (3.14 -> 3.14.x) on Windows.
    binaries = sorted({p.resolve() for p in (ROOT / "data/python").glob("cpython-3.14*freethreaded*/python.exe")})
    assert len(binaries) == 1, binaries
    binary = binaries[0]
    commands = []
    for gil in (1, 0):
        command = [str(binary), "-X", "utf8", "-X", f"gil={gil}", "-m", "submission.bonus.free_threading",
                   "--gil", str(gil), "--tasks", str(args.tasks), "--repeats", str(args.repeats)]
        commands.append(command)
        print("RUN", command, flush=True)
        subprocess.run(command, cwd=ROOT, check=True, timeout=240)
    on, off = [json.loads((result_path(f"bonus/python314t_gil{g}.json")).read_text()) for g in (1, 0)]
    assert on["result_sha256"] == off["result_sha256"]
    assert on["executable_sha256"] == off["executable_sha256"]
    result = {"created_utc": datetime.now(timezone.utc).isoformat(), "commands": commands,
              "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "cpu_logical": os.cpu_count(), "same_workload_results": True,
              "same_interpreter_binary": True,
              "free_vs_gil_enabled_speedup_by_threads": {n: on["median_s"][n] / off["median_s"][n] for n in on["median_s"]}}
    path = result_path("bonus/python314t_comparison.json")
    assert not path.exists()
    path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--gil", type=int, choices=[0, 1])
    parser.add_argument("--tasks", type=int, default=12)
    parser.add_argument("--repeats", type=int, default=3)
    options = parser.parse_args()
    (main if options.gil is None else child)(options)
