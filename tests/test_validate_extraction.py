from __future__ import annotations

import json
from pathlib import Path

from scripts.validate_extraction import validate_page


def test_validate_page_generates_document_scoped_ids(tmp_path: Path) -> None:
    raw_path = tmp_path / "raw.json"
    preprocess_path = tmp_path / "preprocess.json"
    raw_path.write_text(
        json.dumps(
            {
                "document_id": "demo",
                "page": 1,
                "reading_order": ["t1", "v1"],
                "text_blocks": [
                    {
                        "local_id": "t1",
                        "kind": "text",
                        "text": "  Hello   page  ",
                        "bbox": [100, 100, 400, 200],
                        "confidence": 1.2,
                    }
                ],
                "visuals": [
                    {
                        "local_id": "v1",
                        "kind": "photo",
                        "bbox": [100, 250, 500, 700],
                        "confidence": 0.8,
                    }
                ],
            }
        )
    )
    preprocess_path.write_text(
        json.dumps(
            {
                "document_id": "demo",
                "page_number": 1,
                "page_image_path": "pages/page-0001.png",
                "llm_input_path": "llm_input/page-0001.jpg",
                "pdf_width": 400,
                "pdf_height": 600,
                "image_width": 1000,
                "image_height": 1500,
            }
        )
    )

    page = validate_page(raw_path, preprocess_path)

    assert page["page_id"] == "demo-page-0001"
    assert page["objects"][1]["id"] == "demo-p0001-text-0001"
    assert page["objects"][1]["text"] == "Hello page"
    assert page["objects"][1]["ocr"]["confidence"] == 1.0
    assert page["objects"][2]["id"] == "demo-p0001-photo-0001"
    assert page["objects"][2]["type"] == "figure"
    assert page["relations"][-1]["predicate"] == "next_in_reading_order"
