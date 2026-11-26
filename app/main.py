from fastapi import FastAPI

from app.api.posts import router as posts_router
from app.core.config import settings
from app.api.matching import router as matching_router
from app.api.reviews import router as reviews_router
from app.api.images import router as images_router
from app.api.jobs import router as jobs_router

app = FastAPI(
    title=settings.app_name,
    description=(
        "AI-powered image understanding, automatic tagging, "
        "and semantic content matching."
    ),
    version="0.1.0",
)

app.include_router(matching_router)
app.include_router(reviews_router)
app.include_router(images_router)
app.include_router(jobs_router)
app.include_router(posts_router)


@app.get("/", tags=["General"])
def root():
    return {
        "message": "Image Relevance and Auto-Tagging Engine API",
        "status": "running",
        "version": "0.1.0",
    }


@app.get("/health", tags=["Health"])
def health():
    return {
        "status": "healthy",
        "application": settings.app_name,
    }
