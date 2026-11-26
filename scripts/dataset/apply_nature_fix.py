import hashlib
import json
import re
from pathlib import Path

from sqlalchemy import delete, select

from app.core.database import SessionLocal
from app.models import Image, ImageEmbedding, Job, Suggestion
from app.models.image_tag import ImageTag

ROOT = Path(__file__).resolve().parents[2]
CANDIDATES = ROOT / "data/metadata/replacement_candidates.json"
MANIFEST = ROOT / "data/metadata/images.json"

IMAGE_ID = 36
CANDIDATE_INDEX = 19


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def clean_url(value):
    match = re.fullmatch(r"\[([^]]+)\]\((https?://[^)]+)\)", value or "")
    return match.group(2) if match else value


def clean_author(value):
    return re.sub(r"<[^>]+>", "", value or "").strip()


def main():
    candidates = json.loads(CANDIDATES.read_text(encoding="utf-8"))
    item = candidates[CANDIDATE_INDEX]

    path = ROOT / item["filename"]
    if not path.is_file():
        raise FileNotFoundError(path)

    actual_hash = sha256_file(path)
    if actual_hash != item["sha256"]:
        raise ValueError("Replacement SHA-256 verification failed.")

    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    manifest_item = manifest["images"][IMAGE_ID - 5]

    db = SessionLocal()
    try:
        image = db.scalar(
            select(Image).where(Image.id == IMAGE_ID)
        )
        if image is None:
            raise ValueError("Image 36 not found.")

        if image.tenant_id != 1:
            raise ValueError("Unexpected tenant for image 36.")

        duplicate = db.scalar(
            select(Image.id).where(
                Image.sha256 == actual_hash,
                Image.id != IMAGE_ID,
            )
        )
        if duplicate is not None:
            raise ValueError(f"Hash already belongs to image {duplicate}.")

        job = db.scalar(
            select(Job).where(
                Job.payload["image_id"].as_integer() == IMAGE_ID
            )
        )
        if job is None:
            raise ValueError("Processing job for image 36 not found.")

        new_key = f"image:{image.tenant_id}:{actual_hash}"
        conflict = db.scalar(
            select(Job.id).where(
                Job.idempotency_key == new_key,
                Job.id != job.id,
            )
        )
        if conflict is not None:
            raise ValueError(f"Idempotency key belongs to job {conflict}.")

        # Prepare manifest update before database commit.
        manifest_item["filename"] = item["filename"]
        manifest_item["category"] = "nature"
        manifest_item["source_url"] = clean_url(item["source_url"])
        manifest_item["license"] = item["license"]
        manifest_item["license_url"] = clean_url(item["license_url"])
        manifest_item["author"] = clean_author(item["author"])
        manifest_item["sha256"] = actual_hash
        manifest_item["width"] = item["width"]
        manifest_item["height"] = item["height"]
        manifest_item["mime_type"] = item["mime_type"]
        manifest_item["subject"] = "Lake Louise landscape"
        manifest_item["description"] = "Lake Louise panoramic landscape photograph"

        serialized = json.dumps(
            manifest, indent=2, ensure_ascii=False
        )

        temp_manifest = MANIFEST.with_suffix(".json.tmp")
        temp_manifest.write_text(serialized, encoding="utf-8")

        try:
            db.execute(
                delete(ImageEmbedding).where(
                    ImageEmbedding.image_id == IMAGE_ID
                )
            )
            db.execute(
                delete(ImageTag).where(
                    ImageTag.image_id == IMAGE_ID
                )
            )
            db.execute(
                delete(Suggestion).where(
                    Suggestion.image_id == IMAGE_ID
                )
            )

            image.filename = path.name
            image.file_path = str(path.resolve())
            image.sha256 = actual_hash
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

            job.idempotency_key = new_key
            job.status = "pending"
            job.attempts = 0
            job.error_message = None

            db.commit()
            temp_manifest.replace(MANIFEST)

        except Exception:
            db.rollback()
            if temp_manifest.exists():
                temp_manifest.unlink()
            raise

        print("Nature replacement applied.")
        print("Image ID:", IMAGE_ID)
        print("Job ID:", job.id)
        print("New filename:", image.filename)
        print("SHA-256 verified:", actual_hash)
        print("Processing status:", image.processing_status)

    finally:
        db.close()


if __name__ == "__main__":
    main()
