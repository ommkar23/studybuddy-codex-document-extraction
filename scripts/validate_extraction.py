from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

from scripts.schemas import PreprocessPage, RawBBox, RawPageExtraction

MODEL_COORD_MAX = 1000
WHITESPACE_RE = re.compile(r"\s+")
ID_KIND_RE = re.compile(r"[^a-z0-9]+")


def normalize_text(text: str) -> str:
    return WHITESPACE_RE.sub(" ", text).strip()


def normalize_kind(kind: str) -> str:
    normalized = ID_KIND_RE.sub("-", kind.lower()).strip("-")
    return normalized or "object"


def clamp_confidence(confidence: float | None) -> float:
    if confidence is None:
        return 0.0
    return min(1.0, max(0.0, float(confidence)))


def stable_page_id(document_id: str, page: int) -> str:
    return f"{document_id}-page-{page:04d}"


def stable_object_id(document_id: str, page: int, kind: str, index: int) -> str:
    return f"{document_id}-p{page:04d}-{normalize_kind(kind)}-{index:04d}"


def clamp_model_bbox(bbox: RawBBox) -> tuple[int, int, int, int]:
    x0, y0, x1, y1 = bbox
    values = [round(min(MODEL_COORD_MAX, max(0, value))) for value in [x0, y0, x1, y1]]
    left, right = sorted([values[0], values[2]])
    top, bottom = sorted([values[1], values[3]])
    if right <= left or bottom <= top:
        raise ValueError("bbox has no valid area")
    return (left, top, right, bottom)


def model_to_pixel(
    bbox: tuple[int, int, int, int], image_width: int, image_height: int
) -> tuple[int, int, int, int]:
    left, top, right, bottom = bbox
    return (
        round(left / MODEL_COORD_MAX * image_width),
        round(top / MODEL_COORD_MAX * image_height),
        round(right / MODEL_COORD_MAX * image_width),
        round(bottom / MODEL_COORD_MAX * image_height),
    )


def pixel_to_pdf(
    bbox: tuple[int, int, int, int], preprocess: PreprocessPage
) -> tuple[float, float, float, float]:
    left, top, right, bottom = bbox
    return (
        left / preprocess.image_width * preprocess.pdf_width,
        top / preprocess.image_height * preprocess.pdf_height,
        right / preprocess.image_width * preprocess.pdf_width,
        bottom / preprocess.image_height * preprocess.pdf_height,
    )


def validate_page(raw_path: Path, preprocess_path: Path) -> dict[str, Any]:
    raw = RawPageExtraction.model_validate_json(raw_path.read_text())
    preprocess = PreprocessPage.model_validate_json(preprocess_path.read_text())
    if raw.document_id != preprocess.document_id:
        raise ValueError(
            f"document_id mismatch: extraction={raw.document_id}, preprocess={preprocess.document_id}"
        )
    if raw.page != preprocess.page_number:
        raise ValueError(f"page mismatch: extraction={raw.page}, preprocess={preprocess.page_number}")

    warnings = list(raw.warnings)
    page_id = stable_page_id(raw.document_id, raw.page)
    objects: list[dict[str, Any]] = [
        {
            "id": page_id,
            "type": "page",
            "document_id": raw.document_id,
            "page": raw.page,
            "verification": {
                "schema": "passed",
                "geometry": "pending",
                "llm_judge": "pending",
                "needs_human_review": False,
                "warnings": [],
            },
        }
    ]
    relations: list[dict[str, str]] = []
    local_to_object_id: dict[str, str] = {}
    kind_counts: defaultdict[str, int] = defaultdict(int)

    for block in raw.text_blocks:
        text = normalize_text(block.text)
        if not text:
            warnings.append("skipped empty text block")
            continue
        kind = "caption" if block.kind == "caption" else "text"
        kind_counts[kind] += 1
        object_id = stable_object_id(raw.document_id, raw.page, kind, kind_counts[kind])
        model_bbox = clamp_model_bbox(block.bbox)
        pixel_bbox = model_to_pixel(model_bbox, preprocess.image_width, preprocess.image_height)
        pdf_bbox = pixel_to_pdf(pixel_bbox, preprocess)
        if block.local_id:
            local_to_object_id[block.local_id] = object_id
        objects.append(
            {
                "id": object_id,
                "type": kind,
                "document_id": raw.document_id,
                "page": raw.page,
                "text": text,
                "bbox": {"model": model_bbox, "pixel": pixel_bbox, "pdf": pdf_bbox},
                "ocr": {"provider": "codex", "model": "codex-session", "confidence": clamp_confidence(block.confidence)},
                "verification": {
                    "schema": "passed",
                    "geometry": "pending",
                    "llm_judge": "pending",
                    "needs_human_review": False,
                    "warnings": [],
                },
            }
        )
        relations.append({"subject": page_id, "predicate": f"contains_{kind}", "object": object_id})

    visual_counts: defaultdict[str, int] = defaultdict(int)
    for visual in raw.visuals:
        id_kind = normalize_kind(visual.kind)
        object_kind = id_kind if id_kind in {"table", "diagram", "radiograph"} else "figure"
        visual_counts[id_kind] += 1
        object_id = stable_object_id(raw.document_id, raw.page, id_kind, visual_counts[id_kind])
        model_bbox = clamp_model_bbox(visual.bbox)
        pixel_bbox = model_to_pixel(model_bbox, preprocess.image_width, preprocess.image_height)
        pdf_bbox = pixel_to_pdf(pixel_bbox, preprocess)
        if visual.local_id:
            local_to_object_id[visual.local_id] = object_id
        caption_id = (
            local_to_object_id.get(visual.caption_local_id) if visual.caption_local_id else None
        )
        objects.append(
            {
                "id": object_id,
                "type": object_kind,
                "subkind": None if object_kind == id_kind else id_kind,
                "document_id": raw.document_id,
                "page": raw.page,
                "caption": normalize_text(visual.caption) if visual.caption else None,
                "description": normalize_text(visual.description) if visual.description else None,
                "caption_id": caption_id,
                "crop_path": None,
                "bbox": {"model": model_bbox, "pixel": pixel_bbox, "pdf": pdf_bbox},
                "ocr": {"provider": "codex", "model": "codex-session", "confidence": clamp_confidence(visual.confidence)},
                "verification": {
                    "schema": "passed",
                    "geometry": "pending",
                    "llm_judge": "pending",
                    "needs_human_review": False,
                    "warnings": [],
                },
            }
        )
        relations.append(
            {"subject": page_id, "predicate": f"contains_{object_kind}", "object": object_id}
        )
        if caption_id:
            relations.append({"subject": object_id, "predicate": "has_caption", "object": caption_id})
            relations.append(
                {"subject": caption_id, "predicate": "describes_visual", "object": object_id}
            )

    reading_order = [local_to_object_id[item] for item in raw.reading_order if item in local_to_object_id]
    for previous, current in zip(reading_order, reading_order[1:], strict=False):
        relations.append(
            {"subject": previous, "predicate": "next_in_reading_order", "object": current}
        )

    return {
        "document_id": raw.document_id,
        "page": raw.page,
        "page_id": page_id,
        "objects": objects,
        "relations": relations,
        "warnings": warnings,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate and normalize page extraction JSON.")
    parser.add_argument("raw_json", type=Path)
    parser.add_argument("preprocess_json", type=Path)
    parser.add_argument("output_json", type=Path)
    args = parser.parse_args()

    output = validate_page(args.raw_json, args.preprocess_json)
    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
