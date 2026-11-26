import hashlib
import json
from pathlib import Path

from sqlalchemy import select, delete

from app.core.database import SessionLocal
from app.models import Image, ImageEmbedding, Job, Suggestion
from app.models.image_tag import ImageTag

ROOT = Path(__file__).resolve().parents[2]
PLAN_PATH = ROOT / "data/metadata/curation_plan.json"
MANIFEST_PATH = ROOT / "data/metadata/images.json"


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main():
    plan = json.loads(PLAN_PATH.read_text(encoding="utf-8"))
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    replacements = plan["replacements"]

    if len(replacements) != 16:
        raise ValueError("Expected exactly 16 replacements.")

    db = SessionLocal()
    updated_jobs = []

    try:
        # Validate all files and database records before changing anything.
        for item in replacements:
            path = ROOT / item["new_filename"]

            if not path.is_file():
                raise FileNotFoundError(path)

            if sha256_file(path) != item["sha256"]:
                raise ValueError(f"Hash mismatch: {path}")

            image = db.scalar(
                select(Image).where(Image.id == item["image_id"])
            )

            if image is None:
                raise ValueError(f"Image ID {item['image_id']} not found.")

            duplicate = db.scalar(
                select(Image.id).where(
                    Image.sha256 == item["sha256"],
                    Image.id != item["image_id"],
                )
            )

            if duplicate is not None:
                raise ValueError(
                    f"Replacement hash already belongs to image {duplicate}."
                )

            job = db.scalar(
                select(Job).where(
                    Job.payload["image_id"].as_integer() == item["image_id"]
                )
            )

            if job is None:
                raise ValueError(
                    f"No processing job found for image {item['image_id']}."
                )

        # Apply all database changes in one transaction.
        for item in replacements:
            image = db.scalar(
                select(Image).where(Image.id == item["image_id"])
            )

            job = db.scalar(
                select(Job).where(
                    Job.payload["image_id"].as_integer() == item["image_id"]
                )
            )

            path = ROOT / item["new_filename"]

            db.execute(
                delete(ImageEmbedding).where(
                    ImageEmbedding.image_id == image.id
                )
            )

            db.execute(
                delete(ImageTag).where(ImageTag.image_id == image.id)
            )

            db.execute(
                delete(Suggestion).where(
                    Suggestion.image_id == image.id
                )
            )

            image.filename = path.name
            image.file_path = str(path)
            image.sha256 = item["sha256"]
            image.mime_type = item["mime_type"]
            image.file_size = path.stat().st_size
            image.width = item["width"]
            image.height = item["height"]

            image.subject = None
            image.category = None
            image.attributes = []
            image.caption = None
            image.vision_confidence = None
            image.low_confidence = False
            image.processing_status = "pending"

            job.idempotency_key = (
                f"image:{image.tenant_id}:{item['sha256']}"
            )
            job.status = "pending"
            job.attempts = 0
            job.error_message = None

            updated_jobs.append(job.id)

            # Update the corresponding dataset manifest record.
            manifest_item = manifest["images"][image.id - 5]

            manifest_item["filename"] = item["new_filename"]

            for key in (
                "category",
                "source_url",
                "license",
                "license_url",
                "author",
                "sha256",
                "width",
                "height",
                "mime_type",
            ):
                manifest_item[key] = item[key]

            manifest_item["subject"] = item["source_title"]
            manifest_item["description"] = item["source_title"]
        db.commit()

        MANIFEST_PATH.write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

        print("Replacement transaction committed.")
        print("Images updated:", len(replacements))
        print("Image IDs preserved:", True)
        print("Jobs reset:", len(updated_jobs))
        print("Dataset manifest updated.")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    main()
