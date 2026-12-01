"""YOLOX-tiny: synchronized GPU and CPU-stage measurements, no training."""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.metadata
import json
import platform
from pathlib import Path
import statistics
import subprocess
import sys
import time
from datetime import datetime, timezone

from submission.bonus.paths import result_path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "data/yolox/YOLOX"
sys.path.insert(0, str(SOURCE))

import cv2
import numpy as np
import torch
from yolox.exp import get_exp
from yolox.utils import postprocess

SIZE = 416
CONF = 0.25
NMS = 0.45


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def metadata():
    return {"created_utc": datetime.now(timezone.utc).isoformat(), "python": sys.version,
            "platform": platform.platform(), "gpu": torch.cuda.get_device_name(),
            "torch": torch.__version__, "cuda_runtime": torch.version.cuda,
            "cudnn": torch.backends.cudnn.version(),
            "packages": {n: importlib.metadata.version(n) for n in
                         ["torchvision", "numpy", "opencv-python", "onnx", "onnxruntime-gpu"]},
            "script_sha256": sha(__file__), "weights_sha256": sha(ROOT / "data/yolox/yolox_tiny.pth"),
            "image_sha256": sha(SOURCE / "assets/dog.jpg"),
            "source_commit": subprocess.check_output(["git", "-c", f"safe.directory={SOURCE.as_posix()}", "-C", str(SOURCE), "rev-parse", "HEAD"], text=True).strip(),
            "git_head": subprocess.check_output(["git", "-c", f"safe.directory={ROOT.as_posix()}", "rev-parse", "HEAD"], text=True).strip(),
            "input": [3, SIZE, SIZE], "conf_threshold": CONF, "nms_iou_threshold": NMS,
            "torch_cpu_threads": torch.get_num_threads(), "opencv_threads": cv2.getNumThreads()}


def model():
    exp = get_exp(None, "yolox-tiny")
    result = exp.get_model().eval()
    # Official upstream release. Restricted weights-only loading works without executing pickle code.
    checkpoint = torch.load(ROOT / "data/yolox/yolox_tiny.pth", map_location="cpu", weights_only=True)
    result.load_state_dict(checkpoint["model"], strict=True)
    return result


def preprocess(image):
    # Same BGR, top-left letterbox, 114 padding, 0..255 float32 contract as
    # yolox.data.data_augment.preproc / ValTransform(legacy=False).
    ratio = min(SIZE / image.shape[0], SIZE / image.shape[1])
    resized = cv2.resize(image, (int(image.shape[1] * ratio), int(image.shape[0] * ratio)), interpolation=cv2.INTER_LINEAR)
    padded = np.full((SIZE, SIZE, 3), 114, dtype=np.uint8)
    padded[:resized.shape[0], :resized.shape[1]] = resized
    return np.ascontiguousarray(padded.transpose(2, 0, 1), dtype=np.float32)


def detections(output):
    # Both conversion and NMS execute on CPU, with identical FP32 thresholds.
    rows = postprocess(torch.from_numpy(output.copy()).float(), 80, CONF, NMS)
    return [np.empty((0, 7), dtype=np.float32) if r is None else r.numpy() for r in rows]


def compare(reference, output):
    assert np.isfinite(output).all()
    diff = np.abs(reference - output)
    ref, got = detections(reference[:1])[0], detections(output[:1])[0]
    matches, ious, score_errors = [], [], []
    unused = set(range(len(got)))
    for row in ref:
        candidates = [i for i in unused if got[i, 6] == row[6]]
        best = None
        for i in candidates:
            other = got[i]
            intersection = np.maximum(0, np.minimum(row[2:4], other[2:4]) - np.maximum(row[:2], other[:2])).prod()
            area1 = np.maximum(0, row[2:4] - row[:2]).prod()
            area2 = np.maximum(0, other[2:4] - other[:2]).prod()
            iou = float(intersection / (area1 + area2 - intersection + 1e-9))
            if best is None or iou > best[0]:
                best = (iou, i)
        if best is not None:
            iou, i = best
            unused.remove(i)
            matches.append(int(row[6]))
            ious.append(iou)
            score_errors.append(float(abs(row[4] * row[5] - got[i, 4] * got[i, 5])))
    # Predeclared demo-image guard, not a substitute for COCO mAP evaluation.
    valid = (len(ref) == len(got) == len(matches) and len(matches) > 0
             and min(ious) >= 0.95 and max(score_errors) <= 0.02)
    return {"raw_box_abs_max": float(diff[..., :4].max()),
            "raw_box_abs_p99": float(np.percentile(diff[..., :4], 99)),
            "raw_score_abs_max": float(diff[..., 4:].max()),
            "raw_mean_abs": float(diff.mean()), "reference_detections": len(ref),
            "candidate_detections": len(got), "matched_classes": matches,
            "matched_min_iou": min(ious) if ious else 0,
            "matched_max_score_abs": max(score_errors) if score_errors else None,
            "demo_guard_pass": bool(valid)}


