"""Read the three unmodified Kaggle archives. No network or third-party code execution."""

import argparse
import io
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from PIL import Image

ARCHIVES = ("sampreetvaidya", "zoya77", "dataclusterlabs")


def annotations(lines):
    result = []
    for line in lines.splitlines():
        _, *coords = map(float, line.split())
        if len(coords) == 4:
            x, y, w, h = coords
            result.append([x - w / 2, y - h / 2, x + w / 2, y + h / 2])
        else:
            polygon = np.reshape(coords, (-1, 2))
            result.append([*polygon.min(axis=0), *polygon.max(axis=0)])
    return np.clip(np.array(result, dtype=np.float32).reshape(-1, 4), 0, 1)


def warehouse_split(name):
    # Reserve entire flights and contiguous sections rather than randomly
    # assigning adjacent views of the same racks to both train and test.
    if name.startswith("r-"):
        number = int(name.split("-")[1])
        if 125 <= number < 150:
            return "test"
        if 200 <= number < 225:
            return "valid"
        return "train"
    flight = int(name.split("_")[2])
    if name.startswith("180_"):  # that series also marks drums as packages
        return None
    if flight in (1667, 1791, 1772):
        return "test"
    return "valid" if flight == 1655 else "train"


def records(root, splits):
    for archive in ARCHIVES:
        if archive == "dataclusterlabs" and "test" not in splits:
            continue
        with ZipFile(root / (archive + ".zip")) as f:
            for path in sorted(f.namelist()):
                if not path.endswith(".jpg"):
                    continue
                name = Path(path).stem.split(".rf.")[0]
                if archive == "dataclusterlabs":
                    split, group = "test", "external"
                    label = (
                        path.replace("cardboard_images", "cardboard_annotation")[:-3]
                        + "xml"
                    )
                    xml = ET.fromstring(f.read(label))
                    w, h = (int(xml.findtext("size/" + d)) for d in ("width", "height"))
                    rects = [
                        [int(b.findtext(k)) for k in ("xmin", "ymin", "xmax", "ymax")]
                        for b in xml.findall("object/bndbox")
                    ]
                    boxes = np.array(rects, dtype=np.float32) / np.array(
                        [w, h, w, h], np.float32
                    )
                else:
                    if archive == "sampreetvaidya":
                        group = "freezer"
                        split = path.split("/")[1]
                    else:
                        split = warehouse_split(name)
                        group = "rack" if name.startswith("r-") else "pallet"
                    if split not in splits:
                        continue
                    boxes = annotations(
                        f.read(path.replace("/images/", "/labels/")[:-3] + "txt")
                    )
                yield split, group, path, f.read(path), boxes


def prepare(root):
    counts = Counter()
    for split, group, path, data, boxes in records(root, {"train"}):
        folder = root / "cache" / split / group
        folder.mkdir(parents=True, exist_ok=True)
        with Image.open(io.BytesIO(data)) as image:
            image.draft("RGB", (640, 640))
            rgb = image.convert("RGB").resize((512, 512), Image.Resampling.BILINEAR)
        np.savez(
            folder / (Path(path).stem + ".npz"), image=np.asarray(rgb), boxes=boxes
        )
        counts[(split, group)] += 1
    print(counts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    prepare(parser.parse_args().root)
