from typing import Literal

from pydantic import BaseModel, ConfigDict


class ReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["approve", "reject"]


class ReviewResponse(BaseModel):
    suggestion_id: int
    post_id: int
    image_id: int
    review_status: str
    message: str
