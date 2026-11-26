import hashlib
import uuid
from io import BytesIO
from pathlib import Path

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    HTTPException,
    Query,
    UploadFile,
)
from PIL import Image as PILImage, UnidentifiedImageError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.schemas import (
    UploadResponse,
    ImageResponse,
    BatchUploadItem,
    BatchUploadResponse,
)
from app.core.config import settings
from app.core.database import get_db
from app.models import Image, Job
from app.workers.image_worker import process_image_job

router = APIRouter(prefix="/images", tags=["Image Upload"])

ALLOWED_FORMATS = {
    "JPEG": ("jpg", "image/jpeg"),
    "PNG": ("png", "image/png"),
    "WEBP": ("webp", "image/webp"),
}


def create_image_job(db, file, tenant_id, batch_id=None, stored_files=None):
    content = file.file.read(
        settings.max_image_size_mb * 1024 * 1024 + 1
    )

    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    if len(content) > settings.max_image_size_mb * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail=f"Image exceeds the {settings.max_image_size_mb} MB limit.",
        )

    try:
        with PILImage.open(BytesIO(content)) as uploaded:
            image_format = uploaded.format
            uploaded.verify()

        if image_format not in ALLOWED_FORMATS:
            raise HTTPException(
                status_code=415,
                detail="Only JPEG, PNG, and WEBP images are supported.",
            )

        with PILImage.open(BytesIO(content)) as uploaded:
            width, height = uploaded.size

        if width <= 0 or height <= 0 or width * height > 25_000_000:
            raise HTTPException(
                status_code=400,
                detail="Image dimensions are invalid or too large.",
            )

    except (UnidentifiedImageError, OSError, SyntaxError) as exc:
        raise HTTPException(
            status_code=400,
            detail="The uploaded file is not a valid image.",
        ) from exc

    extension, mime_type = ALLOWED_FORMATS[image_format]
    digest = hashlib.sha256(content).hexdigest()

    existing = db.scalar(
        select(Image.id).where(Image.sha256 == digest)
    )

    if existing is not None:
        raise HTTPException(
            status_code=409,
            detail=f"Image '{file.filename}' has already been uploaded.",
        )

    original_filename = Path(file.filename or "upload").name[:255]
    stored_filename = f"{uuid.uuid4().hex}.{extension}"

    storage_dir = Path(settings.image_storage_path)
    storage_dir.mkdir(parents=True, exist_ok=True)

    destination = storage_dir / stored_filename
    destination.write_bytes(content)

    if stored_files is not None:
        stored_files.append(destination)

    image = Image(
        tenant_id=tenant_id,
        filename=original_filename,
        file_path=str(destination),
        sha256=digest,
        mime_type=mime_type,
        file_size=len(content),
        width=width,
        height=height,
        processing_status="pending",
    )

    db.add(image)
    db.flush()

    job = Job(
        job_type="process_image",
        status="pending",
        batch_id=batch_id,
        idempotency_key=f"image:{tenant_id}:{digest}",
        attempts=0,
        max_attempts=3,
        payload={
            "image_id": image.id,
            "tenant_id": tenant_id,
        },
    )

    db.add(job)
    db.flush()

    return image.id, job.id, original_filename


@router.post("/upload", response_model=UploadResponse, status_code=202)
def upload_image(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    tenant_id: int = Query(default=1, gt=0),
    db: Session = Depends(get_db),
):
    stored_files = []

    try:
        image_id, job_id, filename = create_image_job(
            db, file, tenant_id, stored_files=stored_files
        )
        db.commit()

    except Exception:
        db.rollback()
        for path in stored_files:
            path.unlink(missing_ok=True)
        raise

    background_tasks.add_task(process_image_job, job_id)

    return UploadResponse(
        image_id=image_id,
        job_id=job_id,
        filename=filename,
        processing_status="pending",
        message="Image uploaded. Processing has been queued.",
    )


@router.post(
    "/batch-upload",
    response_model=BatchUploadResponse,
    status_code=202,
)
def upload_images_batch(
    background_tasks: BackgroundTasks,
    files: list[UploadFile] = File(...),
    tenant_id: int = Query(default=1, gt=0),
    db: Session = Depends(get_db),
):
    if not files:
        raise HTTPException(
            status_code=400,
            detail="At least one image is required.",
        )

    if len(files) > 20:
        raise HTTPException(
            status_code=400,
            detail="A batch can contain at most 20 images.",
        )

    batch_id = str(uuid.uuid4())
    stored_files = []
    items = []

    try:
        for file in files:
            image_id, job_id, filename = create_image_job(
                db,
                file,
                tenant_id,
                batch_id=batch_id,
                stored_files=stored_files,
            )

            items.append(
                BatchUploadItem(
                    image_id=image_id,
                    job_id=job_id,
                    filename=filename,
                    processing_status="pending",
                )
            )

        db.commit()

    except Exception:
        db.rollback()

        for path in stored_files:
            path.unlink(missing_ok=True)

        raise

    for item in items:
        background_tasks.add_task(process_image_job, item.job_id)

    return BatchUploadResponse(
        batch_id=batch_id,
        tenant_id=tenant_id,
        total_files=len(items),
        items=items,
        message="Batch uploaded. Image processing has been queued.",
    )


@router.get("/{image_id}", response_model=ImageResponse)
def get_image(
    image_id: int,
    tenant_id: int = Query(default=1, gt=0),
    db: Session = Depends(get_db),
):
    image = db.scalar(
        select(Image).where(
            Image.id == image_id,
            Image.tenant_id == tenant_id,
        )
    )

    if image is None:
        raise HTTPException(
            status_code=404,
            detail="Image not found for this tenant.",
        )

    return image