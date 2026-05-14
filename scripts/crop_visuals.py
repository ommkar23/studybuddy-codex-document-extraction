from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

from PIL import Image, ImageStat


VISUAL_TYPES = {"figure", "table", "diagram", "radiograph"}


def clamp_bbox(
    bbox: tuple[int, int, int, int], width: int, height: int, padding: int
) -> tuple[int, int, int, int]:
    left, top, right, bottom = bbox
    return (
        max(0, left - padding),
        max(0, top - padding),
        min(width, right + padding),
        min(height, bottom + padding),
    )


def is_blank(image: Image.Image, min_variance: float) -> bool:
    gray = image.convert("L")
    if gray.getextrema()[0] == gray.getextrema()[1]:
        return True
    return ImageStat.Stat(gray).var[0] < min_variance


def crop_visuals(
    page_json_path: Path,
    page_image_path: Path,
    crops_dir: Path,
    *,
    padding: int,
    min_side: int,
    min_variance: float,
) -> dict[str, Any]:
    page = json.loads(page_json_path.read_text())
    crops_dir.mkdir(parents=True, exist_ok=True)

    with Image.open(page_image_path) as image:
        rgb = image.convert("RGB")
        for obj in page["objects"]:
            if obj.get("type") not in VISUAL_TYPES:
                continue
            warnings = obj.setdefault("verification", {}).setdefault("warnings", [])
            left, top, right, bottom = clamp_bbox(
                tuple(obj["bbox"]["pixel"]), rgb.width, rgb.height, padding
            )
            if right - left < min_side or bottom - top < min_side:
                warnings.append("crop_too_small")
                obj["verification"]["geometry"] = "failed"
                obj["verification"]["needs_human_review"] = True
                continue

            crop = rgb.crop((left, top, right, bottom))
            if is_blank(crop, min_variance):
                warnings.append("crop_blank")
                obj["verification"]["geometry"] = "failed"
                obj["verification"]["needs_human_review"] = True
                continue

            crop_name = f"page-{page['page']:04d}-{crop_suffix(obj['id'])}.png"
            crop_path = crops_dir / crop_name
            crop.save(crop_path)
            obj["crop_path"] = f"crops/{crop_name}"

    return page


def crop_suffix(object_id: str) -> str:
    match = re.search(r"-p\d{4}-(.+)$", object_id)
    return match.group(1) if match else object_id


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate visual crops from validated page JSON.")
    parser.add_argument("page_json", type=Path)
    parser.add_argument("page_image", type=Path)
    parser.add_argument("crops_dir", type=Path)
    parser.add_argument("--output-json", type=Path)
    parser.add_argument("--padding", type=int, default=6)
    parser.add_argument("--min-side", type=int, default=16)
    parser.add_argument("--min-variance", type=float, default=1.0)
    args = parser.parse_args()

    page = crop_visuals(
        args.page_json,
        args.page_image,
        args.crops_dir,
        padding=args.padding,
        min_side=args.min_side,
        min_variance=args.min_variance,
    )
    output_path = args.output_json or args.page_json
    output_path.write_text(json.dumps(page, indent=2))


if __name__ == "__main__":
    main()
