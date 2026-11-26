from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.models import Suggestion
from app.schemas import MatchingResponse


def save_suggestions(
    db: Session,
    response: MatchingResponse,
    tenant_id: int,
) -> int:
    db.execute(
        delete(Suggestion).where(
            Suggestion.post_id == response.post_id,
            Suggestion.tenant_id == tenant_id,
        )
    )

    suggestions = [
        Suggestion(
            tenant_id=tenant_id,
            post_id=response.post_id,
            image_id=match.image_id,
            similarity_score=match.similarity_score,
            rank=match.rank,
            guard_status="accepted" if match.accepted else "rejected",
            reason=match.reason,
            review_status="pending",
        )
        for match in response.matches
    ]

    db.add_all(suggestions)
    db.flush()

    return len(suggestions)
