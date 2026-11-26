from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from app.workers.image_worker import process_image_job


def make_job(status="pending", attempts=0, max_attempts=3):
    return SimpleNamespace(
        id=1,
        status=status,
        attempts=attempts,
        max_attempts=max_attempts,
        payload={"image_id": 10, "tenant_id": 1},
        error_message=None,
    )


def make_image():
    return SimpleNamespace(
        id=10,
        file_path="test.jpg",
        subject=None,
        category=None,
        attributes=[],
        caption=None,
        vision_confidence=None,
        processing_status="pending",
    )


def test_completed_job_is_not_processed_again():
    job = make_job(status="completed")
    db = MagicMock()
    db.scalar.return_value = job

    with patch(
        "app.workers.image_worker.SessionLocal",
        return_value=db,
    ):
        process_image_job(1)

    assert job.status == "completed"
    db.commit.assert_not_called()


def test_worker_retries_and_completes_successfully():
    job = make_job(max_attempts=2)
    image = make_image()
    db = MagicMock()

    def find_record(query):
        sql = str(query)
        if "jobs" in sql:
            return job
        if "images" in sql:
            return image
        return None

    db.scalar.side_effect = find_record

    metadata = SimpleNamespace(
        subject="golden retriever",
        category="pet",
        attributes=["golden fur", "sitting"],
        caption="A golden retriever sitting outdoors.",
        confidence=0.95,
    )

    with (
        patch(
            "app.workers.image_worker.SessionLocal",
            return_value=db,
        ),
        patch(
            "app.workers.image_worker.analyze_image",
            side_effect=[RuntimeError("Temporary failure"), (metadata, 100)],
        ),
        patch(
            "app.workers.image_worker.generate_embedding",
            return_value=([0.1] * 384, 50),
        ),
        patch("app.workers.image_worker.time.sleep"),
    ):
        process_image_job(1)

    assert job.attempts == 2
    assert job.status == "completed"
    assert image.processing_status == "completed"


def test_worker_marks_job_failed_after_max_attempts():
    job = make_job(max_attempts=2)
    image = make_image()
    db = MagicMock()

    def find_record(query):
        sql = str(query)
        if "jobs" in sql:
            return job
        if "images" in sql:
            return image
        return None

    db.scalar.side_effect = find_record

    with (
        patch(
            "app.workers.image_worker.SessionLocal",
            return_value=db,
        ),
        patch(
            "app.workers.image_worker.analyze_image",
            side_effect=RuntimeError("Vision service unavailable"),
        ),
        patch("app.workers.image_worker.time.sleep"),
    ):
        with pytest.raises(RuntimeError, match="failed after 2 attempts"):
            process_image_job(1)

    assert job.attempts == 2
    assert job.status == "failed"
    assert image.processing_status == "failed"


def test_worker_flags_low_confidence_image():
    job = make_job(max_attempts=1)
    image = make_image()

    db = MagicMock()

    def find_record(query):
        sql = str(query)
        if "jobs" in sql:
            return job
        if "images" in sql:
            return image
        return None

    db.scalar.side_effect = find_record

    metadata = SimpleNamespace(
        subject="unclear animal",
        category="wildlife",
        attributes=["brown fur", "outdoors"],
        caption="An animal standing outdoors.",
        confidence=0.40,
    )

    with (
        patch(
            "app.workers.image_worker.SessionLocal",
            return_value=db,
        ),
        patch(
            "app.workers.image_worker.analyze_image",
            return_value=(metadata, 100),
        ),
        patch(
            "app.workers.image_worker.generate_embedding",
            return_value=([0.1] * 384, 50),
        ),
    ):
        process_image_job(1)

    assert job.status == "completed"
    assert image.processing_status == "completed"
    assert image.low_confidence is True


def test_failed_job_is_not_processed_again():
    job = make_job(status="failed", attempts=3)
    db = MagicMock()
    db.scalar.return_value = job

    with patch(
        "app.workers.image_worker.SessionLocal",
        return_value=db,
    ):
        process_image_job(1)

    assert job.status == "failed"
    assert job.attempts == 3
    db.commit.assert_not_called()
