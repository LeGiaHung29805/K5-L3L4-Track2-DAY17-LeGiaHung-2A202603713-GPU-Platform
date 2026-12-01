"""Additional CP5 audit beyond the frozen presence/arithmetic checker.

Validates source provenance, costs, manifest wiring and measured application data.
Does not deploy, alter raw results, or claim production/TA acceptance.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import statistics
import subprocess
from urllib.parse import unquote, urlsplit

import yaml

from lab.s3.check import evaluate

ROOT = Path(__file__).resolve().parents[2]


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def sha(path):
    return hashlib.sha256((ROOT / path).read_bytes()).hexdigest()


def git(*args):
    return subprocess.run(["git", "-c", f"safe.directory={ROOT.as_posix()}", *args],
                          cwd=ROOT, capture_output=True, check=True).stdout


def main():
    checks = evaluate()
    assert all(ok for _, ok, _ in checks), checks
    frozen = []
    for line in (ROOT / "FROZEN.sha256").read_text().splitlines():
        expected, name = line.split(maxsplit=1)
        assert sha(name) == expected, name
        frozen.append(name)
    git("diff", "--exit-code", "0e3f49c", "--", "FROZEN.sha256", "run.py", "src", "grader")
    protected = git("ls-tree", "-r", "--name-only", "1b820d9", "results").decode().splitlines()
    protected = [name for name in protected if name.endswith(".json") and name != "results/score_public.json"]
    for name in protected:
        assert (ROOT / name).read_bytes().replace(b"\r\n", b"\n") == git("show", f"1b820d9:{name}"), name
    prediction = "submission/s2/predictions.yaml"
    assert (ROOT / prediction).read_bytes() == git("show", f"ef7f6d2:{prediction}")

    app, stream = read("results/s3/app_benchmark.json"), read("results/s3/app_stream_benchmark.json")
    for measured in (app, stream):
        assert measured["server_sha256"] == sha("submission/s3/app/server.py")
        assert measured["pipeline_sha256"] == sha("lab/s1/pipeline.py")
        assert measured["error_path_checks"] == [400, 400, 413]
        for mode in measured["modes"].values():
            responses = mode["responses"]
            good = [r for r in responses if r["status"] == 200]
            assert len(responses) == mode["requests"] == mode["successful"] == len(good)
            assert math.isclose(mode["successful_rps"], len(good) / mode["wall_s"], rel_tol=1e-12)
            assert math.isclose(mode["mean_latency_ms"], statistics.mean(r["ms"] for r in good), rel_tol=1e-12)
            assert math.isclose(mode["top1_accuracy"], sum(r["correct"] for r in good) / len(good))
            assert all(0 <= r["class_id"] < 10 and 0 <= r["confidence"] <= 1 for r in good)
    weights = ROOT / "results/s1/ckpt_train_batch32.pt"
    if weights.exists():
        assert sha("results/s1/ckpt_train_batch32.pt") == app["weights_sha256"]
    assert app["weights_sha256"] == stream["weights_sha256"]
    assert app["modes"]["gateway_to_gpu"]["top1_accuracy"] == 0.3755

    design = yaml.safe_load((ROOT / "submission/s3/design.yaml").read_text(encoding="utf-8"))
    calc = read("results/s3/planning_calculations.json")
    api, gpu = design["tiers"]
    peak = design["load"]["peak_rps"]
    assert peak == calc["baseline_one_station_rps"] * calc["scale_factor"] == 500
    assert calc["scale_factor"] == 100 and calc["average_rps"] == peak / design["load"]["peak_to_avg"]
    for tier in (api, gpu):
        assert tier["replicas_peak"] == math.ceil(peak / (tier["per_replica_rps"] * tier["target_util"]))
        assert 2 <= tier["replicas_min"] <= tier["replicas_peak"]
        assert tier["in_flight"] == peak * tier["latency_s"]
    assert api["latency_s"] >= gpu["latency_s"]
    cost = design["cost"]
    api_hours = api["replicas_min"] * (24 - 2.1) + api["replicas_peak"] * 2.1
    reserved_gpu_hours = 24 * (gpu["replicas_peak"] + 1)
    expected_daily = reserved_gpu_hours * cost["gpu_hour_usd"] + api_hours * cost["api_replica_hour_usd"] + cost["platform_usd_per_day"]
    assert math.isclose(cost["scheduled_total_usd_per_day"], expected_daily)
    assert math.isclose(cost["usd_per_1k_requests"], expected_daily / (calc["average_rps"] * 86400) * 1000)
    assert cost["reserved_gpu_hours_per_day_including_spare"] == reserved_gpu_hours
    assert cost["gpu_hours_per_day_min"] == 24 * gpu["replicas_min"]
    assert cost["gpu_hours_per_day_peak"] == 24 * gpu["replicas_peak"]
    alt = calc["economy_alternative"]
    assert math.isclose(alt["savings_usd_per_day"], expected_daily - alt["total_usd_per_day"])
    assert math.isclose(alt["break_even_days"], alt["assumed_setup_cost_usd"] / alt["savings_usd_per_day"])

    files = sorted((ROOT / "submission/s3/manifests").glob("*.yaml"))
    assert len(files) == 4
    resources = [r for path in files for r in yaml.safe_load_all(path.read_text(encoding="utf-8"))]
    assert all(isinstance(r, dict) and r.get("apiVersion") and r.get("kind") and r.get("metadata", {}).get("name") for r in resources)
    indexed = {(r["kind"], r["metadata"]["name"]): r for r in resources}
    contract = indexed[("ConfigMap", "model-contract")]["data"]
    assert contract["MODEL_SHA256"] == app["weights_sha256"]
    assert contract["PIPELINE_SHA256"] == app["pipeline_sha256"]
    for tier, role in ((api, "api"), (gpu, "gpu")):
        name = "visionlab-" + role
        dep = indexed[("Deployment", name)]
        template = dep["spec"]["template"]
        assert dep["spec"]["replicas"] == tier["replicas_min"]
        assert dep["spec"]["selector"]["matchLabels"] == template["metadata"]["labels"]
        assert indexed[("Service", name)]["spec"]["selector"] == template["metadata"]["labels"]
        assert template["spec"]["automountServiceAccountToken"] is False
        container = template["spec"]["containers"][0]
        assert container["readinessProbe"]["httpGet"]["path"] == "/readyz"
        hpa = indexed[("HorizontalPodAutoscaler", name)]["spec"]
        assert hpa["scaleTargetRef"]["name"] == name
        assert hpa["minReplicas"] == tier["replicas_min"] and hpa["maxReplicas"] == tier["replicas_peak"]
        assert math.isclose(float(hpa["metrics"][0]["pods"]["target"]["averageValue"]),
                            tier["per_replica_rps"] * tier["target_util"], rel_tol=1e-12)
        assert indexed[("PodDisruptionBudget", name)]["spec"]["minAvailable"] == 1
        if role == "gpu":
            assert container["resources"]["requests"]["nvidia.com/gpu"] == 1
            assert container["resources"]["limits"]["nvidia.com/gpu"] == 1
            assert template["spec"]["affinity"]["podAntiAffinity"]["requiredDuringSchedulingIgnoredDuringExecution"]
    quota = indexed[("ResourceQuota", "serving-budget")]["spec"]["hard"]
    assert int(quota["requests.nvidia.com/gpu"]) >= gpu["replicas_peak"] + 1
    assert float(quota["limits.cpu"]) >= (api["replicas_peak"] + gpu["replicas_peak"] + 2) * 4 + 0.2
    for name, floor in (("prewarm", 3), ("reset-floor", 2)):
        cron = indexed[("CronJob", name)]["spec"]
        assert cron["timeZone"] == "Asia/Bangkok"
        args = cron["jobTemplate"]["spec"]["template"]["spec"]["containers"][0]["args"]
        assert args == ["--minimum", str(floor)]
    rules = indexed[("Role", "prewarm")]["rules"]
    assert rules[0]["verbs"] == ["patch"] and set(rules[0]["resourceNames"]) == {"visionlab-api", "visionlab-gpu"}

    links = 0
    disclosure_path = "submission/SOURCE_AND_TOOL_STATEMENT.md"
    disclosure = (ROOT / disclosure_path).read_text(encoding="utf-8")
    assert "Codex" in disclosure and "Công cụ" in disclosure
    for relative in ("submission/s3/DESIGN.md", "submission/s3/RUBRIC_REVIEW.md", "report/individual/2A202603713_LeGiaHung.md",
                     "README.md", "submission/README.md", "submission/SUBMISSION_CHECKLIST.md", "submission/VIVA_GUIDE.md",
                     disclosure_path, "report/individual/README.md", "submission/s1/STACK.md", "submission/s1/OPTIMISE.md",
                     "submission/s2/FINDINGS.md"):
        path = ROOT / relative
        text = path.read_text(encoding="utf-8")
        assert "@@" not in text
        if relative != disclosure_path:
            assert "SOURCE_AND_TOOL_STATEMENT.md" in text, relative
        for target in re.findall(r"\[[^\]]+\]\(([^)]+)\)", text):
            if "://" not in target and not target.startswith("#"):
                local_path = unquote(urlsplit(target).path)
                assert (path.parent / local_path).resolve().exists(), (relative, target)
                links += 1
    report = (ROOT / "report/individual/2A202603713_LeGiaHung.md").read_text(encoding="utf-8")
    assert all(value in report for value in ("L3A", "01/12/2026", "legiahung2908@gmail.com", "2A202603713"))
    score = read("results/score_public.json")
    assert score["total"] == [67, 67]
    publication = read("results/publication.json") if (ROOT / "results/publication.json").exists() else None
    pending = ["Student authorship requirements and TA oral review", "Hidden grading and GPU threshold calibration",
               "Linux container build/cluster custom-metrics setup/WAN and failure-injection validation",
               "Student LMS submission"]
    if publication is None:
        pending.append("Permission to publish public repository changes")
    else:
        assert publication["approved_commit"] == publication["verified_published_commit"]
        assert publication["all_blob_shas_match_local"] and publication["visibility"] == "PUBLIC"
    result = {"recorded_by": "Codex execution assistant", "verified_at_utc": datetime.now(timezone.utc).isoformat(),
              "s3_checks": [sum(ok for _, ok, _ in checks), len(checks)], "public_script_total": score["total"],
              "frozen_files_verified": len(frozen), "cp1_cp4_raw_json_preserved": len(protected),
              "predictions_unchanged": True, "app_source_and_weights_match": True,
              "manifest_files": 4, "manifest_resources": len(resources), "manifest_wiring_static_audit": "PASS",
              "cost_includes_reserved_idle_and_spare_gpus": True, "local_links_verified": links,
              "model_test_accuracy": 0.3755, "model_is_advisory_only": True,
              "approved_milestone_published": publication["verified_published_commit"] if publication else None,
              "pending": pending}
    (ROOT / "results/verification_cp5.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                                                      encoding="utf-8", newline="\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    print("CP5_EVIDENCE_AND_DESIGN_VERIFIED")


if __name__ == "__main__":
    main()
