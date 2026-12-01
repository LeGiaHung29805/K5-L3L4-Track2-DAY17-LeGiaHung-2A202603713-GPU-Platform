"""Measure the real two-process VisionLab HTTP prototype on the local GPU.

Writes a new CP5 result; never rewrites the frozen S1/S2 measurements.
"""
from __future__ import annotations

import base64
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

import numpy as np


ROOT = Path(__file__).resolve().parents[3]


def get(url):
    with urllib.request.urlopen(url, timeout=1) as response:
        return json.load(response)


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def measure(url, images, labels, count, concurrency, offered_rps=None):
    def one(i, scheduled=None):
        payload = {"request_id": str(i), "image_b64": base64.b64encode(images[i % len(images)].tobytes()).decode()}
        request = urllib.request.Request(url + "/classify", data=json.dumps(payload).encode(),
                                         headers={"Content-Type": "application/json"})
        start = time.perf_counter()
        try:
            with urllib.request.urlopen(request, timeout=3) as response:
                output = json.load(response)
                assert output["request_id"] == str(i)
                return {"ms": (time.perf_counter() - (scheduled if scheduled is not None else start)) * 1000,
                        "dispatch_lag_ms": max(0, start - scheduled) * 1000 if scheduled is not None else 0,
                        "status": response.status,
                        "class_id": output["class_id"], "confidence": output["confidence"],
                        "decision": output["decision"], "correct": output["class_id"] == int(labels[i % len(labels)])}
        except urllib.error.HTTPError as error:
            return {"ms": (time.perf_counter() - start) * 1000, "status": error.code}
    start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        if offered_rps:
            pending = []
            for i in range(count):
                scheduled = start + i / offered_rps
                time.sleep(max(0, scheduled - time.perf_counter()))
                pending.append(pool.submit(one, i, scheduled))
            responses = [future.result() for future in pending]
        else:
            responses = list(pool.map(one, range(count)))
    elapsed = time.perf_counter() - start
    good = [row for row in responses if row["status"] == 200]
    latencies = [row["ms"] for row in good]
    return {"requests": count, "concurrency": concurrency, "offered_rps": offered_rps, "successful": len(good),
            "wall_s": elapsed, "successful_rps": len(good) / elapsed,
            "mean_latency_ms": float(np.mean(latencies)), "p95_latency_ms": float(np.percentile(latencies, 95)),
            "p99_latency_ms": float(np.percentile(latencies, 99)),
            "top1_accuracy": sum(row["correct"] for row in good) / len(good),
            "review_fraction": sum(row["decision"] == "review" for row in good) / len(good),
            "responses": responses}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stream-only", action="store_true")
    args = parser.parse_args()
    result_dir = ROOT / "results/s3"
    result_dir.mkdir(exist_ok=True)
    data = np.load(ROOT / "data/cifar10k.npz")
    images, labels = data["x_test"], data["y_test"]
    worker_port, api_port = free_port(), free_port()
    worker_url, api_url = f"http://127.0.0.1:{worker_port}", f"http://127.0.0.1:{api_port}"
    processes, logs, startup = [], [], {}
    try:
        for role, port in (("worker", worker_port), ("gateway", api_port)):
            prefix = "stream" if args.stream_only else "app"
            log = (result_dir / f"run_{prefix}_{role}.log").open("w", encoding="utf-8")
            logs.append(log)
            command = [sys.executable, "-u", "-X", "utf8", "-m", "submission.s3.app.server",
                       "--role", role, "--port", str(port), "--upstream", worker_url]
            start = time.perf_counter()
            proc = subprocess.Popen(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
                                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
            processes.append(proc)
            url = f"http://127.0.0.1:{port}"
            while True:
                if proc.poll() is not None:
                    raise RuntimeError(f"{role} exited; inspect app log")
                try:
                    if get(url + "/readyz")["ready"]:
                        break
                except OSError:
                    pass
                if time.perf_counter() - start > 45:
                    raise TimeoutError(f"{role} readiness timeout")
                time.sleep(0.05)
            startup[role] = time.perf_counter() - start
            print(f"APP_READY {role}: {startup[role]:.3f}s", flush=True)
        # Application-level error-path tests: malformed data and body size guard.
        error_tests = []
        for payload, expected in (({"request_id": "bad", "image_b64": "!invalid"}, 400),
                                  ({"request_id": "shape", "image_b64": "AA=="}, 400),
                                  ({"request_id": "large", "image_b64": "A" * 9000}, 413)):
            request = urllib.request.Request(api_url + "/classify", data=json.dumps(payload).encode())
            try:
                urllib.request.urlopen(request, timeout=2)
            except urllib.error.HTTPError as error:
                assert error.code == expected
                error_tests.append(expected)
            else:
                raise AssertionError("invalid request accepted")
        warm = measure(api_url, images, labels, 128, 16)
        assert warm["successful"] == warm["requests"]
        modes = {}
        profiles = [("worker_http", worker_url, None), ("gateway_to_gpu", api_url, None)]
        if args.stream_only:
            profiles = [(f"stream_{rate}_rps", api_url, rate) for rate in (200, 350, 500)]
        for name, url, offered_rps in profiles:
            before = get(worker_url + "/stats")
            modes[name] = measure(url, images, labels, 1000 if offered_rps else 2000, 32, offered_rps)
            after = get(worker_url + "/stats")
            modes[name]["actual_mean_batch"] = ((after["batch_images"] - before["batch_images"]) /
                                                 (after["batches"] - before["batches"]))
            if not offered_rps:
                assert modes[name]["successful"] == modes[name]["requests"]
            print(name, {k: v for k, v in modes[name].items() if k != "responses"}, flush=True)
        stats = get(worker_url + "/stats")
        result = {"recorded_by": "Codex execution assistant", "kind": "real local GPU HTTP application benchmark",
                  "recorded_at_utc": datetime.now(timezone.utc).isoformat(),
                  "measurement_scope": "single Windows host; 32 clients; no Kubernetes or WAN; open-loop offered rate is recorded when used",
                  "python": sys.version.split()[0], "source_s1": "results/s1.json",
                  "weights_sha256": stats["model_sha256"], "pipeline_sha256": stats["pipeline_sha256"],
                  "server_sha256": hashlib.sha256((ROOT / "submission/s3/app/server.py").read_bytes()).hexdigest(),
                  "process_start_to_ready_s": startup, "error_path_checks": error_tests,
                  "cuda_peak_allocated_bytes": stats["cuda_peak_allocated_bytes"], "modes": modes}
        filename = "app_stream_benchmark.json" if args.stream_only else "app_benchmark.json"
        (result_dir / filename).write_text(json.dumps(result, indent=2) + "\n",
                                                       encoding="utf-8", newline="\n")
        print("VISIONLAB_APP_BENCHMARK_OK")
    finally:
        for proc in reversed(processes):
            proc.terminate()
        for proc in reversed(processes):
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        for log in logs:
            log.close()


if __name__ == "__main__":
    main()
