"""Section 1 · the pipeline you optimise.

This file trains ResNet-18 for one epoch on 10k parcel-sized images and then
serves batched predictions. It is correct, and it is slow ON PURPOSE in
several places. Do not guess which: profile first (`python run.py s1 profile`),
name the bottleneck, change ONE thing, re-measure (`python run.py s1 bench --tag ...`).

Contract with the frozen benchmark (lab/s1/bench.py) — keep these names:
    build_model() -> nn.Module
    make_optimizer(model) -> torch.optim.Optimizer
    train_loader() / infer_loader() -> iterable of (x, y)   x: uint8 or float, any layout
    train_one_epoch(model, opt, loader, device) -> list[float]  (per-step losses)
    prepare_for_inference(model, device) -> nn.Module
    infer_step(model, x_on_device) -> logits   (x already moved by the bench)
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
import torch
import torch.nn.functional as F
import torchvision
from PIL import Image

from lab.common import DATA

IMAGE_SIZE = 64          # the camera crop size used at the sorting station
BATCH_SIZE = 16
INFER_BATCH = 128
NUM_WORKERS = 0
USE_AMP = True
MEAN, STD = (0.491, 0.482, 0.447), (0.247, 0.243, 0.262)


class ParcelImages(torch.utils.data.Dataset):
    def __init__(self, split: str):
        d = np.load(DATA / "cifar10k.npz")
        self.x, self.y = d[f"x_{split}"], d[f"y_{split}"]

    def __len__(self):
        return len(self.y)

    def __getitem__(self, i):
        img = Image.fromarray(self.x[i]).resize((IMAGE_SIZE, IMAGE_SIZE), Image.BILINEAR)
        # Keep the reference PIL resize; transfer bytes and normalise by batch.
        x = torch.from_numpy(np.array(img)).permute(2, 0, 1)
        return x, int(self.y[i])


@lru_cache(maxsize=4)
def _normalization_tensors(device):
    mean = torch.tensor(MEAN, device=device).view(1, 3, 1, 1)
    std = torch.tensor(STD, device=device).view(1, 3, 1, 1)
    return mean, std


def _prepare_images(x):
    mean, std = _normalization_tensors(x.device)
    return x.float().div_(255).sub_(mean).div_(std)


def build_model() -> torch.nn.Module:
    return torchvision.models.resnet18(num_classes=10).to(memory_format=torch.channels_last)


def make_optimizer(model):
    return torch.optim.SGD(model.parameters(), lr=0.05, momentum=0.9, weight_decay=5e-4)


def train_loader():
    return torch.utils.data.DataLoader(ParcelImages("train"), batch_size=BATCH_SIZE,
                                       shuffle=True, num_workers=NUM_WORKERS)


def infer_loader():
    return torch.utils.data.DataLoader(ParcelImages("test"), batch_size=INFER_BATCH,
                                       shuffle=False, num_workers=NUM_WORKERS)


def train_one_epoch(model, opt, loader, device) -> list[float]:
    model.train()
    amp_enabled = USE_AMP and device.type == "cuda"
    scaler = torch.amp.GradScaler("cuda", enabled=amp_enabled)
    losses = []
    for step, (x, y) in enumerate(loader):
        x = x.to(device, memory_format=torch.channels_last)
        x = _prepare_images(x)
        y = y.to(device)
        with torch.autocast(device_type=device.type, dtype=torch.float16, enabled=amp_enabled):
            loss = F.cross_entropy(model(x), y)
        opt.zero_grad()
        scaler.scale(loss).backward()
        scaler.step(opt)
        scaler.update()
        # Retain detached scalar tensors; copy them to the CPU once per epoch.
        losses.append(loss.detach())
        if step % 100 == 0:
            recent = torch.stack(losses[-100:]).mean().item()
            print(f"  step {step:4d}  loss {recent:.3f}")
    return torch.stack(losses).cpu().tolist()


def prepare_for_inference(model, device):
    return model.to(device).eval()


@torch.no_grad()
def infer_step(model, x):
    x = x.contiguous(memory_format=torch.channels_last)
    x = _prepare_images(x)
    with torch.autocast(device_type=x.device.type, dtype=torch.float16,
                        enabled=USE_AMP and x.is_cuda):
        return model(x)
