"""Verify the installed local NVIDIA stack without asserting driver installation."""
from __future__ import annotations

import argparse
import ctypes
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

from submission.bonus.paths import result_path

ROOT = Path(__file__).resolve().parents[2]


def main(tag=""):
    import torch
    import torch.nn.functional as F

    torch.set_num_threads(2)
    torch.manual_seed(17)
    driver_text = subprocess.check_output(["nvidia-smi", "--query-gpu=name,driver_version,memory.total", "--format=csv,noheader"], text=True).strip()
    cuda_driver = ctypes.WinDLL("nvcuda.dll")
    assert cuda_driver.cuInit(0) == 0
    driver_api = ctypes.c_int()
    assert cuda_driver.cuDriverGetVersion(ctypes.byref(driver_api)) == 0
    assert torch.cuda.is_available()
    a, b = torch.randn(128, 128), torch.randn(128, 128)
    gpu = a.cuda() @ b.cuda()
    torch.cuda.synchronize()
    matmul_error = float((gpu.cpu() - a @ b).abs().max())
    assert torch.allclose(gpu.cpu(), a @ b, rtol=1e-4, atol=1e-4)
    image = torch.randn(4, 3, 32, 32)
    weight = torch.randn(8, 3, 3, 3)
    cpu = F.conv2d(image, weight)
    conv = F.conv2d(image.cuda(), weight.cuda()).cpu()
    conv_error = float((cpu - conv).abs().max())
    assert torch.allclose(cpu, conv, rtol=1e-4, atol=1e-4)
    x = torch.randn(8, 32, device="cuda", requires_grad=True)
    layer = torch.nn.Linear(32, 4).cuda()
    optimizer = torch.optim.SGD(layer.parameters(), lr=0.01)
    original = layer.weight.detach().clone()
    losses = []
    for _ in range(5):
        optimizer.zero_grad(set_to_none=True)
        loss = layer(x).square().mean()
        loss.backward()
        assert all(p.grad is not None and torch.isfinite(p.grad).all() for p in layer.parameters())
        optimizer.step()
        losses.append(float(loss.detach().cpu()))
    assert not torch.equal(original, layer.weight)
    assert losses[-1] < losses[0]
    result = {"created_utc": datetime.now(timezone.utc).isoformat(),
              "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "python": sys.version, "driver_query": driver_text, "cuDriverGetVersion": driver_api.value,
              "torch": torch.__version__, "torch_cuda_runtime": torch.version.cuda,
              "cudnn": torch.backends.cudnn.version(), "compute_capability": list(torch.cuda.get_device_capability()),
              "nvcc_on_path": shutil.which("nvcc"),
              "checks": {"nvidia_smi": True, "driver_api_cuInit": True, "pytorch_cuda": True,
                         "matmul_cpu_gpu": True, "convolution_cpu_gpu": True,
                         "backward_finite": True, "optimizer_updates_weight": True,
                         "training_loss_decreases": True},
              "matmul_abs_max": matmul_error, "convolution_abs_max": conv_error, "losses": losses,
              "installation_evidence": {"driver": "Historical successful NVIDIA installer record: results/bonus/driver_install_evidence.json; installation predates lab",
                                        "cuda": "CUDA12.6 runtime/cuDNN9 DLLs installed with PyTorch wheel; not a standalone toolkit install",
                                        "pytorch": "Pinned local wheel reinstalled without dependency/version changes; see results/bonus/install_pytorch_cuda.log"},
              "full_self_install_bonus_claimed": False}
    path = result_path("bonus/verification_ladder" + ("_" + tag if tag else "") + ".json")
    assert not path.exists()
    path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--tag", default="", choices=["", "after_install"])
    main(parser.parse_args().tag)