def summarize(rows, batch):
    keys = rows[0]
    medians = {k: statistics.median(row[k] for row in rows) for k in keys}
    return {"median_ms": medians,
            "end_to_end_p95_ms": float(np.percentile([r["total_ms"] for r in rows], 95)),
            "images_per_s": batch * 1000 / medians["total_ms"],
            "forward_images_per_s": batch * 1000 / medians["forward_ms"]}


@torch.inference_mode()
def pytorch(args):
    image = cv2.imread(str(SOURCE / "assets/dog.jpg"))
    assert image is not None and torch.cuda.is_available()
    torch.backends.cudnn.benchmark = True
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    base = model().cuda()
    one = torch.from_numpy(preprocess(image)[None]).cuda()
    reference = base(one).float().cpu().numpy()
    configs = [("baseline", 1, False, False), ("batch4", 4, False, False),
               ("batch8", 8, False, False), ("fp16", 1, True, False),
               ("channels_last", 1, False, True), ("fp16_channels_last_batch4", 4, True, True)]
    result = {"environment": metadata(), "warmup": args.warmup, "repeats": args.repeats,
              "sample_contract": "same decoded dog.jpg repeated within each batch; disk read excluded",
              "guard": "same class/count after CPU NMS; matched IoU >= .95; score abs <= .02; finite raw output",
              "reference_detections": detections(reference)[0].tolist(), "runs": []}
    for name, batch, half, channels_last in configs:
        print("START", name, flush=True)
        current = copy.deepcopy(base)
        if half:
            current.half()
        fmt = torch.channels_last if channels_last else torch.contiguous_format
        current.to(memory_format=fmt)
        dtype = torch.float16 if half else torch.float32
        torch.cuda.reset_peak_memory_stats()

        def step():
            torch.cuda.synchronize()
            start = time.perf_counter()
            cpu = np.stack([preprocess(image) for _ in range(batch)])
            after_pre = time.perf_counter()
            tensor = torch.from_numpy(cpu).to(device="cuda", dtype=dtype, memory_format=fmt)
            torch.cuda.synchronize()
            after_h2d = time.perf_counter()
            output = current(tensor)
            torch.cuda.synchronize()
            after_forward = time.perf_counter()
            numpy_output = output.float().cpu().numpy()
            torch.cuda.synchronize()
            after_d2h = time.perf_counter()
            detections(numpy_output)
            end = time.perf_counter()
            values = [start, after_pre, after_h2d, after_forward, after_d2h, end]
            names = ["preprocess_ms", "h2d_ms", "forward_ms", "d2h_ms", "nms_cpu_ms"]
            row = {key: (b - a) * 1000 for key, a, b in zip(names, values, values[1:])}
            row["total_ms"] = (end - start) * 1000
            return row, numpy_output

        cold, output = step()
        guard = compare(np.repeat(reference, batch, axis=0), output)
        assert guard["demo_guard_pass"], guard
        for _ in range(args.warmup):
            step()
        rows = [step()[0] for _ in range(args.repeats)]
        record = {"tag": name, "batch": batch, "fp16": half, "channels_last": channels_last,
                  "cold_ms": cold, "samples": rows, "comparison": guard,
                  "peak_allocated_mib": torch.cuda.max_memory_allocated() / 2**20,
                  **summarize(rows, batch)}
        result["runs"].append(record)
        print(name, json.dumps({k: record[k] for k in ["images_per_s", "median_ms", "comparison"]}), flush=True)
        del current, output
        torch.cuda.empty_cache()
    output_path = result_path("yolox/benchmark_pytorch.json")
    assert not output_path.exists(), "Refusing to overwrite raw results"
    output_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


