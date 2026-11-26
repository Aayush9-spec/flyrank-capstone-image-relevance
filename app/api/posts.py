import re
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.models import Post, PostEmbedding
from app.schemas import PostCreate, PostResponse
from app.services.embedding import (
    EmbeddingServiceError,
    generate_embedding,
)

router = APIRouter(prefix="/posts", tags=["Blog Posts"])


@router.post("", response_model=PostResponse, status_code=201)
def create_post(
    request: PostCreate,
    tenant_id: int = Query(default=1, gt=0),
    db: Session = Depends(get_db),
):
    slug_base = re.sub(
        r"[^a-z0-9]+",
        "-",
        request.title.lower(),
    ).strip("-") or "post"

    slug = f"{slug_base}-{uuid.uuid4().hex[:8]}"

    post = Post(
        tenant_id=tenant_id,
        title=request.title,
        slug=slug,
        content=request.content,
        category=request.category,
    )

    try:
        db.add(post)
        db.flush()

        embedding_text = " ".join(
            filter(None, [
                post.title,
                post.category,
                post.content,
            ])
        )

        vector, _ = generate_embedding(embedding_text)

        db.add(
            PostEmbedding(
                post_id=post.id,
                model_name=settings.ollama_embedding_model,
                vector=vector,
            )
        )

        db.commit()
        db.refresh(post)

        return PostResponse(
            id=post.id,
            tenant_id=post.tenant_id,
            title=post.title,
            slug=post.slug,
            content=post.content,
            category=post.category,
            embedding_status="completed",
        )

    except EmbeddingServiceError as exc:
        db.rollback()
        raise HTTPException(
            status_code=503,
            detail="Post embedding generation failed. Please retry.",
        ) from exc

    except Exception:
        db.rollback()
        raise
