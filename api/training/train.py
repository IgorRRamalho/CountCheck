"""Single-class YOLO-style grid detector. All training examples are procedural."""

import argparse
import math
import random
from pathlib import Path
from random import randint, uniform

import cv2
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

SIZE, STRIDE = 320, 16


def carton(image, x, y, w, h):
    # Draw relative to the carton, then rotate all faces and details together.
    angle = uniform(-0.08, 0.08) if random.random() < 0.7 else uniform(-0.45, 0.45)
    cosine, sine = math.cos(angle), math.sin(angle)
    u, v = uniform(-0.09, 0.09), uniform(0.02, 0.32)
    r = randint(113, 241)
    base = (r, r * uniform(0.65, 0.85), r * uniform(0.38, 0.68))

    def project(points):
        return np.int32(
            [
                (x + w * a * cosine - h * b * sine, y + h * b * cosine + w * a * sine)
                for a, b in points
            ]
        )

    def quad(a, b, c, d, factor, delta=(0, 0)):
        du, dv = delta
        vertices = project([(a, b), (c, b), (c + du, d + dv), (a + du, d + dv)])
        cv2.fillConvexPoly(image, vertices, tuple(t * factor for t in base))
        return vertices

    def rect(a, b, c, d, color):
        cv2.fillConvexPoly(image, project([(a, b), (c, b), (c, d), (a, d)]), color)

    quad(-0.46, -0.4, 0.56, 0.57, uniform(0.08, 0.33))
    top = quad(-0.5, -0.5, 0.5, 0.5 - v, 1)
    front = quad(-0.5, 0.5 - v, 0.5, 0.5 - v, uniform(0.36, 0.82), (u, v))
    edge = 0.5 if u > 0 else -0.5
    quad(edge, -0.5, edge, 0.5 - v, 0.61, (u, v))
    if random.random() < 0.85:
        if random.random() < 0.7:
            quad(-0.5, -0.06 - v / 2, 0.5, 0.06 - v / 2, uniform(0.74, 1.2))
            quad(-0.5, -v / 2, 0.5, -v / 2, 0.55)
        else:
            quad(-0.07, -0.5, 0.07, 0.5 - v, uniform(0.75, 1.16))
    if random.random() < 0.85:
        a, b = random.choice([-0.442, 0.19]), random.choice([-0.44, 0.20 - v])
        white = randint(180, 255)
        rect(a, b, a + 0.26, b + 0.22, (white,) * 3)
        for i in range(1, 11):
            shade = randint(20, 200)
            rect(a + i * 0.022, b + 0.04, a + i * 0.022, b + 0.09, (shade,) * 3)
        rect(a + 0.03, b + 0.16, a + 0.19, b + 0.16, (130,) * 3)
    if random.random() < 0.65:
        cv2.polylines(
            image,
            [
                project(
                    [
                        (0.29, 0.27 - v),
                        (0.433, 0.27 - v),
                        (0.433, 0.43 - v),
                        (0.29, 0.43 - v),
                    ]
                )
            ],
            True,
            (30, 26, 17),
            1,
        )
    return cv2.boundingRect(np.vstack((top, front)))


