from __future__ import annotations

import argparse
import json
from itertools import combinations
from pathlib import Path
from typing import Any

from PIL import Image


VISUAL_TYPES = {"figure", "table", "diagram", "radiograph"}


def area(bbox: tuple[int, int, int, int]) -> int:
    left, top, right, bottom = bbox
    return max(0, right - left) * max(0, bottom - top)


def iou(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> float:
    left = max(a[0], b[0])
    top = max(a[1], b[1])
    right = min(a[2], b[2])
    bottom = min(a[3], b[3])
    intersection = area((left, top, right, bottom))
    union = area(a) + area(b) - intersection
    return intersection / union if union else 0.0


def verify_geometry(
    page_json_path: Path,
    page_image_path: Path,
    *,
    max_page_area_ratio: float,
    duplicate_iou: float,
) -> dict[str, Any]:
    page = json.loads(page_json_path.read_text())
    report: dict[str, Any] = {"page": page["page"], "passed": True, "objects": []}

    with Image.open(page_image_path) as image:
        page_area = image.width * image.height
        visual_objects = [obj for obj in page["objects"] if obj.get("type") in VISUAL_TYPES]

        for obj in visual_objects:
            object_report = {"id": obj["id"], "passed": True, "warnings": []}
            bbox = tuple(obj["bbox"]["pixel"])
            bbox_area = area(bbox)
            if bbox_area <= 0:
                object_report["warnings"].append("invalid_bbox_area")
            if bbox_area / page_area > max_page_area_ratio:
                object_report["warnings"].append("bbox_covers_too_much_page")
            if not obj.get("crop_path"):
                object_report["warnings"].append("missing_crop_path")
            if object_report["warnings"]:
                object_report["passed"] = False
                report["passed"] = False
            report["objects"].append(object_report)

        for left_obj, right_obj in combinations(visual_objects, 2):
            overlap = iou(tuple(left_obj["bbox"]["pixel"]), tuple(right_obj["bbox"]["pixel"]))
            if overlap >= duplicate_iou:
                report["passed"] = False
                report.setdefault("duplicate_warnings", []).append(
                    {
                        "left": left_obj["id"],
                        "right": right_obj["id"],
                        "iou": overlap,
                    }
                )

    return report


def apply_report(page_json_path: Path, report: dict[str, Any]) -> None:
    page = json.loads(page_json_path.read_text())
    object_reports = {obj["id"]: obj for obj in report.get("objects", [])}
    for obj in page["objects"]:
        if obj["id"] not in object_reports:
            continue
        verification = obj.setdefault("verification", {})
        object_report = object_reports[obj["id"]]
        verification["geometry"] = "passed" if object_report["passed"] else "failed"
        verification.setdefault("warnings", []).extend(object_report["warnings"])
        if not object_report["passed"]:
            verification["needs_human_review"] = True
    page_json_path.write_text(json.dumps(page, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description="Run deterministic geometry checks.")
    parser.add_argument("page_json", type=Path)
    parser.add_argument("page_image", type=Path)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--max-page-area-ratio", type=float, default=0.92)
    parser.add_argument("--duplicate-iou", type=float, default=0.95)
    args = parser.parse_args()

    report = verify_geometry(
        args.page_json,
        args.page_image,
        max_page_area_ratio=args.max_page_area_ratio,
        duplicate_iou=args.duplicate_iou,
    )
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2))
    else:
        print(json.dumps(report, indent=2))
    if args.apply:
        apply_report(args.page_json, report)


if __name__ == "__main__":
    main()
