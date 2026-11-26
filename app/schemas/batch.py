from pydantic import BaseModel


class BatchProgressResponse(BaseModel):
    tenant_id: int
    batch_id: str | None
    total_jobs: int
    completed: int
    failed: int
    pending: int
    processing: int
    progress_percent: float
