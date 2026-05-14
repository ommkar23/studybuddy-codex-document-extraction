from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw

from scripts.crop_visuals import crop_visuals
from scripts.verify_geometry import verify_geometry


def test_crop_and_geometry_pass_for_nonblank_visual(tmp_path: Path) -> None:
    page_image = tmp_path / "page.png"
    image = Image.new("RGB", (100, 100), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle((30, 30, 60, 60), fill="black")
    image.save(page_image)

    page_json = tmp_path / "page.json"
    page_json.write_text(
        json.dumps(
            {
                "document_id": "demo",
                "page": 1,
                "page_id": "demo-page-0001",
                "objects": [
                    {
                        "id": "demo-p0001-figure-0001",
                        "type": "figure",
                        "bbox": {"pixel": [20, 20, 70, 70]},
                        "verification": {"warnings": []},
                    }
                ],
                "relations": [],
                "warnings": [],
            }
        )
    )

    updated = crop_visuals(
        page_json,
        page_image,
        tmp_path / "crops",
        padding=0,
        min_side=10,
        min_variance=0.1,
    )
    page_json.write_text(json.dumps(updated))
    report = verify_geometry(
        page_json,
        page_image,
        max_page_area_ratio=0.92,
        duplicate_iou=0.95,
    )

    assert updated["objects"][0]["crop_path"] == "crops/page-0001-figure-0001.png"
    assert report["passed"] is True
