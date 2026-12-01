"""Audit CP3/CP4 evidence and run the original S2 public self-check.

Codex-assisted verifier. Does not rewrite predictions or raw lab results.
Run from the root: python -m submission.s2.verify_s2
"""
from __future__ import annotations

import ast
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess

from grader.evaluate import _s2
from lab.s2.trace import trace


ROOT = Path(__file__).resolve().parents[2]


def read(relative):
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def sha(relative):
    return hashlib.sha256((ROOT / relative).read_bytes()).hexdigest()


def git(*args):
    return subprocess.run(["git", "-c", f"safe.directory={ROOT.as_posix()}", *args],
                          cwd=ROOT, check=True, capture_output=True).stdout


def without_queue(source):
    tree = ast.parse(source)
    tree.body = [node for node in tree.body
                 if not isinstance(node, ast.FunctionDef) or node.name != "policy_queue"]
    return ast.dump(tree, include_attributes=False)


def main():
    frozen = []
    for line in (ROOT / "FROZEN.sha256").read_text().splitlines():
        expected, name = line.split(maxsplit=1)
        assert sha(name) == expected, name
        frozen.append(name)
    git("diff", "--exit-code", "0e3f49c", "--", "FROZEN.sha256", "run.py", "src", "grader")
    original_policy = git("show", "0e3f49c:lab/s2/policy.py").decode("utf-8")
    assert without_queue(original_policy) == without_queue(
        (ROOT / "lab/s2/policy.py").read_text(encoding="utf-8"))

    predictions = "submission/s2/predictions.yaml"
    assert (ROOT / predictions).read_bytes() == git("show", f"ef7f6d2:{predictions}")
    pred_sha = sha(predictions)
    matrix = read("results/s2/matrix.json")
    first_matrix = read("results/s2/before_fix/matrix.json")
    expected_keys = {f"{w}/{mode}" for w in ("w1", "w2", "w3")
                     for mode in ("sequential", "threads", "processes", "async")}
    assert set(matrix["seconds"]) == expected_keys
    assert all(math.isfinite(v) and v > 0 for v in matrix["seconds"].values())
    for result in (first_matrix, matrix):
        assert result["predictions_sha"] == pred_sha[:16]
        assert result["predictions_mtime"] <= result["time"]
    pred_commit_time = int(git("show", "-s", "--format=%ct", "ef7f6d2"))
    assert pred_commit_time <= first_matrix["time"] < matrix["time"]

    events = [json.loads(line) for line in
              (ROOT / "submission/s2/RUN_LOG.jsonl").read_text().splitlines()]
    start = next(row for row in events if row["event"] == "cp3_revalidated_cp4_started")
    for name, expected in start["cp3_preserved_files_sha256"].items():
        assert sha(name) == expected, name
    for name in ("executors.py", "demo_spawn.py"):
        assert (ROOT / "lab/s2" / name).read_bytes() == (
            ROOT / "submission/s2/code_snapshots/implemented" / name).read_bytes()
    for name in ("shard.py", "policy.py"):
        assert (ROOT / "lab/s2" / name).read_bytes() == (
            ROOT / "submission/s2/code_snapshots/cp4_queue_v1" / name).read_bytes()

    shard = read("results/s2/shard.json")
    assert shard["total"] == shard["processed_once"] == 6000
    assert shard["missing"] == shard["duplicates"] == 0
    assert sum(shard["per_worker"].values()) == 6000
    assert shard["imbalance"] == max(shard["per_worker"].values()) / (6000 / shard["n"])
    assert shard["imbalance"] <= 1.25
    cpu, queue = (read(f"results/s2/autoscale_{name}_sim.json") for name in ("cpu", "queue"))
    cold = read("results/s1.json")["T_cold_s"]
    assert cpu["seed"] == queue["seed"]
    assert cpu["cold_s"] == queue["cold_s"] == cold
    assert cpu["served"] == queue["served"] == sum(trace(cpu["seed"]))
    for result in (cpu, queue):
        assert result["timeline"][-1]["waiting"] == 0
        assert result["worker_seconds"] == sum(r["ready"] + r["starting"]
                                                for r in result["timeline"])
        assert math.isclose(result["cost"], result["worker_seconds"] +
                            0.2 * result["late_task_seconds"])
    assert queue["cost"] < cpu["cost"] and queue["p95_wait_s"] < cpu["p95_wait_s"]

    export = read("results/s2.json")
    names = ("matrix", "scale_w1_processes", "shard", "autoscale_cpu_sim", "autoscale_queue_sim")
    for name in names:
        raw = read(f"results/s2/{name}.json")
        assert export[name] == {k: v for k, v in raw.items() if k != "timeline"}, name
        assert export["time"] >= raw["time"]
    broad = read("results/s2/policy_generalisation.json")
    assert broad["policy_sha256"] == sha("lab/s2/policy.py")
    assert broad["cases"] == len(broad["rows"]) == 60
    assert broad["cases_queue_cost_better_than_cpu"] == 60
    assert "Ran 10 tests" in (ROOT / "results/s2/run_cp4_functional_checks.log").read_text(
        encoding="utf-8-sig")

    links_checked = 0
    findings = ROOT / "submission/s2/FINDINGS.md"
    for target in re.findall(r"\[[^\]]+\]\(([^)]+)\)", findings.read_text(encoding="utf-8")):
        if "://" not in target and not target.startswith("#"):
            assert (findings.parent / target.split("#")[0]).resolve().exists(), target
            links_checked += 1
    points = {}
    _s2(points)
    got, possible = sum(g for m, g in points.values()), sum(m for m, g in points.values())
    assert (got, possible) == (30, 30), points
    result = {
        "recorded_by": "Codex execution assistant",
        "verified_at_utc": datetime.now(timezone.utc).isoformat(),
        "cp3": {"matrix_cells_valid": 12, "predictions_unchanged_sha256": pred_sha,
                "predictions_commit_before_first_measurement": "ef7f6d2",
                "raw_matrix_scaling_fit_unchanged": True},
        "cp4": {"processed_once": shard["processed_once"], "missing": 0, "duplicates": 0,
                "imbalance": shard["imbalance"], "cpu_policy_unchanged": True,
                "same_trace_and_cold_start": True, "kind": "deterministic simulation, not live",
                "cpu_cost": cpu["cost"], "queue_cost": queue["cost"],
                "cpu_p95_wait_s": cpu["p95_wait_s"], "queue_p95_wait_s": queue["p95_wait_s"],
                "generalisation_cases_better_than_cpu": 60, "functional_tests_passed": 10,
                "source_snapshot": "submission/s2/code_snapshots/cp4_queue_v1"},
        "s2_export": {"path": "results/s2.json", "all_five_sources_match": True},
        "frozen_files_verified": len(frozen), "findings_links_verified": links_checked,
        "s2_public_script_estimate": {"earned": got, "possible": possible,
                                      "items": {k: {"earned": g, "possible": m}
                                                for k, (m, g) in points.items()}},
        "pending": ["Student authorship review and TA oral explanation",
                    "CP5 design and individual report; no remote publication authorized"],
    }
    (ROOT / "results/verification_cp3_cp4.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    print("CP3_CP4_VERIFICATION_OK")


if __name__ == "__main__":
    main()
