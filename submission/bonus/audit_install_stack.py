"""Bind signed Windows driver, wheel files, direct CUDA API and PyTorch checks."""
from __future__ import annotations

import base64
import argparse
import csv
import ctypes
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import io
import json
from pathlib import Path
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results/bonus/driver_setup"


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(4 * 1024**2):
            digest.update(chunk)
    return digest.hexdigest()


def main(after_driver=False):
    import torch
    import torch.nn.functional as F

    windows = json.loads((OUT / "windows_stack.json").read_text(encoding="utf-8"))
    driver = json.loads((ROOT / "results/bonus/driver_install_evidence.json").read_text())
    receipt = json.loads((ROOT / "results/bonus/local_install_receipt.json").read_text())
    assert windows["installed_product"][0]["InstallDate"] == "20250418"
    assert windows["gpu_signed_driver"][0]["DriverVersion"] == "32.0.15.7270"
    assert windows["gpu_signed_driver"][0]["IsSigned"]
    files = {f["name"]: f for f in windows["files"]}
    assert all(f["signature_status"] == "Valid" for f in files.values())
    assert files["oem24.inf"]["sha256"] == files["nvaci.inf"]["sha256"] == driver["cached_inf"]["sha256"]
    assert files["nvcuda.dll"]["file_version"] == files["nvlddmkm.sys"]["file_version"] == "32.0.15.7270"

    wheel = ROOT / receipt["command"][-1]
    assert sha(wheel) == receipt["wheel_sha256"]
    distribution = importlib.metadata.distribution("torch")
    wheel_files = []
    with zipfile.ZipFile(wheel) as archive:
        record = next(n for n in archive.namelist() if n.endswith(".dist-info/RECORD"))
        hashes = {name: (value, size) for name, value, size in csv.reader(io.StringIO(archive.read(record).decode()))}
        for name in ["torch/lib/cudart64_12.dll", "torch/lib/cudnn64_9.dll", "torch/lib/cublas64_12.dll", "torch/lib/torch_cuda.dll"]:
            path = Path(distribution.locate_file(name))
            actual = sha(path)
            expected, size = hashes[name]
            value = base64.urlsafe_b64encode(bytes.fromhex(actual)).rstrip(b"=").decode()
            assert expected == "sha256=" + value and path.stat().st_size == int(size), name
            wheel_files.append({"wheel_member": name, "bytes": path.stat().st_size,
                                "sha256": actual, "matches_downloaded_wheel_record": True})

    library_dir = Path(torch.__file__).parent / "lib"
    runtime = ctypes.WinDLL(str(library_dir / "cudart64_12.dll"))
    runtime.cudaMalloc.argtypes = [ctypes.POINTER(ctypes.c_void_p), ctypes.c_size_t]
    runtime.cudaMemset.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_size_t]
    runtime.cudaMemcpy.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int]
    runtime.cudaFree.argtypes = [ctypes.c_void_p]
    version, count, pointer = ctypes.c_int(), ctypes.c_int(), ctypes.c_void_p()
    assert runtime.cudaRuntimeGetVersion(ctypes.byref(version)) == 0
    assert version.value == 12060
    assert runtime.cudaGetDeviceCount(ctypes.byref(count)) == 0 and count.value >= 1
    assert runtime.cudaMalloc(ctypes.byref(pointer), 4096) == 0
    try:
        assert runtime.cudaMemset(pointer, 42, 4096) == 0
        assert runtime.cudaDeviceSynchronize() == 0
        buffer = ctypes.create_string_buffer(4096)
        assert runtime.cudaMemcpy(buffer, pointer, 4096, 2) == 0  # cudaMemcpyDeviceToHost
        assert buffer.raw == bytes([42]) * 4096
    finally:
        assert runtime.cudaFree(pointer) == 0
    cuda = ctypes.WinDLL("nvcuda.dll")
    maximum = ctypes.c_int()
    assert cuda.cuInit(0) == 0
    assert cuda.cuDriverGetVersion(ctypes.byref(maximum)) == 0
    torch.manual_seed(17)
    torch.set_num_threads(2)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    image = torch.randn(2, 3, 32, 32)
    weight = torch.randn(8, 3, 3, 3)
    reference = F.conv2d(image, weight)
    actual = F.conv2d(image.cuda(), weight.cuda()).cpu()
    assert torch.allclose(actual, reference, rtol=1e-4, atol=1e-4)
    model = torch.nn.Linear(32, 4).cuda()
    optimizer = torch.optim.SGD(model.parameters(), lr=.01)
    x = torch.randn(8, 32, device="cuda")
    before = model.weight.detach().clone()
    losses = []
    for _ in range(5):
        optimizer.zero_grad(set_to_none=True)
        loss = model(x).square().mean()
        loss.backward()
        assert all(torch.isfinite(p.grad).all() for p in model.parameters())
        optimizer.step()
        losses.append(float(loss.detach().cpu()))
    assert not torch.equal(before, model.weight) and losses[-1] < losses[0]
    pip_check = subprocess.check_output([sys.executable, "-m", "pip", "check"], text=True).strip()
    if after_driver:
        installation = json.loads((OUT / "installation.json").read_text(encoding="utf-8"))
        device_install = json.loads((OUT / "windows_device_install.json").read_text(encoding="utf-8"))
        assert installation["administrator"]
        assert device_install["driver_device_install_success_in_current_session"]
        assert any(s["exit_success"] for s in device_install["sections"])
        assert installation["exit_code"] == 259 and any("is up-to-date on device" in s for s in installation["native_output"])
        assert not installation["reboot_required"]
        assert installation["after"].endswith(", 572.70")
    result = {"verified_utc": datetime.now(timezone.utc).isoformat(), "script_sha256": sha(Path(__file__)),
              "status": "PASS", "windows_evidence": "results/bonus/driver_setup/windows_stack.json",
              "historical_driver_evidence": "results/bonus/driver_install_evidence.json",
              "pytorch_install_receipt": "results/bonus/local_install_receipt.json",
              "signed_driver_inf_kernel_user_library_consistent": True,
              "pytorch_wheel_sha256": receipt["wheel_sha256"], "installed_cuda_files": wheel_files,
              "cuda_driver_api_max_version": maximum.value, "cuda_runtime_api_version": version.value,
              "runtime_direct_api": {"cudaGetDeviceCount": count.value, "allocation_bytes": 4096,
                                     "cudaMalloc_Memset_Synchronize_Memcpy_Free": "PASS", "all_4096_bytes_verified": True},
              "torch": torch.__version__, "torch_cuda_runtime": torch.version.cuda,
              "cudnn_version": torch.backends.cudnn.version(),
              "cudnn_convolution_abs_max": float((actual - reference).abs().max()),
              "backward_all_gradients_finite": True, "optimizer_updated_weights": True, "losses": losses,
              "pip_check": pip_check, "driver_install_performed_in_this_run": after_driver,
              "new_driver_install_requires_windows_uac": not windows["is_administrator"],
              "official_bonus_score": None}
    path = OUT / ("stack_audit_after_driver.json" if after_driver else "stack_audit.json")
    assert not path.exists()
    path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(result, indent=2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--after-driver", action="store_true")
    main(parser.parse_args().after_driver)
