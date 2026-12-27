"""Train a one-class, multiscale detector from scratch with real and synthetic data."""

import argparse
import math
import random
from pathlib import Path

import cv2
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from .train import SIZE, STRIDE, sample


def block(cin, cout, stride=1):
    return nn.Sequential(
        nn.Conv2d(cin, cout, 3, stride, padding=1, bias=False),
        nn.BatchNorm2d(cout),
        nn.SiLU(),
    )


class Cartons(nn.Module):
    def __init__(self):
        super().__init__()
        self.stem = nn.Sequential(
            block(3, 16, 2),
            block(16, 24, 2),
            block(24, 40, 2),
            block(40, 40),
            block(40, 40),
        )
        self.local = nn.Sequential(block(40, 64, 2), block(64, 64))
        self.context = nn.Sequential(
            block(64, 96, 2), block(96, 96), block(96, 96), block(96, 96)
        )
        self.head = nn.Sequential(
            block(160, 96), block(96, 80), block(80, 64), nn.Conv2d(64, 5, 1)
        )

    def forward(self, x):
        fine = self.local(self.stem(x))
        coarse = F.interpolate(self.context(fine), scale_factor=2, mode="nearest")
        return self.head(torch.cat([fine, coarse], dim=1))


def encode(boxes):
    grid = SIZE // STRIDE
    target = np.zeros((5, grid, grid), np.float32)
    distance = np.full((grid, grid), 2.0)
    for x, y, r, b in boxes.tolist():
        cx = (x + r) * grid / 2
        cy = (y + b) * grid / 2
        w, h = (r - x) * SIZE, (b - y) * SIZE
        if min(w, h) < 9 or max(w, h) < 17:
            continue
        for j in (math.floor(cy - 0.5), math.floor(cy - 0.5) + 1):
            for i in (math.floor(cx - 0.5), math.floor(cx - 0.5) + 1):
                dx, dy = cx - i - 0.5, cy - j - 0.5
                d = dx * dx + dy * dy
                if 0 <= i < grid and 0 <= j < grid and d < 0.88 and d < distance[j, i]:
                    distance[j, i] = d
                    target[:, j, i] = [1, dx, dy, math.log(w / 80), math.log(h / 80)]
    return target


def read_cache(root, category):
    result = []
    for path in sorted((root / "train" / category).glob("*.npz")):
        with np.load(path, allow_pickle=False) as row:
            result.append((row["image"], row["boxes"]))
    if not result:
        raise ValueError(f"No samples for {category}. Run photos.py first.")
    return result


def augment(image, boxes, dense):
    rand = random.uniform
    size = image.shape[0]
    scale = rand(0.84, 2.45) if dense else rand(0.48, 1.40)
    if random.random() < 0.2:
        scale = rand(0.90, 1.09)
    angle = rand(-3, 3) if dense else rand(-12, 12)
    matrix = cv2.getRotationMatrix2D((size / 2, size / 2), angle, SIZE * scale / size)
    # Perspective changes and aspect ratios vary between phone and fixed cameras.
    stretch = rand(0.88, 1.12) if dense else rand(0.72, 1.28)
    matrix[0, :2] *= stretch
    matrix[0, 2] += SIZE * scale * (1 - stretch) / 2
    shift = abs(scale - 1) * 0.49 + 0.035
    matrix[:, 2] += (
        np.array([rand(-shift, shift), rand(-shift, shift)]) * SIZE + (SIZE - size) / 2
    )
    if random.random() < 0.5:
        matrix[0] *= -1
        matrix[0, 2] += SIZE
    if random.random() < 0.10:
        matrix[1] *= -1
        matrix[1, 2] += SIZE
    pad = random.randint(25, 205)
    warped = cv2.warpAffine(image, matrix, (SIZE, SIZE), borderValue=(pad,) * 3)
    points = boxes[:, [0, 1, 2, 1, 2, 3, 0, 3]].reshape(-1, 4, 2) * size
    points = (points @ matrix[:, :2].T + matrix[:, 2]) / SIZE
    xy0, xy1 = points.min(1), points.max(1)
    rect = np.clip(np.concatenate((xy0, xy1), 1), 0, 1)
    visible = np.prod(rect[:, 2:] - rect[:, :2], 1)
    keep = visible > 0.48 * np.prod(xy1 - xy0, 1)
    if random.random() < 0.12:
        warped = cv2.GaussianBlur(warped, (3, 3), rand(0.45, 1.2))
    return warped, rect[keep]


def batch_item(data):
    p = random.random()
    if p < 0.19:
        return sample()
    key = "freezer" if p < 0.50 else ("pallet" if p < 0.75 else "rack")
    img, boxes = augment(*random.choice(data[key]), key != "freezer")
    return img, encode(boxes)


def train(root, output, steps, batch):
    random.seed(1907)
    torch.manual_seed(1907)
    cv2.setNumThreads(1)
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    data = {
        key: read_cache(root / "cache", key) for key in ("freezer", "rack", "pallet")
    }
    model = Cartons().to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=0.002)
    schedule = torch.optim.lr_scheduler.OneCycleLR(
        optimizer, 0.003, steps, pct_start=0.1
    )
    for step in range(1, steps + 1):
        images, labels = zip(*(batch_item(data) for _ in range(batch)))
        x = (
            torch.from_numpy(np.stack(images)).to(device).permute(0, 3, 1, 2).float()
            / 255
        )
        y = torch.from_numpy(np.stack(labels)).to(device)
        x = x * (0.75 + 0.5 * torch.rand(batch, 1, 1, 1, device=device))
        x = (
            x
            + 0.12 * torch.rand(batch, 3, 1, 1, device=device)
            - 0.06
            + 0.018 * torch.randn_like(x)
        )
        out = model(x.clamp(0, 1))
        conf, mask = out[:, 0], y[:, 0]
        bce = F.binary_cross_entropy_with_logits(conf, mask, reduction="none")
        location = F.smooth_l1_loss(
            out[:, 1:], y[:, 1:], beta=0.30, reduction="none"
        ).sum(1)
        pixel_loss = (
            bce * (mask - conf.sigmoid()).square() * (1 + mask) + mask * location * 0.9
        )
        loss = (pixel_loss.sum((1, 2)) / mask.sum((1, 2)).clamp(min=10)).mean()
        optimizer.zero_grad()
        loss.backward()
        optimizer.step()
        schedule.step()
        if step % 100 == 0 or step == 1:
            print(step, device, loss.item(), flush=True)
        if step % 500 == 0 or step == steps:
            export = Cartons()
            export.load_state_dict(model.state_dict())
            torch.onnx.export(
                export.eval(),
                torch.zeros(1, 3, SIZE, SIZE),
                str(output.with_name(f"{output.stem}-{step}.onnx")),
                input_names=["rgb"],
                output_names=["grid"],
                dynamic_axes={
                    "rgb": {2: "height", 3: "width"},
                    "grid": {2: "rows", 3: "cols"},
                },
                opset_version=17,
                dynamo=False,
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--steps", type=int, default=6500)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--output", type=Path, required=True)
    train(**vars(parser.parse_args()))
