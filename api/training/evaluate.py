"""Run offline photo evaluation against the same code path as the API (no events)."""

import argparse
import io
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean, median

from PIL import Image, ImageOps

from api import detector
from api.training.photos import records


def compare(predictions, truth):
    available = set(range(len(truth)))
    matches = []
    for p in sorted(predictions, key=lambda p: p["confidence"], reverse=True):
        box = (p["x"], p["y"], p["x"] + p["w"], p["y"] + p["h"])
        best = max(
            ((detector.overlap(box, truth[i]), i) for i in available), default=(0, None)
        )
        if best[0] >= 0.50:
            available.remove(best[1])
            matches.append(best[1])
    return matches


def summary(rows):
    tp = sum(len(r["matches"]) for r in rows)
    expected = sum(len(r["truth"]) for r in rows)
    predicted = sum(len(r["predictions"]) for r in rows)
    errors = [len(r["predictions"]) - len(r["truth"]) for r in rows]
    return {
        "images": len(rows),
        "expected": expected,
        "detected": predicted,
        "correct_boxes": tp,
        "exact": errors.count(0),
        "exact_with_matches": sum(
            len(r["matches"]) == len(r["predictions"]) == len(r["truth"]) for r in rows
        ),
        "mae": round(mean(map(abs, errors)), 3),
        "bias": round(mean(errors), 3),
        "precision": round(tp / max(1, predicted), 4),
        "recall": round(tp / max(1, expected), 4),
        "f1": round(2 * tp / max(1, expected + predicted), 4),
        "median_ms": round(median(r["ms"] for r in rows), 1),
    }


def report(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row["group"]].append(row)
    return {key: summary(values) for key, values in groups.items()} | {
        "overall": summary(rows)
    }


def evaluate(root, split, output, detect=detector.detect):
    rows = []
    for _, group, path, data, truth in records(root, {split}):
        with Image.open(io.BytesIO(data)) as source:
            image = ImageOps.exif_transpose(source).convert("RGB")
        boxes, ms = detect(image)
        truth = truth.tolist()
        rows.append(
            {
                "group": group,
                "path": path,
                "width": image.width,
                "height": image.height,
                "truth": truth,
                "predictions": boxes,
                "matches": compare(boxes, truth),
                "ms": ms,
            }
        )
    result = report(rows)
    output.write_text(
        json.dumps({"summary": result, "records": rows}, ensure_ascii=False)
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--split", choices=("valid", "test"), default="valid")
    parser.add_argument("--output", type=Path, required=True)
    evaluate(**vars(parser.parse_args()))
