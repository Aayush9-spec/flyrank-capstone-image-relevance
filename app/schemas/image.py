from pydantic import BaseModel, ConfigDict, Field


class ImageMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    subject: str = Field(min_length=2, max_length=255)
    category: str = Field(min_length=2, max_length=100)
    attributes: list[str] = Field(min_length=1, max_length=30)
    caption: str = Field(min_length=5, max_length=1000)
    confidence: float = Field(ge=0.0, le=1.0)


class ImageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str
    subject: str | None
    category: str | None
    attributes: list[str]
    caption: str | None
    vision_confidence: float | None
    low_confidence: bool
    processing_status: str
