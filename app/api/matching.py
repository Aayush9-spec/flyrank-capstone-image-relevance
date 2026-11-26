from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.services.matching import match_images
from app.services.suggestions import save_suggestions
from app.schemas import MatchingResponse

router = APIRouter(prefix="/matching", tags=["Image Matching"])


@router.post("/{post_id}", response_model=MatchingResponse)
def create_matches(
    post_id: int,
    tenant_id: int = Query(default=1, gt=0),
    limit: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
):
    try:
        response = match_images(
            db=db,
            post_id=post_id,
            tenant_id=tenant_id,
            limit=limit,
        )

        save_suggestions(
            db=db,
            response=response,
            tenant_id=tenant_id,
        )

        db.commit()
        return response

    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    except Exception:
        db.rollback()
        raise
