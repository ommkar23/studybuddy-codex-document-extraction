from __future__ import annotations

import fitz

from scripts.extract_pdf_layout import extract_page


def test_extract_page_promotes_vector_diagram_and_callout() -> None:
    document = fitz.open()
    page = document.new_page(width=400, height=600)
    page.insert_textbox(
        fitz.Rect(60, 48, 340, 75),
        "Demo Page",
        fontsize=12,
    )
    page.draw_rect(fitz.Rect(120, 110, 190, 180), color=(0, 0, 0), width=1)
    page.draw_rect(fitz.Rect(230, 110, 300, 180), color=(0, 0, 0), width=1)
    page.draw_line(fitz.Point(190, 145), fitz.Point(230, 145), color=(0, 0, 0), width=1)
    page.insert_textbox(fitz.Rect(132, 130, 180, 150), "CPU", fontsize=10)
    page.insert_textbox(fitz.Rect(238, 130, 292, 150), "Memory", fontsize=10)
    page.insert_textbox(
        fitz.Rect(100, 190, 320, 210),
        "Figure 1.1: CPU and Memory",
        fontsize=10,
    )
    page.draw_rect(fitz.Rect(58, 250, 342, 330), color=None, fill=(0.9, 0.9, 0.9))
    page.insert_textbox(
        fitz.Rect(70, 260, 330, 318),
        "TIP: Keep diagrams separate from body text so agents can inspect crops directly.",
        fontsize=10,
    )

    extraction = extract_page(page, document_id="demo", page_number=1)

    visuals = extraction["visuals"]
    assert [visual["kind"] for visual in visuals] == ["diagram", "tip"]
    assert visuals[0]["caption"] == "Figure 1.1: CPU and Memory"
    assert visuals[0]["caption_local_id"] is not None
    assert visuals[0]["bbox"][0] < visuals[0]["bbox"][2]
    assert visuals[1]["caption"] is None
    assert "v0001" in extraction["reading_order"]
    assert "v0002" in extraction["reading_order"]


def test_extract_page_promotes_captioned_table_region_without_vector_drawing() -> None:
    document = fitz.open()
    page = document.new_page(width=400, height=600)
    page.insert_textbox(
        fitz.Rect(90, 100, 320, 180),
        "Time   Process0   Process1   Notes\n1      Running    Ready\n2      Running    Done",
        fontsize=10,
    )
    page.insert_textbox(
        fitz.Rect(100, 190, 320, 210),
        "Figure 2.3: Tracing Process State",
        fontsize=10,
    )

    extraction = extract_page(page, document_id="demo", page_number=1)

    assert len(extraction["visuals"]) == 1
    visual = extraction["visuals"][0]
    assert visual["kind"] == "table"
    assert visual["caption"] == "Figure 2.3: Tracing Process State"
    assert visual["caption_local_id"] is not None
