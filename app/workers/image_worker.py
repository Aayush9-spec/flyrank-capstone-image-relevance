import time

from sqlalchemy import select

from app.core.database import SessionLocal
from app.core.config import settings
from app.models import Image, ImageEmbedding, Job
from app.services.embedding import generate_embedding
from app.services.vision import analyze_image, is_low_confidence


def process_image_job(job_id: int) -> None:
    db = SessionLocal()

    try:
        job = db.scalar(select(Job).where(Job.id == job_id))

        if job is None:
            raise ValueError(f"Job {job_id} not found.")

        if job.status in ("completed", "failed"):
            return

        max_attempts = max(1, job.max_attempts)

    finally:
        db.close()

    for attempt in range(1, max_attempts + 1):
        db = SessionLocal()

        try:
            job = db.scalar(select(Job).where(Job.id == job_id))

            if job is None:
                raise ValueError(f"Job {job_id} not found.")

            if job.status in ("completed", "failed"):
                return

            image_id = job.payload.get("image_id")
            tenant_id = job.payload.get("tenant_id", 1)

            image = db.scalar(
                select(Image).where(
                    Image.id == image_id,
                    Image.tenant_id == tenant_id,
                )
            )

            if image is None:
                raise ValueError("Image not found for this tenant.")

            job.status = "processing"
            job.attempts += 1
            image.processing_status = "processing"
            db.commit()

            metadata, _ = analyze_image(image.file_path)

            embedding_text = " ".join([
                metadata.subject,
                metadata.category,
                *metadata.attributes,
                metadata.caption,
            ])

            vector, _ = generate_embedding(embedding_text)

            image.subject = metadata.subject
            image.category = metadata.category
            image.attributes = metadata.attributes
            image.caption = metadata.caption
            image.vision_confidence = metadata.confidence
            image.low_confidence = is_low_confidence(metadata)
            image.processing_status = "completed"

            embedding = db.scalar(
                select(ImageEmbedding).where(
                    ImageEmbedding.image_id == image.id,
                    ImageEmbedding.model_name
                    == settings.ollama_embedding_model,
                )
            )

            if embedding is None:
                db.add(
                    ImageEmbedding(
                        image_id=image.id,
                        model_name=settings.ollama_embedding_model,
                        vector=vector,
                    )
                )
            else:
                embedding.vector = vector

            job.status = "completed"
            job.error_message = None
            db.commit()
            return

        except Exception as exc:
            db.rollback()

            job = db.scalar(select(Job).where(Job.id == job_id))

            if job is None:
                raise ValueError(f"Job {job_id} not found.") from exc

            image_id = job.payload.get("image_id")
            tenant_id = job.payload.get("tenant_id", 1)

            image = db.scalar(
                select(Image).where(
                    Image.id == image_id,
                    Image.tenant_id == tenant_id,
                )
            )

            job.error_message = str(exc)

            if job.attempts >= max_attempts:
                job.status = "failed"
                if image is not None:
                    image.processing_status = "failed"
            else:
                job.status = "pending"
                if image is not None:
                    image.processing_status = "pending"

            db.commit()

            if job.status == "failed":
                raise RuntimeError(
                    f"Image job {job_id} failed after "
                    f"{job.attempts} attempts: {exc}"
                ) from exc

        finally:
            db.close()

        time.sleep(min(2 ** attempt, 8))
