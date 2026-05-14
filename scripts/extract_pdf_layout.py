from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

import fitz

from scripts.render_pdf import parse_pages


CAPTION_RE = re.compile(r"^Figure\s+\d+(?:\.\d+)*:", re.IGNORECASE)
VISUAL_CAPTION_RE = re.compile(r"^Figure\s+\d+(?:\.\d+)*:", re.IGNORECASE)
CALLOUT_RE = re.compile(
    r"^(ASIDE:|TIP:|THE CRUX OF THE PROBLEM:)",
    re.IGNORECASE,
)


def clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def normalize_bbox(rect: fitz.Rect, page_rect: fitz.Rect) -> list[int]:
    x0 = max(0, min(1000, round(rect.x0 / page_rect.width * 1000)))
    y0 = max(0, min(1000, round(rect.y0 / page_rect.height * 1000)))
    x1 = max(0, min(1000, round(rect.x1 / page_rect.width * 1000)))
    y1 = max(0, min(1000, round(rect.y1 / page_rect.height * 1000)))
    if x1 <= x0:
        x1 = min(1000, x0 + 1)
    if y1 <= y0:
        y1 = min(1000, y0 + 1)
    return [x0, y0, x1, y1]


def union_rect(rects: list[fitz.Rect]) -> fitz.Rect:
    merged = fitz.Rect(rects[0])
    for rect in rects[1:]:
        merged |= fitz.Rect(rect)
    return merged


def expand_rect(rect: fitz.Rect, dx: float, dy: float, page_rect: fitz.Rect) -> fitz.Rect:
    expanded = fitz.Rect(rect.x0 - dx, rect.y0 - dy, rect.x1 + dx, rect.y1 + dy)
    expanded &= page_rect
    return expanded


def intersects_or_close(left: fitz.Rect, right: fitz.Rect, gap: float) -> bool:
    expanded = fitz.Rect(left.x0 - gap, left.y0 - gap, left.x1 + gap, left.y1 + gap)
    return expanded.intersects(right)


def cluster_rects(rects: list[fitz.Rect], *, gap: float) -> list[list[fitz.Rect]]:
    clusters: list[list[fitz.Rect]] = []
    for rect in rects:
        for cluster in clusters:
            if any(intersects_or_close(rect, existing, gap) for existing in cluster):
                cluster.append(rect)
                break
        else:
            clusters.append([rect])

    changed = True
    while changed:
        changed = False
        merged: list[list[fitz.Rect]] = []
        while clusters:
            cluster = clusters.pop(0)
            index = 0
            while index < len(clusters):
                should_merge = any(
                    intersects_or_close(left, right, gap)
                    for left in cluster
                    for right in clusters[index]
                )
                if should_merge:
                    cluster.extend(clusters.pop(index))
                    changed = True
                else:
                    index += 1
            merged.append(cluster)
        clusters = merged
    return clusters


def block_text(block: dict[str, Any]) -> tuple[str, float]:
    lines: list[str] = []
    max_size = 0.0
    for line in block.get("lines", []):
        spans = line.get("spans", [])
        line_text = "".join(span.get("text", "") for span in spans)
        if clean_text(line_text):
            lines.append(line_text)
        for span in spans:
            max_size = max(max_size, float(span.get("size", 0) or 0))
    return clean_text("\n".join(lines)), max_size


def nearby_caption(caption_blocks: list[dict[str, Any]], rect: fitz.Rect) -> dict[str, Any] | None:
    center = (rect.x0 + rect.x1) / 2
    below = [
        block
        for block in caption_blocks
        if block["rect"].y0 >= rect.y1 - 8
        and abs(((block["rect"].x0 + block["rect"].x1) / 2) - center) < 190
    ]
    if not below:
        return None
    return sorted(below, key=lambda block: block["rect"].y0)[0]


def callout_kind(text: str) -> str:
    upper_text = text.upper()
    if upper_text.startswith("TIP:"):
        return "tip"
    if upper_text.startswith("THE CRUX"):
        return "crux"
    return "aside"