def sample():
    image = np.empty((SIZE, SIZE, 3), dtype=np.uint8)
    ambient = randint(25, 222)
    image[:] = [max(0, min(255, ambient + randint(-19, 19))) for _ in range(3)]
    for _ in range(randint(0, 7)):
        x, y = randint(0, SIZE), randint(0, SIZE)
        cv2.rectangle(
            image,
            (x, y),
            (x + randint(2, 140), y + randint(2, 180)),
            tuple(randint(0, 255) for _ in range(3)),
            -1,
        )
    if random.random() < 0.5:
        for x in (3, SIZE - 5):
            cv2.line(image, (x, 0), (x, SIZE), (222, 174, 39), randint(1, 6))

    target = np.zeros((5, SIZE // STRIDE, SIZE // STRIDE), dtype=np.float32)
    cols, rows = random.choice([(4, 3), (4, 3), (5, 4), (3, 3), (3, 2), (2, 2), (2, 1)])
    cell_w, cell_h = SIZE / cols, SIZE / rows
    scale = uniform(0.55, 0.88)
    density = uniform(0.15, 1.22)
    for j in range(rows):
        for i in range(cols):
            if random.random() > density:
                continue
            x, y = (
                (i + uniform(0.43, 0.57)) * cell_w,
                (j + uniform(0.43, 0.57)) * cell_h,
            )
            w, h = (
                cell_w * scale * uniform(0.84, 1.04),
                cell_h * scale * uniform(0.78, 1.06),
            )
            a, b, w, h = carton(image, x, y, w, h)
            cx, cy = (a + w / 2) / STRIDE, (b + h / 2) / STRIDE
            # Supervise a small neighborhood so boundary centers remain detectable.
            for row in range(math.ceil(cy - 1.45), math.floor(cy + 0.45) + 1):
                for col in range(math.ceil(cx - 1.45), math.floor(cx + 0.45) + 1):
                    if 0 <= col < SIZE // STRIDE and 0 <= row < SIZE // STRIDE:
                        target[:, row, col] = (
                            1,
                            cx - col - 0.5,
                            cy - row - 0.5,
                            math.log(w / 80),
                            math.log(h / 80),
                        )
    if random.random() < 0.65:
        image = cv2.GaussianBlur(image, (5, 5), uniform(0.45, 1.5))
    return image, target


def network():
    layers = []
    prev = 3
    for channels, stride in [
        (16, 2),
        (24, 2),
        (32, 2),
        (48, 1),
        (64, 2),
        (80, 1),
        (80, 1),
        (80, 1),
        (64, 1),
    ]:
        layers.extend(
            [
                nn.Conv2d(prev, channels, 3, stride, 1, bias=False),
                nn.BatchNorm2d(channels),
                nn.SiLU(),
            ]
        )
        prev = channels
    return nn.Sequential(*layers, nn.Conv2d(prev, 5, 1))


def train(steps, batch, output):
    random.seed(4081)
    torch.manual_seed(4081)
    cv2.setNumThreads(1)
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    model = network().to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=0.002)
    scheduler = torch.optim.lr_scheduler.OneCycleLR(
        optimizer, 0.003, steps, pct_start=0.1
    )
    for step in range(1, steps + 1):
        images, targets = zip(*(sample() for _ in range(batch)))
        x = (
            torch.from_numpy(np.stack(images)).to(device).permute(0, 3, 1, 2).float()
            / 255
        )
        y = torch.from_numpy(np.stack(targets)).to(device)
        output_grid = model(x + 0.025 * torch.randn_like(x))
        conf = output_grid[:, 0]
        mask = y[:, 0]
        classification = F.binary_cross_entropy_with_logits(
            conf, mask, reduction="none"
        )
        focal = (mask - conf.sigmoid()).square()
        location = (output_grid[:, 1:] - y[:, 1:]).square().sum(1)
        loss = (
            classification * focal * (1 + mask) + mask * location * 2
        ).sum() / mask.sum().clamp(min=1)
        optimizer.zero_grad()
        loss.backward()
        optimizer.step()
        scheduler.step()
        if step % 100 == 0 or step == 1:
            print(step, device, loss.item(), flush=True)
        if step % 500 == 0 or step == steps:
            export = network()
            export.load_state_dict(model.state_dict())
            torch.onnx.export(
                export.eval(),
                torch.zeros(1, 3, SIZE, SIZE),
                str(output),
                input_names=["rgb"],
                output_names=["grid"],
                opset_version=17,
                dynamo=False,
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--steps", type=int, default=3000)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "models/cartons.onnx",
    )
    train(**vars(parser.parse_args()))
