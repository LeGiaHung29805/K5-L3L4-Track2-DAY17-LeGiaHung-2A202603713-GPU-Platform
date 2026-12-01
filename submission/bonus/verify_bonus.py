"""Audit actual bonus outputs, code provenance, arithmetic and protected core data."""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import statistics
import subprocess

ROOT = Path(__file__).resolve().parents[2]


def sha(path):
    return hashlib.sha256((ROOT / path).read_bytes()).hexdigest()


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def equal(a, b):
    assert math.isclose(a, b, rel_tol=1e-10, abs_tol=1e-12), (a, b)


def source(name, expected):
    candidates = [ROOT / name]
    candidates += list((ROOT / "submission/bonus/code_snapshots").glob("*.py"))
    candidates += list((ROOT / "submission/yolox/code_snapshots").glob("*.py"))
    matches = [p.relative_to(ROOT).as_posix() for p in candidates if sha(p) == expected]
    assert matches, (name, expected)
    return matches


def git(*args):
    return subprocess.check_output(["git", "-c", f"safe.directory={ROOT.as_posix()}", *args], cwd=ROOT)


def main():
    pt, ort = read("results/yolox/benchmark_pytorch.json"), read("results/yolox/benchmark_onnx.json")
    provenance = {}
    for name, result in [("pytorch", pt), ("onnx", ort)]:
        provenance[name] = source("submission/yolox/benchmark.py", result["environment"]["script_sha256"])
        assert result["warmup"] == 10 and result["repeats"] == 31
        assert result["environment"]["source_commit"] == "419778480ab6ec0590e5d3831b3afb3b46ab2aa3"
    assert len(pt["runs"]) == 6
    assert [r["batch"] for r in pt["runs"]] == [1, 4, 8, 1, 1, 4]
    for r in pt["runs"]:
        assert len(r["samples"]) == 31 and r["comparison"]["demo_guard_pass"]
        assert r["comparison"]["candidate_detections"] == r["comparison"]["reference_detections"] == 5
        assert r["comparison"]["matched_min_iou"] >= .95
        assert r["comparison"]["matched_max_score_abs"] <= .02
        for row in r["samples"]:
            assert all(v > 0 and math.isfinite(v) for v in row.values())
            equal(row["total_ms"], sum(v for k, v in row.items() if k != "total_ms"))
        for key, value in r["median_ms"].items():
            equal(value, statistics.median(row[key] for row in r["samples"]))
        equal(r["images_per_s"], r["batch"] * 1000 / r["median_ms"]["total_ms"])
        equal(r["forward_images_per_s"], r["batch"] * 1000 / r["median_ms"]["forward_ms"])
    assert ort["comparison"]["demo_guard_pass"]
    assert ort["raw_allclose_rtol_1e_minus3_atol_1e_minus3"]
    assert ort["providers"][0] == "CUDAExecutionProvider"
    assert not ort["profiling_enabled_during_timing"]
    profile = read(ort["profile_file"])
    actual = dict(Counter(e["args"]["provider"] for e in profile if e.get("args", {}).get("provider")))
    assert actual == ort["profile_provider_events"]
    assert actual.get("CUDAExecutionProvider", 0) > 0 and actual.get("CPUExecutionProvider", 0) == 0
    assert len(ort["samples"]) == 31
    equal(ort["images_per_s"], 1000 / statistics.median(r["total_ms"] for r in ort["samples"]))
    for row in ort["samples"]:
        equal(row["total_ms"], sum(v for k, v in row.items() if k != "total_ms"))
    for asset in read("results/yolox/assets.json")["assets"]:
        if (ROOT / asset["path"]).exists():
            assert sha(asset["path"]) == asset["sha256"]
    if (ROOT / "data/yolox/yolox_tiny_416.onnx").exists():
        assert sha("data/yolox/yolox_tiny_416.onnx") == ort["onnx_sha256"]

    g = read("results/bonus/gloo.json")
    provenance["gloo"] = source("submission/bonus/gloo_bench.py", g["script_sha256"])
    assert g["world_size"] == 2 and g["repeats"] == 21 and g["warmup"] == 5
    ranks = [read(f"results/bonus/gloo_rank{n}.json") for n in range(2)]
    for index, row in enumerate(g["comparisons"]):
        slowest = [max(rank["records"][index]["all_reduce_s"][j] for rank in ranks) for j in range(21)]
        assert row["all_reduce_slowest_rank_samples_s"] == slowest
        equal(row["all_reduce_median_s"], statistics.median(slowest))
        b = 2 * row["payload_bytes"] / statistics.median(ranks[0]["records"][index]["ping_pong_rtt_s"])
        equal(row["ping_pong_B_bytes_s"], b)
        equal(row["ring_formula_s"], 2 * (g["world_size"] - 1) / g["world_size"] * row["payload_bytes"] / b)
        equal(row["measured_over_formula"], row["all_reduce_median_s"] / row["ring_formula_s"])
        assert row["all_elements_verified"]
        assert all(rank["backend"] == "gloo" and rank["records"][index]["expected_value"] == 3 for rank in ranks)
    on, off = [read(f"results/bonus/python314t_gil{n}.json") for n in (1, 0)]
    ft = read("results/bonus/python314t_comparison.json")
    provenance["free_threading"] = source("submission/bonus/free_threading.py", ft["script_sha256"])
    assert on["gil_enabled_after_import_and_benchmark"] is True and off["gil_enabled_after_import_and_benchmark"] is False
    assert on["executable_sha256"] == off["executable_sha256"] and on["result_sha256"] == off["result_sha256"]
    assert on["workload_sha256"] == off["workload_sha256"] == sha("lab/s2/workloads.py")
    for r in (on, off):
        assert r["Py_GIL_DISABLED"] == 1 and r["tasks"] == 12 and r["steps_per_task"] == 800000
        assert r["repeats"] == 3 and len(r["samples"]) == 12 and all(s["correct"] for s in r["samples"])
        for n, median in r["median_s"].items():
            equal(median, statistics.median(s["wall_s"] for s in r["samples"] if str(s["threads"]) == n))
            equal(r["speedup_vs_same_interpreter_sequential"][n], r["median_s"]["0"] / median)
    for n, value in ft["free_vs_gil_enabled_speedup_by_threads"].items():
        equal(value, on["median_s"][n] / off["median_s"][n])

    for suffix in ("", "_after_install"):
        ladder = read(f"results/bonus/verification_ladder{suffix}.json")
        provenance["ladder" + suffix] = source("submission/bonus/verification_ladder.py", ladder["script_sha256"])
        assert all(ladder["checks"].values()) and not ladder["full_self_install_bonus_claimed"]
    driver = read("results/bonus/driver_install_evidence.json")
    provenance["driver"] = source("submission/bonus/collect_driver_evidence.py", driver["script_sha256"])
    assert driver["driver_current"] == "572.70"
    for install in driver["historical_successful_installs"]:
        lines = [line["text"] for line in install["excerpt"]]
        assert any("[Exit status: SUCCESS]" in line for line in lines)
        assert any("32.0.15.7270" in line for line in lines)
        assert any("2025/04/18" in line for line in lines)
        assert all("PCI\\VEN" not in line and "C:\\Users\\Acer" not in line for line in lines)
    receipt = read("results/bonus/local_install_receipt.json")
    assert receipt["wheel_sha256"] == "97e3bc87ea74367518b740d912a7f5259c25a3c8115bf5916abee1d53ff115a4"
    assert "Successfully installed torch-2.14.1+cu126" in (ROOT / receipt["pip_log"]).read_text()
    assert receipt["packages_after"]["torch"] == "2.14.1+cu126"
    frozen = []
    for line in (ROOT / "FROZEN.sha256").read_text().splitlines():
        expected, name = line.split(maxsplit=1)
        assert sha(name) == expected
        frozen.append(name)
    protected = git("ls-tree", "-r", "--name-only", "b94893d", "results").decode().splitlines()
    protected = [p for p in protected if p.endswith(".json") and p != "results/verification_cp5.json"]
    for path in protected:
        assert (ROOT / path).read_bytes().replace(b"\r\n", b"\n") == git("show", f"b94893d:{path}"), path
    assert git("show", "ef7f6d2:submission/s2/predictions.yaml") == (ROOT / "submission/s2/predictions.yaml").read_bytes()
    git("diff", "--exit-code", "b94893d", "--", "lab", "src", "grader", "run.py", "FROZEN.sha256", "RULES.md", "RUBRIC.md")
    # A second, short run validates final code and the fresh output-directory path.
    smoke_files = {r["source_path"].split("/results/", 1)[1]: r["payload"]
                   for r in read("results/bonus/reproduction_smoke.json")["files"]}
    assert smoke_files["yolox/benchmark_onnx.json"]["comparison"]["demo_guard_pass"]
    assert len(smoke_files["yolox/benchmark_pytorch.json"]["runs"]) == 6
    assert smoke_files["bonus/python314t_comparison.json"]["same_workload_results"]
    assert all(r["all_elements_verified"] for r in smoke_files["bonus/gloo.json"]["comparisons"])
    installation_complete = False
    if (ROOT / "results/bonus/driver_setup/stack_audit.json").exists():
        from submission.bonus.verify_install_closure import main as check_install
        check_install()
        installation_complete = read("results/bonus/driver_setup/closure.json")["installation_evidence_complete"]
    result = {"created_utc": datetime.now(timezone.utc).isoformat(), "status": "PASS",
              "script_sha256": sha("submission/bonus/verify_bonus.py"), "code_provenance": provenance,
              "frozen_files": len(frozen), "protected_core_json_unchanged": len(protected),
              "core_code_unchanged_since": "b94893d", "predictions_unchanged_since": "ef7f6d2",
              "real_cuda_ort_nodes": actual["CUDAExecutionProvider"], "gloo_world_size": 2,
              "gil_states_verified": True, "final_code_reproduction_smoke_pass": True,
              "technical_evidence_points": 10 if installation_complete else 9,
              "installation_evidence_complete": installation_complete,
              "historical_driver_self_install_acceptance": "Current-session Windows device-install proof added; official scoring is a TA decision" if installation_complete else "unverified; TA decision",
              "official_bonus_score": None}
    (ROOT / "results/bonus/verification.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
