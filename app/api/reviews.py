from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import Suggestion
from app.schemas import ReviewRequest, ReviewResponse

router = APIRouter(prefix="/reviews", tags=["Suggestion Reviews"])


@router.patch("/{suggestion_id}", response_model=ReviewResponse)
def review_suggestion(
    suggestion_id: int,
    request: ReviewRequest,
    tenant_id: int = Query(default=1, gt=0),
    db: Session = Depends(get_db),
):
    suggestion = db.scalar(
        select(Suggestion).where(
            Suggestion.id == suggestion_id,
            Suggestion.tenant_id == tenant_id,
        )
    )

    if suggestion is None:
        raise HTTPException(
            status_code=404,
            detail="Suggestion not found for this tenant.",
        )

    suggestion.review_status = (
        "approved" if request.decision == "approve" else "rejected"
    )

    db.commit()
    db.refresh(suggestion)

    return ReviewResponse(
        suggestion_id=suggestion.id,
        post_id=suggestion.post_id,
        image_id=suggestion.image_id,
        review_status=suggestion.review_status,
        message=f"Suggestion {suggestion.review_status} successfully.",
    )
