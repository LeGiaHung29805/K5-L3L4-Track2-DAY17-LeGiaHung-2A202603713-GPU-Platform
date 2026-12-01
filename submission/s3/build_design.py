"""Codex-assisted CP5 planning calculations and four Kubernetes design files.

Only derived design artifacts are written. Original S1/S2/app measurements stay intact.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
import math
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
S3 = ROOT / "submission/s3"
NS = "visionlab"


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def write_yaml(path, documents):
    path.write_text(yaml.safe_dump_all(documents, allow_unicode=True, sort_keys=False),
                    encoding="utf-8", newline="\n")


def main():
    s1, s2 = read("results/s1.json"), read("results/s2.json")
    app = read("results/s3/app_benchmark.json")
    stream = read("results/s3/app_stream_benchmark.json")
    stable = max((r for r in stream["modes"].values()
                  if r["successful"] == r["requests"] and r["p95_latency_ms"] <= 300),
                 key=lambda r: r["offered_rps"])
    # Deliberate planning derates, not claims of independently saturated CPU capacity.
    x_api = math.floor(stable["successful_rps"] * 0.5)
    x_gpu = math.floor(stable["successful_rps"] * 0.8)
    peak, avg, peak_hours = 500, 125, 2.1
    tiers = []
    for name, bound, x, util, latency, cold, signal, gpu in (
        ("api-gateway", "io", x_api, 0.7, 0.080, 2.0, "concurrency",
         {"type": "none", "per_replica": 0, "sharing": "none"}),
        ("gpu-classifier", "gpu", x_gpu, 0.6, 0.060, 45.0, "queue_depth",
         {"type": "NVIDIA GeForce RTX 3050 Ti Laptop GPU", "per_replica": 1, "sharing": "dedicated"}),
    ):
        tiers.append({"name": name, "kind": "Deployment", "bound": bound, "load_share": 1.0,
                      "per_replica_rps": x, "target_util": util,
                      "replicas_peak": math.ceil(peak / (x * util)),
                      "replicas_min": max(2, math.ceil(avg / (x * util))),
                      "latency_s": latency, "in_flight": peak * latency,
                      "cold_start_s": cold, "scale_signal": signal, "gpu": gpu})
    api, gpu = tiers
    gpu_price, api_price, platform_day = 0.11, 0.02, 2.0
    gpu_hours = gpu["replicas_min"] * (24 - peak_hours) + gpu["replicas_peak"] * peak_hours
    api_hours = api["replicas_min"] * (24 - peak_hours) + api["replicas_peak"] * peak_hours
    requests_day = avg * 86400
    # Four reserved nodes include a spare; idle reserved GPUs still incur cost.
    reserved_gpu_hours = 24 * (gpu["replicas_peak"] + 1)
    daily_cost = reserved_gpu_hours * gpu_price + api_hours * api_price + platform_day
    failures = [
        {"what": "Camera sends a JPEG or wrong-size buffer to the fixed RGB protocol",
         "detect": "Ingress 400/413 access-log rate per camera >1% over 1 min",
         "respond": "Convert to 32x32 RGB on client, cap body at 8192 bytes, quarantine faulty client version"},
        {"what": "Checkpoint or normalization pipeline does not match the deployed model version",
         "detect": "MODEL_SHA256/PIPELINE_SHA256 mismatch; startup/readiness fails; canary agreement drops",
         "respond": "Do not route traffic, stop rollout and restore the pinned image/model pair"},
        {"what": "Synchronized camera frames create stale queued work during GPU warm-up",
         "detect": "pending age >100 ms, HTTP 429 >1%, all workers starting or HPA at max",
         "respond": "Keep latest frame per camera, drop stale work, reduce 5 to 2 FPS temporarily, prewarm before class"},
        {"what": "GPU node resets or CUDA fails while a frame batch is executing",
         "detect": "worker /readyz 503, GPU error/NodeNotReady, failed requests and batch completion stall",
         "respond": "Remove endpoint, reschedule on one reserved spare GPU; retry only a fresh frame with bounded backoff"},
        {"what": "Single-epoch model is too inaccurate for automatic classroom grading",
         "detect": "Measured test accuracy 37.55%; held-out canary below proposed 90% release gate; confidence drift",
         "respond": "Keep every output advisory and human-confirmed; retrain/calibrate separately before any automated grading"},
        {"what": "Custom metrics adapter stops publishing queue and RPS before a scheduled peak",
         "detect": "HPA FailedGetPodsMetric/ScalingActive=False or metrics missing for 30 s",
         "respond": "Scheduled RBAC-limited job raises both HPA floors to peak; alert operator and keep warm replicas"},
    ]
    design = {
        "app": {"name": "VisionLab 100", "one_line": "100 camera học tập nhận gợi ý 10 lớp CIFAR-10 từ ResNet-18, có xác nhận của người dùng"},
        "load": {"peak_rps": peak, "peak_to_avg": 4, "slo_p95_ms": 500,
                 "assumption_why": "Giả định mở rộng 1 trạm x 5 FPS thành 100 trạm x 5 FPS; trung bình 25 trạm hoạt động. Hai giờ peak/ngày và 6 phút dự phòng warm/drain; SLO 500 ms cho request được nhận, không phải chất lượng dự đoán."},
        "tiers": tiers,
        "evidence": {"from_s1": {k: s1[k] for k in ("X_gpu_img_s", "T_cold_s")},
                     "from_s2": {"queue_policy_p95_wait_s": s2["autoscale_queue_sim"]["p95_wait_s"],
                                 "cpu_policy_p95_wait_s": s2["autoscale_cpu_sim"]["p95_wait_s"]}},
        "cost": {"gpu_hour_usd": gpu_price,
                 "gpu_hours_per_day_min": 24 * gpu["replicas_min"],
                 "gpu_hours_per_day_peak": 24 * gpu["replicas_peak"],
                 "usd_per_1k_requests": daily_cost / requests_day * 1000,
                 "price_kind": "hypothetical internal allocation, not a cloud vendor quote",
                 "scheduled_gpu_hours_per_day": gpu_hours, "scheduled_api_replica_hours_per_day": api_hours,
                 "reserved_gpu_hours_per_day_including_spare": reserved_gpu_hours,
                 "api_replica_hour_usd": api_price, "platform_usd_per_day": platform_day,
                 "scheduled_total_usd_per_day": daily_cost},
        "failure_modes": failures,
    }
    write_yaml(S3 / "design.yaml", [design])
    alt_api_peak = math.ceil(200 / (x_api * api["target_util"]))
    alt_gpu_peak = math.ceil(200 / (x_gpu * gpu["target_util"]))
    alt_api_hours = 24 - peak_hours + alt_api_peak * peak_hours
    alt_gpu_hours = 24 - peak_hours + alt_gpu_peak * peak_hours
    alt_cost = alt_gpu_hours * gpu_price + alt_api_hours * api_price + platform_day
    calc = {"recorded_by": "Codex execution assistant", "kind": "derived planning assumptions; not a benchmark",
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
            "stable_open_loop_offered_rps": stable["offered_rps"],
            "stable_open_loop_successful_rps": stable["successful_rps"],
            "derate_api": 0.5, "derate_gpu_worker": 0.8,
            "peak_rps": peak, "average_rps": avg, "baseline_one_station_rps": 5,
            "scale_factor": 100, "requests_per_day": requests_day,
            "peak_provisioned_hours_per_day": peak_hours, "tiers": tiers,
            "headroom_tasks": {"s1_harness": peak * s1["T_cold_s"],
                               "measured_worker_process_max": peak * max(app["process_start_to_ready_s"]["worker"], stream["process_start_to_ready_s"]["worker"]),
                               "gpu_cluster_budget": peak * gpu["cold_start_s"],
                               "api_cluster_budget": peak * api["cold_start_s"]},
            "cost": design["cost"],
            "economy_alternative": {"fps": 2, "peak_rps": 200, "average_rps": 50,
                                    "api_min": 1, "api_peak": alt_api_peak,
                                    "gpu_min": 1, "gpu_peak": alt_gpu_peak,
                                    "gpu_hours_per_day": alt_gpu_hours, "api_hours_per_day": alt_api_hours,
                                    "total_usd_per_day": alt_cost,
                                    "usd_per_1k_processed_requests": alt_cost / (50 * 86400) * 1000,
                                    "savings_usd_per_day": daily_cost - alt_cost,
                                    "assumed_setup_cost_usd": 50,
                                    "break_even_days": 50 / (daily_cost - alt_cost),
                                    "tradeoff": "60% fewer frames and no GPU failover; unit cost per processed request can increase"}}
    (ROOT / "results/s3/planning_calculations.json").write_text(json.dumps(calc, indent=2) + "\n", encoding="utf-8", newline="\n")
    manifests = S3 / "manifests"
    manifests.mkdir(exist_ok=True)
    def meta(name):
        return {"name": name, "namespace": NS}
    gpu_quota = gpu["replicas_peak"] + 1
    platform = [
        {"apiVersion": "v1", "kind": "Namespace", "metadata": {"name": NS, "labels": {"pod-security.kubernetes.io/enforce": "restricted"}}},
        {"apiVersion": "v1", "kind": "ResourceQuota", "metadata": meta("serving-budget"),
         "spec": {"hard": {"requests.nvidia.com/gpu": str(gpu_quota), "requests.cpu": "16", "limits.cpu": "34",
                           "requests.memory": "16Gi", "limits.memory": "24Gi"}}},
        {"apiVersion": "v1", "kind": "ConfigMap", "metadata": meta("model-contract"),
         "data": {"MODEL_SHA256": app["weights_sha256"], "PIPELINE_SHA256": app["pipeline_sha256"],
                  "MAX_QUEUE_AGE_S": "0.1", "CONFIDENCE_THRESHOLD": "0.55"}},
    ]
    rules = []
    for source, target, query in (("requests", "rps", "sum(rate(<<.Series>>{<<.LabelMatchers>>}[1m])) by (<<.GroupBy>>)"),
                                  ("active", "concurrency", "sum(<<.Series>>{<<.LabelMatchers>>}) by (<<.GroupBy>>)"),
                                  ("pending", "queue_depth", "sum(<<.Series>>{<<.LabelMatchers>>}) by (<<.GroupBy>>)")):
        rules.append({"seriesQuery": f'visionlab_{source}{{namespace="visionlab",pod!=""}}',
                      "resources": {"overrides": {"namespace": {"resource": "namespace"}, "pod": {"resource": "pod"}}},
                      "name": {"matches": f'^visionlab_{source}$', "as": f'visionlab_{target}'}, "metricsQuery": query})
    platform.append({"apiVersion": "v1", "kind": "ConfigMap", "metadata": meta("adapter-rules-template"),
                     "data": {"config.yaml": yaml.safe_dump({"rules": rules}, sort_keys=False)}})
    write_yaml(manifests / "00-platform.yaml", platform)
    for tier, role in ((api, "api"), (gpu, "gpu")):
        name = "visionlab-" + role
        args = ["--role", "gateway" if role == "api" else "worker", "--host", "0.0.0.0", "--port", "8080"]
        args += ["--upstream", "http://visionlab-gpu:8080"] if role == "api" else ["--weights", "/opt/model/model.pt"]
        container = {"name": role, "image": f'visionlab-{"gateway" if role == "api" else "worker"}:cp5-local',
                     "imagePullPolicy": "IfNotPresent", "args": args,
                     "ports": [{"name": "http", "containerPort": 8080}],
                     "envFrom": [{"configMapRef": {"name": "model-contract"}}],
                     "env": [{"name": "HOME", "value": "/tmp"}, {"name": "CUDA_CACHE_PATH", "value": "/tmp/cuda"}],
                     "resources": {"requests": {"cpu": "1" if role == "api" else "2", "memory": "256Mi" if role == "api" else "2Gi"},
                                   "limits": {"cpu": "4", "memory": "512Mi" if role == "api" else "4Gi"}},
                     "startupProbe": {"httpGet": {"path": "/livez" if role == "api" else "/readyz", "port": "http"}, "periodSeconds": 1, "failureThreshold": 120},
                     "readinessProbe": {"httpGet": {"path": "/readyz", "port": "http"}, "periodSeconds": 2, "failureThreshold": 2},
                     "livenessProbe": {"httpGet": {"path": "/livez", "port": "http"}, "periodSeconds": 10, "failureThreshold": 3},
                     "securityContext": {"allowPrivilegeEscalation": False, "readOnlyRootFilesystem": True, "capabilities": {"drop": ["ALL"]}},
                     "volumeMounts": [{"name": "tmp", "mountPath": "/tmp"}]}
        if role == "gpu":
            container["resources"]["requests"]["nvidia.com/gpu"] = 1
            container["resources"]["limits"]["nvidia.com/gpu"] = 1
        spec = {"automountServiceAccountToken": False, "terminationGracePeriodSeconds": 20,
                "securityContext": {"runAsNonRoot": True, "runAsUser": 10001, "seccompProfile": {"type": "RuntimeDefault"}},
                "containers": [container], "volumes": [{"name": "tmp", "emptyDir": {"sizeLimit": "512Mi"}}],
                "topologySpreadConstraints": [{"maxSkew": 1, "topologyKey": "kubernetes.io/hostname", "whenUnsatisfiable": "ScheduleAnyway", "labelSelector": {"matchLabels": {"app": name}}}]}
        if role == "gpu":
            spec["nodeSelector"] = {"visionlab.example/gpu-family": "rtx3050ti"}
            spec["affinity"] = {"podAntiAffinity": {"requiredDuringSchedulingIgnoredDuringExecution": [{"labelSelector": {"matchLabels": {"app": name}}, "topologyKey": "kubernetes.io/hostname"}]}}
        deployment = {"apiVersion": "apps/v1", "kind": "Deployment", "metadata": meta(name),
                      "spec": {"replicas": tier["replicas_min"], "selector": {"matchLabels": {"app": name}},
                               "strategy": {"type": "RollingUpdate", "rollingUpdate": {"maxSurge": 1, "maxUnavailable": 0}},
                               "template": {"metadata": {"labels": {"app": name}, "annotations": {"prometheus.io/scrape": "true", "prometheus.io/port": "8080", "prometheus.io/path": "/metrics"}}, "spec": spec}}}
        def metric(name, value):
            return {"type": "Pods", "pods": {"metric": {"name": name}, "target": {"type": "AverageValue", "averageValue": str(value)}}}
        metrics = [metric("visionlab_rps", round(tier["per_replica_rps"] * tier["target_util"], 2))]
        metrics.append(metric("visionlab_concurrency", round(x_api * api["target_util"] * api["latency_s"], 2)) if role == "api" else
                       metric("visionlab_queue_depth", math.floor(x_gpu * gpu["target_util"] * 0.1)))
        hpa = {"apiVersion": "autoscaling/v2", "kind": "HorizontalPodAutoscaler", "metadata": meta(name),
               "spec": {"scaleTargetRef": {"apiVersion": "apps/v1", "kind": "Deployment", "name": name},
                        "minReplicas": tier["replicas_min"], "maxReplicas": tier["replicas_peak"], "metrics": metrics,
                        "behavior": {"scaleUp": {"stabilizationWindowSeconds": 0, "policies": [{"type": "Pods", "value": 2, "periodSeconds": 15}]},
                                     "scaleDown": {"stabilizationWindowSeconds": 60, "policies": [{"type": "Pods", "value": 1, "periodSeconds": 60}]}}}}
        resources = [deployment, {"apiVersion": "v1", "kind": "Service", "metadata": meta(name), "spec": {"selector": {"app": name}, "ports": [{"port": 8080, "targetPort": "http"}]}},
                     hpa, {"apiVersion": "policy/v1", "kind": "PodDisruptionBudget", "metadata": meta(name), "spec": {"minAvailable": 1, "selector": {"matchLabels": {"app": name}}}}]
        if role == "api":
            resources.append({"apiVersion": "networking.k8s.io/v1", "kind": "Ingress", "metadata": meta("visionlab"),
                              "spec": {"ingressClassName": "campus", "tls": [{"hosts": ["visionlab.example.invalid"], "secretName": "visionlab-tls"}],
                                       "rules": [{"host": "visionlab.example.invalid", "http": {"paths": [{"path": "/classify", "pathType": "Prefix",
                                                                                                           "backend": {"service": {"name": "visionlab-api", "port": {"number": 8080}}}}]}}]}})
        write_yaml(manifests / ("10-api.yaml" if role == "api" else "20-gpu.yaml"), resources)
    control = [
        {"apiVersion": "v1", "kind": "ServiceAccount", "metadata": meta("prewarm")},
        {"apiVersion": "rbac.authorization.k8s.io/v1", "kind": "Role", "metadata": meta("prewarm"),
         "rules": [{"apiGroups": ["autoscaling"], "resources": ["horizontalpodautoscalers"], "resourceNames": ["visionlab-api", "visionlab-gpu"], "verbs": ["patch"]}]},
        {"apiVersion": "rbac.authorization.k8s.io/v1", "kind": "RoleBinding", "metadata": meta("prewarm"),
         "subjects": [{"kind": "ServiceAccount", "name": "prewarm", "namespace": NS}],
         "roleRef": {"apiGroup": "rbac.authorization.k8s.io", "kind": "Role", "name": "prewarm"}},
    ]
    for name, schedule, minimum in (("prewarm", "59 8 * * *", gpu["replicas_peak"]), ("reset-floor", "0 11 * * *", gpu["replicas_min"])):
        control.append({"apiVersion": "batch/v1", "kind": "CronJob", "metadata": meta(name),
                        "spec": {"schedule": schedule, "timeZone": "Asia/Bangkok", "concurrencyPolicy": "Forbid", "startingDeadlineSeconds": 30,
                                 "jobTemplate": {"spec": {"backoffLimit": 1, "activeDeadlineSeconds": 30,
                                                          "template": {"spec": {"restartPolicy": "Never", "serviceAccountName": "prewarm",
                                                                                "securityContext": {"runAsNonRoot": True, "runAsUser": 10001, "seccompProfile": {"type": "RuntimeDefault"}},
                                                                                "containers": [{"name": "patch", "image": "visionlab-gateway:cp5-local", "imagePullPolicy": "IfNotPresent",
                                                                                                "command": ["python", "-m", "submission.s3.app.prewarm"], "args": ["--minimum", str(minimum)],
                                                                                                "resources": {"requests": {"cpu": "50m", "memory": "32Mi"}, "limits": {"cpu": "100m", "memory": "64Mi"}},
                                                                                                "securityContext": {"allowPrivilegeEscalation": False, "readOnlyRootFilesystem": True, "capabilities": {"drop": ["ALL"]}}}]}}}}}})
    control.append({"apiVersion": "networking.k8s.io/v1", "kind": "NetworkPolicy", "metadata": meta("gpu-ingress"),
                    "spec": {"podSelector": {"matchLabels": {"app": "visionlab-gpu"}}, "policyTypes": ["Ingress"],
                             "ingress": [{"from": [{"podSelector": {"matchLabels": {"app": "visionlab-api"}}},
                                                   {"namespaceSelector": {"matchLabels": {"kubernetes.io/metadata.name": "monitoring"}}}],
                                          "ports": [{"protocol": "TCP", "port": 8080}]}]}})
    write_yaml(manifests / "30-controls.yaml", control)
    print(json.dumps({"tiers": tiers, "daily_cost": daily_cost, "economy_cost": alt_cost,
                      "manifests": sorted(p.name for p in manifests.glob("*.yaml"))}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