def extract_page(page: fitz.Page, *, document_id: str, page_number: int) -> dict[str, Any]:
    page_rect = page.rect
    raw = page.get_text("dict")
    text_blocks: list[dict[str, Any]] = []
    block_infos: list[dict[str, Any]] = []
    reading_order: list[str] = []

    sorted_text_blocks = sorted(
        [block for block in raw.get("blocks", []) if block.get("type") == 0],
        key=lambda block: (block["bbox"][1], block["bbox"][0]),
    )
    for block in sorted_text_blocks:
        rect = fitz.Rect(block["bbox"])
        text, max_size = block_text(block)
        if not text:
            continue

        local_id = f"t{len(text_blocks) + 1:04d}"
        kind = "caption" if CAPTION_RE.match(text) else "text"
        if kind == "text" and max_size >= 20 and len(text) < 140:
            kind = "heading"

        text_blocks.append(
            {
                "local_id": local_id,
                "kind": kind,
                "text": text,
                "bbox": normalize_bbox(rect, page_rect),
                "confidence": 0.9,
            }
        )
        block_infos.append(
            {
                "local_id": local_id,
                "kind": kind,
                "text": text,
                "rect": rect,
            }
        )
        reading_order.append(local_id)

    captions = [block for block in block_infos if block["kind"] == "caption"]
    visuals: list[dict[str, Any]] = []

    add_vector_diagrams(page, page_rect, block_infos, captions, visuals, reading_order)
    add_captioned_layout_regions(page_rect, block_infos, captions, visuals, reading_order)
    add_callout_regions(page_rect, block_infos, visuals, reading_order)

    return {
        "document_id": document_id,
        "page": page_number,
        "reading_order": reading_order,
        "text_blocks": text_blocks,
        "visuals": visuals,
        "warnings": [],
    }


def add_vector_diagrams(
    page: fitz.Page,
    page_rect: fitz.Rect,
    block_infos: list[dict[str, Any]],
    captions: list[dict[str, Any]],
    visuals: list[dict[str, Any]],
    reading_order: list[str],
) -> None:
    drawing_rects: list[fitz.Rect] = []
    for drawing in page.get_drawings():
        rect = drawing.get("rect")
        if not rect or rect.is_empty:
            continue
        if rect.width * rect.height < 20 or rect.width < 4 or rect.height < 4:
            continue
        drawing_rects.append(fitz.Rect(rect))

    for cluster in cluster_rects(drawing_rects, gap=48):
        rect = union_rect(cluster)
        if rect.width * rect.height < 500:
            continue
        label_probe = expand_rect(rect, 36, 18, page_rect)
        overlaps_callout = any(
            CALLOUT_RE.match(block["text"])
            for block in block_infos
            if label_probe.intersects(block["rect"])
        )
        if overlaps_callout:
            continue
        label_rects = [
            block["rect"]
            for block in block_infos
            if block["kind"] != "caption" and label_probe.intersects(block["rect"])
        ]
        visual_rect = union_rect([rect, *label_rects]) if label_rects else rect
        caption = nearby_caption(captions, visual_rect)
        add_visual(
            visuals,
            reading_order,
            kind="diagram",
            rect=expand_rect(visual_rect, 4, 4, page_rect),
            page_rect=page_rect,
            caption=caption,
            description="Vector diagram region extracted from PDF drawing geometry.",
            confidence=0.82,
        )


