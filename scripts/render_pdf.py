from __future__ import annotations

import argparse
import json
from pathlib import Path

import fitz
from PIL import Image


def parse_pages(selection: str | None, page_count: int) -> list[int]:
    if not selection:
        return list(range(1, page_count + 1))
    pages: set[int] = set()
    for part in selection.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            start, end = (int(piece.strip()) for piece in part.split("-", 1))
            if start < 1 or end < start or end > page_count:
                raise ValueError(f"invalid page range: {part}")
            pages.update(range(start, end + 1))
        else:
            page = int(part)
            if page < 1 or page > page_count:
                raise ValueError(f"invalid page: {page}")
            pages.add(page)
    return sorted(pages)


def render_pdf(
    pdf_path: Path,
    work_dir: Path,
    *,
    document_id: str,
    pages: str | None,
    dpi: int,
    model_input_long_edge: int,
    jpeg_quality: int,
) -> None:
    pages_dir = work_dir / "pages"
    input_dir = work_dir / "llm_input"
    preprocess_dir = work_dir / "preprocess"
    extraction_dir = work_dir / "extraction"
    validation_dir = work_dir / "validation"
    for directory in [pages_dir, input_dir, preprocess_dir, extraction_dir, validation_dir]:
        directory.mkdir(parents=True, exist_ok=True)

    manifest: dict = {
        "document_id": document_id,
        "source_pdf": str(pdf_path),
        "pages": [],
        "dpi": dpi,
        "model_input_long_edge": model_input_long_edge,
        "jpeg_quality": jpeg_quality,
    }

    with fitz.open(pdf_path) as document:
        for page_number in parse_pages(pages, document.page_count):
            page = document.load_page(page_number - 1)
            pixmap = page.get_pixmap(dpi=dpi, alpha=False)
            page_id = f"page-{page_number:04d}"
            page_image_path = pages_dir / f"{page_id}.png"
            llm_input_path = input_dir / f"{page_id}.jpg"
            pixmap.save(page_image_path)

            with Image.open(page_image_path) as image:
                model_image = image.convert("RGB")
                model_image.thumbnail((model_input_long_edge, model_input_long_edge))
                model_image.save(llm_input_path, "JPEG", quality=jpeg_quality, optimize=True)

            preprocess = {
                "document_id": document_id,
                "page_number": page_number,
                "page_image_path": page_image_path.relative_to(work_dir).as_posix(),
                "llm_input_path": llm_input_path.relative_to(work_dir).as_posix(),
                "pdf_width": float(page.rect.width),
                "pdf_height": float(page.rect.height),
                "image_width": pixmap.width,
                "image_height": pixmap.height,
            }
            (preprocess_dir / f"{page_id}.json").write_text(json.dumps(preprocess, indent=2))
            manifest["pages"].append(preprocess)

    (work_dir / "render-manifest.json").write_text(json.dumps(manifest, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description="Render PDF pages for Codex extraction.")
    parser.add_argument("pdf", type=Path)
    parser.add_argument("work_dir", type=Path)
    parser.add_argument("--document-id", required=True)
    parser.add_argument("--pages")
    parser.add_argument("--dpi", type=int, default=180)
    parser.add_argument("--model-input-long-edge", type=int, default=1800)
    parser.add_argument("--jpeg-quality", type=int, default=78)
    args = parser.parse_args()

    render_pdf(
        args.pdf,
        args.work_dir,
        document_id=args.document_id,
        pages=args.pages,
        dpi=args.dpi,
        model_input_long_edge=args.model_input_long_edge,
        jpeg_quality=args.jpeg_quality,
    )


if __name__ == "__main__":
    main()
