"""Check a local station against manual counts without writing events or contacting an API."""

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean

from PIL import Image, ImageOps

from api.detector import detect, threshold


def audit(manifest):
    root = manifest.resolve().parent
    groups = defaultdict(list)
    results = []
    seen = set()
    with manifest.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        if not {"arquivo", "caixas", "condicao"}.issubset(reader.fieldnames or []):
            raise ValueError("Cabeçalho esperado: arquivo,caixas,condicao")
        for row in reader:
            try:
                path = (root / row["arquivo"]).resolve()
                condition = row["condicao"].strip()
                count = int(row["caixas"])
                if (
                    not path.is_relative_to(root)
                    or path in seen
                    or count < 0
                    or not condition
                    or not path.is_file()
                    or path.stat().st_size > 8 * 1024 * 1024
                ):
                    raise ValueError
                seen.add(path)
                with Image.open(path, formats=["JPEG", "PNG", "WEBP"]) as im:
                    if im.width * im.height > 20_000_000 or getattr(
                        im, "is_animated", False
                    ):
                        raise ValueError
                    image = ImageOps.exif_transpose(im).convert("RGB")
            except (
                OSError,
                TypeError,
                AttributeError,
                ValueError,
                Image.DecompressionBombError,
            ) as exc:
                raise ValueError(
                    f"Linha {reader.line_num} inválida. Confira a foto, a condição e a contagem."
                ) from exc
            boxes, ms = detect(image)
            error = len(boxes) - count
            groups[condition].append(error)
            results.append(
                {
                    "arquivo": row["arquivo"],
                    "condicao": condition,
                    "manual": count,
                    "detectadas": len(boxes),
                    "erro": error,
                    "ms": ms,
                    "boxes": boxes,
                }
            )
    if not results:
        raise ValueError("Informe pelo menos uma foto.")
    return {
        "confidence": threshold,
        "resumo": {
            key: {
                "fotos": len(errors),
                "exatas": errors.count(0),
                "erro_absoluto_medio": round(mean(map(abs, errors)), 3),
                "vies": round(mean(errors), 3),
            }
            for key, errors in groups.items()
        },
        "leituras": results,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(audit(args.manifest), ensure_ascii=False, indent=2))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
