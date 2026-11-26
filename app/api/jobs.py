from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import Job
from app.schemas import JobResponse, BatchProgressResponse

router = APIRouter(prefix="/jobs", tags=["Background Jobs"])


@router.get("/batch/progress", response_model=BatchProgressResponse)
def get_batch_progress(
    tenant_id: int = Query(default=1, gt=0),
    batch_id: str | None = Query(default=None, min_length=36, max_length=36),
    db: Session = Depends(get_db),
):
    query = select(Job).where(
        Job.payload["tenant_id"].as_integer() == tenant_id,
        Job.job_type == "process_image",
    )

    if batch_id is not None:
        query = query.where(Job.batch_id == batch_id)

    jobs = db.scalars(query).all()

    total = len(jobs)
    completed = sum(job.status == "completed" for job in jobs)
    failed = sum(job.status == "failed" for job in jobs)
    pending = sum(job.status == "pending" for job in jobs)
    processing = sum(job.status == "processing" for job in jobs)

    progress = (
        round((completed + failed) / total * 100, 2)
        if total else 0.0
    )

    return BatchProgressResponse(
        tenant_id=tenant_id,
        batch_id=batch_id,
        total_jobs=total,
        completed=completed,
        failed=failed,
        pending=pending,
        processing=processing,
        progress_percent=progress,
    )


@router.get("/{job_id}", response_model=JobResponse)
def get_job_status(
    job_id: int,
    tenant_id: int = Query(default=1, gt=0),
    db: Session = Depends(get_db),
):
    job = db.scalar(
        select(Job).where(
            Job.id == job_id,
            Job.payload["tenant_id"].as_integer() == tenant_id,
        )
    )

    if job is None:
        raise HTTPException(
            status_code=404,
            detail="Job not found for this tenant.",
        )

    return job