@torch.inference_mode()
def onnx_run(args):
    import onnx
    import onnxruntime as ort

    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    image = cv2.imread(str(SOURCE / "assets/dog.jpg"))
    cpu = preprocess(image)[None]
    current = model().cuda()
    tensor = torch.from_numpy(cpu).cuda()
    reference = current(tensor).float().cpu().numpy()
    path = ROOT / "data/yolox/yolox_tiny_416.onnx"
    torch.onnx.export(current, tensor, str(path), input_names=["images"], output_names=["output"],
                      opset_version=17, dynamo=False)
    onnx.checker.check_model(onnx.load(path))
    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    options.inter_op_num_threads = 1
    options.enable_profiling = True
    options.profile_file_prefix = str(result_path("yolox/ort_profile"))
    # Importing torch first loads CUDA 12 / cuDNN 9 DLLs (official ORT recommendation).
    session = ort.InferenceSession(str(path), sess_options=options, providers=[
        ("CUDAExecutionProvider", {"gpu_mem_limit": str(1024**3), "cudnn_conv_algo_search": "HEURISTIC", "use_tf32": "0"}),
        "CPUExecutionProvider"])
    session.disable_fallback()
    assert session.get_providers()[0] == "CUDAExecutionProvider", session.get_providers()
    output = session.run(["output"], {"images": cpu})[0]
    guard = compare(reference, output)
    assert guard["demo_guard_pass"], guard
    assert np.allclose(reference, output, rtol=1e-3, atol=1e-3)
    # End profiling before warmup/timing; retain the real placement evidence.
    profile_path = Path(session.end_profiling())

    def step():
        torch.cuda.synchronize()
        start = time.perf_counter()
        prepared = preprocess(image)[None]
        after_pre = time.perf_counter()
        output = session.run(["output"], {"images": prepared})[0]
        torch.cuda.synchronize()
        after_infer = time.perf_counter()
        detections(output)
        end = time.perf_counter()
        # ORT session.run includes H2D + graph + D2H, unlike PT forward alone.
        return {"preprocess_ms": (after_pre - start) * 1000,
                "session_h2d_forward_d2h_ms": (after_infer - after_pre) * 1000,
                "nms_cpu_ms": (end - after_infer) * 1000,
                "total_ms": (end - start) * 1000}

    cold = step()
    for _ in range(args.warmup):
        step()
    rows = [step() for _ in range(args.repeats)]
    events = json.loads(profile_path.read_text(encoding="utf-8"))
    providers = {}
    node_names = {}
    for event in events:
        provider = event.get("args", {}).get("provider")
        if provider:
            providers[provider] = providers.get(provider, 0) + 1
            node_names.setdefault(provider, set()).add(event["name"])
    assert providers.get("CUDAExecutionProvider", 0) > 0, "No real CUDA kernels in ORT profile"
    medians = {k: statistics.median(r[k] for r in rows) for k in rows[0]}
    result = {"environment": metadata(), "warmup": args.warmup, "repeats": args.repeats,
              "onnx_bytes": path.stat().st_size, "onnx_sha256": sha(path), "opset": 17,
              "input_shape": list(cpu.shape), "output_shape": list(output.shape),
              "providers": session.get_providers(), "profile_provider_events": providers,
              "profile_unique_nodes": {k: sorted(v) for k, v in node_names.items()},
              "profile_file": profile_path.relative_to(ROOT).as_posix(),
              "comparison": guard, "raw_allclose_rtol_1e_minus3_atol_1e_minus3": True,
              "cold_ms": cold, "samples": rows, "median_ms": medians,
              "images_per_s": 1000 / medians["total_ms"],
              "end_to_end_p95_ms": float(np.percentile([r["total_ms"] for r in rows], 95)),
              "profiling_enabled_during_timing": False}
    out = result_path("yolox/benchmark_onnx.json")
    assert not out.exists(), "Refusing to overwrite raw results"
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ["providers", "profile_provider_events", "comparison", "median_ms", "images_per_s"]}), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["pytorch", "onnx"])
    parser.add_argument("--warmup", type=int, default=10)
    parser.add_argument("--repeats", type=int, default=31)
    args = parser.parse_args()
    torch.set_num_threads(2)
    cv2.setNumThreads(1)
    (pytorch if args.mode == "pytorch" else onnx_run)(args)


if __name__ == "__main__":
    main()
