"""Inference on RGB images. Output rectangles use fractions of the original frame."""

import os
from pathlib import Path
from time import perf_counter

import numpy as np
import onnxruntime as ort
from PIL import Image

options = ort.SessionOptions()
options.intra_op_num_threads = 2
model = ort.InferenceSession(
    str(Path(__file__).parent / "models/cartons.onnx"),
    sess_options=options,
    providers=["CPUExecutionProvider"],
)
threshold = float(os.getenv("CONFIDENCE", "0.55"))
if not 0 < threshold < 1:
    raise ValueError("CONFIDENCE deve estar entre 0 e 1.")


def overlap(a, b):
    width = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    height = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    union = (
        (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - width * height
    )
    return width * height / union if union else 0


def resize(image, side, *, padding=0):
    size = side - 2 * padding
    rgb = np.asarray(
        image.resize((size, size), Image.Resampling.BILINEAR, reducing_gap=2.0)
    )
    if padding:
        rgb = np.pad(rgb, ((padding, padding), (padding, padding), (0, 0)), mode="edge")
    return rgb


def proposals(rgb, *, flip=False, padding=0):
    side = rgb.shape[0]
    if flip:
        rgb = rgb[:, ::-1]
    tensor = rgb.astype(np.float32).transpose(2, 0, 1)[None] / 255.0
    grid = model.run(None, {"rgb": tensor})[0][0]
    scores = 1 / (1 + np.exp(-np.clip(grid[0], -60, 60)))
    rows, cols = np.where(scores >= min(threshold, 0.30))
    cx = (cols + 0.5 + grid[1, rows, cols]) * 16
    cy = (rows + 0.5 + grid[2, rows, cols]) * 16
    half_w, half_h = np.exp(np.clip(grid[3:, rows, cols], -8, 5)) * 40
    if flip:
        cx = side - cx
    size = side - 2 * padding
    cx, cy = (cx - padding) / size, (cy - padding) / size
    half_w, half_h = half_w / size, half_h / size
    rects = np.column_stack(
        (scores[rows, cols], cx - half_w, cy - half_h, cx + half_w, cy + half_h)
    )
    inside = (cx > 0) & (cy > 0) & (cx < 1) & (cy < 1)
    return np.clip(rects[inside], 0, 1)


def merge(primary, mirrored):
    # Each view gets at most one vote. Multiple adjacent grid cells often
    # regress to the same box, which is not independent evidence.
    rects = np.concatenate((primary, mirrored))
    flipped = np.arange(len(rects)) >= len(primary)
    areas = (rects[:, 3] - rects[:, 1]) * (rects[:, 4] - rects[:, 2])
    remaining = rects[:, 0].argsort()[::-1]
    selected = []
    while remaining.size:
        leader = remaining[0]
        best = rects[leader]
        if best[0] < threshold:
            break
        current = rects[remaining]
        intersection = np.maximum(
            np.minimum(current[:, 3:], best[3:])
            - np.maximum(current[:, 1:3], best[1:3]),
            0,
        ).prod(1)
        same = intersection >= 0.36 * (areas[leader] + areas[remaining] - intersection)
        cluster = remaining[same]
        remaining = remaining[~same]
        other = cluster[flipped[cluster] != flipped[leader]]
        second = rects[other[0], 0] if other.size else 0.0
        score = 0.875 * best[0] + 0.125 * second
        if score >= threshold:
            mean = np.average(
                rects[cluster, 1:], axis=0, weights=rects[cluster, 0] ** 4
            )
            selected.append((float(score), tuple(map(float, mean.clip(0, 1)))))
    return selected


def infer(image: Image.Image):
    rgb = resize(image, 288)
    primary = proposals(rgb)
    mirror_side = 320
    strong = primary[primary[:, 0] >= 0.45]
    if len(strong) >= 6:
        areas = (strong[:, 3] - strong[:, 1]) * (strong[:, 4] - strong[:, 2])
        if np.median(areas) < 0.03:
            # Smaller objects need more grid cells. Re-detect instead of
            # combining incompatible close-up and distant predictions.
            primary = proposals(resize(image, 448))
            mirror_side = 576
    selected = merge(primary, proposals(resize(image, mirror_side), flip=True))
    if not selected or (len(selected) == 1 and selected[0][0] < 0.75):
        # Edge extension gives a close-up a larger effective field of view.
        padded = resize(image, 320, padding=80)
        wide = merge(
            proposals(padded, padding=80), proposals(padded, flip=True, padding=80)
        )
        if wide and (not selected or wide[0][0] > selected[0][0]):
            return wide
    return selected


def detect(image: Image.Image):
    start = perf_counter()
    selected = infer(image)
    boxes = []
    while selected:
        top = min(b[1] for _, b in selected)
        row = [(s, b) for s, b in selected if b[1] - top < (b[3] - b[1]) * 0.45]
        for score, (x, y, right, bottom) in sorted(row, key=lambda item: item[1][0]):
            boxes.append(
                {
                    "x": x,
                    "y": y,
                    "w": right - x,
                    "h": bottom - y,
                    "confidence": round(score, 3),
                }
            )
        selected = [item for item in selected if item not in row]
    return boxes, round((perf_counter() - start) * 1000, 1)
