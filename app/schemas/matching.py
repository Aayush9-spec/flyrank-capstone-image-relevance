from pydantic import BaseModel, ConfigDict, Field


class MatchResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    image_id: int
    similarity_score: float = Field(ge=-1.0, le=1.0)
    rank: int = Field(ge=1)
    accepted: bool
    reason: str


class MatchingResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    post_id: int
    matches: list[MatchResult]
    best_match_id: int | None
    no_confident_match: bool
    explanation: str
