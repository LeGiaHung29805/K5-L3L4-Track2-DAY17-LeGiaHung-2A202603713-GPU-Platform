"""VisionLab prototype: HTTP gateway and a real batched ResNet GPU worker.

Codex-assisted CP5 demonstration, not a production server. Fixed protocol:
JSON {request_id: str, image_b64: base64 of 32x32x3 RGB uint8 bytes}.
"""
from __future__ import annotations

import argparse
import base64
from dataclasses import dataclass, field
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import queue
import signal
import threading
import time
import urllib.error
import urllib.request


ROOT = Path(__file__).resolve().parents[3]
LABELS = ("airplane", "automobile", "bird", "cat", "deer", "dog", "frog", "horse", "ship", "truck")


def validate_payload(payload):
    if not isinstance(payload, dict) or not isinstance(payload.get("request_id"), str):
        raise ValueError("request_id must be a string")
    if len(payload["request_id"]) > 128 or not isinstance(payload.get("image_b64"), str):
        raise ValueError("invalid request_id or image_b64")
    pixels = base64.b64decode(payload["image_b64"], validate=True)
    if len(pixels) != 32 * 32 * 3:
        raise ValueError("expected exactly 3072 RGB bytes")
    return pixels


@dataclass
class Job:
    pixels: bytes
    request_id: str
    enqueued: float = field(default_factory=time.perf_counter)
    done: threading.Event = field(default_factory=threading.Event)
    result: dict = field(default_factory=dict)
    status: int = 200