def add_captioned_layout_regions(
    page_rect: fitz.Rect,
    block_infos: list[dict[str, Any]],
    captions: list[dict[str, Any]],
    visuals: list[dict[str, Any]],
    reading_order: list[str],
) -> None:
    for caption in captions:
        if not VISUAL_CAPTION_RE.match(caption["text"]):
            continue
        if any(visual.get("caption_local_id") == caption["local_id"] for visual in visuals):
            continue

        window = 380 if code_listing_caption(caption["text"]) else 260
        above = [
            block
            for block in block_infos
            if block["rect"].y1 <= caption["rect"].y0 + 4
            and block["rect"].y1 > caption["rect"].y0 - window
        ]
        if not above:
            continue

        if code_listing_caption(caption["text"]):
            selected = [
                block
                for block in above
                if block["rect"].x0 < page_rect.width * 0.32 and block["rect"].y0 >= 80
            ]
            kind = "code"
        else:
            selected = [sorted(above, key=lambda block: block["rect"].y1)[-1]]
            kind = "table"
        if not selected:
            continue

        rect = union_rect([block["rect"] for block in selected])
        add_visual(
            visuals,
            reading_order,
            kind=kind,
            rect=expand_rect(rect, 6, 6, page_rect),
            page_rect=page_rect,
            caption=caption,
            description=f"{kind.capitalize()} region associated with the visible figure caption.",
            confidence=0.8,
        )


def code_listing_caption(text: str) -> bool:
    return any(term in text.lower() for term in ["structure", "code", "listing", "program"])


def add_callout_regions(
    page_rect: fitz.Rect,
    block_infos: list[dict[str, Any]],
    visuals: list[dict[str, Any]],
    reading_order: list[str],
) -> None:
    for index, block in enumerate(block_infos):
        if not CALLOUT_RE.match(block["text"]):
            continue

        selected = [block]
        for next_block in block_infos[index + 1 :]:
            if next_block["rect"].y0 - selected[-1]["rect"].y1 > 14:
                break
            if (
                abs(next_block["rect"].x0 - block["rect"].x0) <= 16
                and next_block["rect"].x1 <= block["rect"].x1 + 10
            ):
                selected.append(next_block)
            else:
                break

        kind = callout_kind(block["text"])
        rect = union_rect([selected_block["rect"] for selected_block in selected])
        add_visual(
            visuals,
            reading_order,
            kind=kind,
            rect=expand_rect(rect, 8, 8, page_rect),
            page_rect=page_rect,
            caption=None,
            description="Shaded instructional callout box extracted from page layout.",
            confidence=0.78,
        )


def add_visual(
    visuals: list[dict[str, Any]],
    reading_order: list[str],
    *,
    kind: str,
    rect: fitz.Rect,
    page_rect: fitz.Rect,
    caption: dict[str, Any] | None,
    description: str,
    confidence: float,
) -> None:
    local_id = f"v{len(visuals) + 1:04d}"
    visuals.append(
        {
            "local_id": local_id,
            "kind": kind,
            "bbox": normalize_bbox(rect, page_rect),
            "caption": caption["text"] if caption else None,
            "caption_local_id": caption["local_id"] if caption else None,
            "description": description,
            "confidence": confidence,
        }
    )
    reading_order.append(local_id)


def extract_pdf_layout(
    pdf_path: Path,
    work_dir: Path,
    *,
    document_id: str,
    pages: str | None,
) -> None:
    extraction_dir = work_dir / "extraction"
    extraction_dir.mkdir(parents=True, exist_ok=True)

    with fitz.open(pdf_path) as document:
        for page_number in parse_pages(pages, document.page_count):
            page = document.load_page(page_number - 1)
            extraction = extract_page(page, document_id=document_id, page_number=page_number)
            output_path = extraction_dir / f"page-{page_number:04d}.attempt-1.json"
            output_path.write_text(json.dumps(extraction, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Create first-pass page extraction JSON from PDF text and layout geometry."
    )
    parser.add_argument("pdf", type=Path)
    parser.add_argument("work_dir", type=Path)
    parser.add_argument("--document-id", required=True)
    parser.add_argument("--pages")
    args = parser.parse_args()

    extract_pdf_layout(
        args.pdf,
        args.work_dir,
        document_id=args.document_id,
        pages=args.pages,
    )


if __name__ == "__main__":
    main()
