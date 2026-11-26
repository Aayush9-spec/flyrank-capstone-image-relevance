from pydantic import BaseModel


class UploadResponse(BaseModel):
    image_id: int
    job_id: int
    filename: str
    processing_status: str
    message: str


class BatchUploadItem(BaseModel):
    image_id: int
    job_id: int
    filename: str
    processing_status: str


class BatchUploadResponse(BaseModel):
    batch_id: str
    tenant_id: int
    total_files: int
    items: list[BatchUploadItem]
    message: str