class State:
    def __init__(self, role, upstream="", weights=None, batch_size=128, batch_wait_ms=5):
        self.role, self.upstream = role, upstream.rstrip("/")
        self.ready, self.failed = False, False
        self.lock = threading.Lock()
        self.active = self.requests = self.errors = self.batches = self.batch_images = 0
        self.queue = queue.Queue(maxsize=256)
        self.stop = threading.Event()
        self.batch_size, self.batch_wait = batch_size, batch_wait_ms / 1000
        self.max_queue_age = float(os.environ.get("MAX_QUEUE_AGE_S", "0.1"))
        self.confidence_threshold = float(os.environ.get("CONFIDENCE_THRESHOLD", "0.55"))
        self.model_sha = self.pipeline_sha = ""
        self.model = self.torch = self.pipeline = None
        if role == "worker":
            self.load_model(weights)
            self.thread = threading.Thread(target=self.run_batches, daemon=True)
            self.thread.start()
        else:
            self.ready = True

    def load_model(self, weights):
        import torch
        from lab.s1 import pipeline

        torch.set_num_threads(2)
        if not torch.cuda.is_available():
            raise RuntimeError("This CP5 worker requires the measured CUDA GPU")
        self.model_sha = hashlib.sha256(weights.read_bytes()).hexdigest()
        self.pipeline_sha = hashlib.sha256((ROOT / "lab/s1/pipeline.py").read_bytes()).hexdigest()
        for env, actual in (("MODEL_SHA256", self.model_sha), ("PIPELINE_SHA256", self.pipeline_sha)):
            if os.environ.get(env) and os.environ[env] != actual:
                raise RuntimeError(f"{env} mismatch; refusing readiness")
        state = torch.load(weights, map_location="cpu", weights_only=True)
        if not all(torch.isfinite(value).all().item() for value in state.values()):
            raise RuntimeError("Nonfinite model state")
        model = pipeline.build_model()
        model.load_state_dict(state)
        self.model = pipeline.prepare_for_inference(model, torch.device("cuda"))
        self.torch, self.pipeline = torch, pipeline
        with torch.inference_mode():
            pipeline.infer_step(self.model, torch.zeros((1, 3, 64, 64), dtype=torch.uint8, device="cuda"))
        torch.cuda.synchronize()
        self.ready = True

    def run_batches(self):
        import numpy as np
        from PIL import Image

        torch = self.torch
        while not self.stop.is_set():
            try:
                first = self.queue.get(timeout=0.1)
            except queue.Empty:
                continue
            batch = [first]
            end = time.perf_counter() + self.batch_wait
            while len(batch) < self.batch_size:
                try:
                    batch.append(self.queue.get(timeout=max(0, end - time.perf_counter())))
                except queue.Empty:
                    break
            now = time.perf_counter()
            live = []
            for job in batch:
                if now - job.enqueued > self.max_queue_age:
                    job.status, job.result = 429, {"error": "frame expired in queue"}
                    job.done.set()
                else:
                    live.append(job)
            if not live:
                continue
            try:
                images = []
                for job in live:
                    image = Image.fromarray(np.frombuffer(job.pixels, dtype=np.uint8).reshape(32, 32, 3))
                    images.append(torch.from_numpy(np.array(image.resize((64, 64), Image.BILINEAR))).permute(2, 0, 1))
                x = torch.stack(images).to("cuda", memory_format=torch.channels_last)
                with torch.inference_mode():
                    probabilities = self.pipeline.infer_step(self.model, x).float().softmax(1).cpu()
                for job, probs in zip(live, probabilities):
                    confidence, index = probs.max(0)
                    job.result = {"request_id": job.request_id, "class_id": index.item(),
                                  "label": LABELS[index.item()], "confidence": confidence.item(),
                                  "decision": "candidate" if confidence.item() >= self.confidence_threshold else "review",
                                  "model_sha256": self.model_sha}
                with self.lock:
                    self.batches += 1
                    self.batch_images += len(live)
            except Exception as error:
                self.failed, self.ready = True, False
                for job in live:
                    job.status, job.result = 503, {"error": type(error).__name__}
            finally:
                for job in live:
                    job.done.set()

    def snapshot(self):
        with self.lock:
            result = {"role": self.role, "ready": self.ready and not self.failed,
                      "active": self.active, "requests": self.requests, "errors": self.errors,
                      "pending": self.queue.qsize(), "batches": self.batches,
                      "batch_images": self.batch_images, "model_sha256": self.model_sha,
                      "pipeline_sha256": self.pipeline_sha}
        if self.torch:
            result["cuda_peak_allocated_bytes"] = self.torch.cuda.max_memory_allocated()
        return result


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def reply(self, status, value, content_type="application/json"):
        body = json.dumps(value).encode() if content_type == "application/json" else value.encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    @property
    def state(self):
        return self.server.state

    def do_GET(self):
        s = self.state
        if self.path == "/livez":
            return self.reply(500 if s.failed else 200, {"alive": not s.failed})
        if self.path == "/readyz":
            ready = s.ready and not s.failed
            if ready and s.role == "gateway":
                try:
                    with urllib.request.urlopen(s.upstream + "/readyz", timeout=0.5) as response:
                        ready = response.status == 200
                except OSError:
                    ready = False
            return self.reply(200 if ready else 503, {"ready": ready, "role": s.role})
        if self.path == "/stats":
            return self.reply(200, s.snapshot())
        if self.path == "/metrics":
            info = s.snapshot()
            metrics = "\n".join(f"visionlab_{key} {info[key]}" for key in ("active", "requests", "errors", "pending"))
            return self.reply(200, metrics + "\n", "text/plain; version=0.0.4")
        self.reply(404, {"error": "unknown endpoint"})

    def do_POST(self):
        s = self.state
        if self.path != "/classify":
            return self.reply(404, {"error": "unknown endpoint"})
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= 8192:
                return self.reply(413, {"error": "request must fit 8192 bytes"})
            payload = json.loads(self.rfile.read(length))
            pixels = validate_payload(payload)
        except (ValueError, TypeError):
            return self.reply(400, {"error": "invalid image payload"})
        with s.lock:
            s.active += 1
            s.requests += 1
        status, value = 503, {"error": "not ready"}
        try:
            if s.ready and not s.failed:
                if s.role == "gateway":
                    request = urllib.request.Request(s.upstream + "/classify", data=json.dumps(payload).encode(),
                                                     headers={"Content-Type": "application/json"})
                    with urllib.request.urlopen(request, timeout=2) as response:
                        status, value = response.status, json.load(response)
                else:
                    job = Job(pixels=pixels, request_id=payload["request_id"])
                    s.queue.put_nowait(job)
                    if job.done.wait(2):
                        status, value = job.status, job.result
                    else:
                        status, value = 504, {"error": "inference timeout"}
        except queue.Full:
            status, value = 429, {"error": "queue full"}
        except urllib.error.HTTPError as error:
            status, value = error.code, {"error": "upstream rejected request"}
        except (OSError, TimeoutError):
            status, value = 503, {"error": "upstream unavailable"}
        finally:
            with s.lock:
                s.active -= 1
                s.errors += int(status != 200)
        self.reply(status, value)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--role", choices=("gateway", "worker"), required=True)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--upstream", default="http://127.0.0.1:31871")
    parser.add_argument("--weights", type=Path, default=ROOT / "results/s1/ckpt_train_batch32.pt")
    args = parser.parse_args()
    state = State(args.role, args.upstream, args.weights)
    httpd = Server((args.host, args.port), Handler)
    httpd.state = state
    def stop(*_):
        state.ready = False
        threading.Thread(target=httpd.shutdown, daemon=True).start()
    signal.signal(signal.SIGTERM, stop)
    try:
        httpd.serve_forever(poll_interval=0.1)
    except KeyboardInterrupt:
        pass
    finally:
        state.ready = False
        state.stop.set()
        httpd.server_close()


if __name__ == "__main__":
    main()
