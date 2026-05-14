from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


RawBBox = tuple[float, float, float, float]


class RawTextBlock(BaseModel):
    model_config = ConfigDict(extra="allow")

    local_id: str | None = None
    kind: Literal["text", "caption", "heading", "label", "footer", "header"] = "text"
    text: str
    bbox: RawBBox
    confidence: float | None = None

    @field_validator("bbox", mode="before")
    @classmethod
    def coerce_bbox(cls, value: Any) -> RawBBox:
        return coerce_bbox(value)


class RawVisual(BaseModel):
    model_config = ConfigDict(extra="allow")

    local_id: str | None = None
    kind: str = "figure"
    bbox: RawBBox
    caption: str | None = None
    caption_local_id: str | None = None
    description: str | None = None
    confidence: float | None = None

    @field_validator("bbox", mode="before")
    @classmethod
    def coerce_bbox(cls, value: Any) -> RawBBox:
        return coerce_bbox(value)


class RawPageExtraction(BaseModel):
    model_config = ConfigDict(extra="allow")

    document_id: str
    page: int = Field(ge=1)
    reading_order: list[str] = Field(default_factory=list)
    text_blocks: list[RawTextBlock] = Field(default_factory=list)
    visuals: list[RawVisual] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class PreprocessPage(BaseModel):
    document_id: str
    page_number: int
    page_image_path: str
    llm_input_path: str
    pdf_width: float
    pdf_height: float
    image_width: int
    image_height: int


class VerificationState(BaseModel):
    schema_check: Literal["passed", "failed", "pending"] = "pending"
    geometry: Literal["passed", "failed", "pending"] = "pending"
    llm_judge: Literal["passed", "failed", "pending", "waived"] = "pending"
    needs_human_review: bool = False
    attempts: int = 1
    warnings: list[str] = Field(default_factory=list)


def coerce_bbox(value: Any) -> RawBBox:
    if not isinstance(value, (list, tuple)) or len(value) != 4:
        raise ValueError("bbox must contain exactly four coordinates")
    try:
        x0, y0, x1, y1 = (float(coordinate) for coordinate in value)
    except (TypeError, ValueError) as exc:
        raise ValueError("bbox coordinates must be numbers") from exc
    return (x0, y0, x1, y1)
