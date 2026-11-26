from io import BytesIO
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image as PILImage
from sqlalchemy import select

from app.main import app
from app.core.database import get_db
from app.models import Image, Job


class FakeDB:
    def __init__(self):
        self.images = []
        self.jobs = []
        self.next_image_id = 1
        self.next_job_id = 1

    def scalar(self, query):
        return None

    def add(self, obj):
        if isinstance(obj, Image):
            obj.id = self.next_image_id
            self.next_image_id += 1
            self.images.append(obj)
        elif isinstance(obj, Job):
            obj.id = self.next_job_id
            self.next_job_id += 1
            self.jobs.append(obj)

    def flush(self):
        pass

    def commit(self):
        pass

    def rollback(self):
        self.images.clear()
        self.jobs.clear()

    def close(self):
        pass


def make_test_image(color):
    buffer = BytesIO()
    image = PILImage.new("RGB", (100, 100), color)
    image.save(buffer, format="JPEG")
    buffer.seek(0)
    return buffer.getvalue()


def test_batch_upload_creates_jobs_with_same_batch_id(tmp_path, monkeypatch):
    fake_db = FakeDB()

    from app.api import images as images_api

    monkeypatch.setattr(
        images_api.settings,
        "image_storage_path",
        str(tmp_path),
    )

    monkeypatch.setattr(
        images_api.settings,
        "max_image_size_mb",
        10,
    )

    def override_get_db():
        yield fake_db

    app.dependency_overrides[get_db] = override_get_db

    try:
        client = TestClient(app)

        response = client.post(
            "/images/batch-upload?tenant_id=1",
            files=[
                ("files", ("first.jpg", make_test_image("red"), "image/jpeg")),
                ("files", ("second.jpg", make_test_image("blue"), "image/jpeg")),
            ],
        )

        assert response.status_code == 202

        data = response.json()

        assert data["total_files"] == 2
        assert len(data["items"]) == 2
        assert data["batch_id"]

        assert len(fake_db.images) == 2
        assert len(fake_db.jobs) == 2

        assert all(
            job.batch_id == data["batch_id"]
            for job in fake_db.jobs
        )

        assert all(
            job.status == "pending"
            for job in fake_db.jobs
        )

        assert len(list(Path(tmp_path).iterdir())) == 2

    finally:
        app.dependency_overrides.clear()


def test_batch_upload_rejects_empty_file_list():
    fake_db = FakeDB()

    def override_get_db():
        yield fake_db

    app.dependency_overrides[get_db] = override_get_db

    try:
        client = TestClient(app)

        response = client.post(
            "/images/batch-upload",
            files=[],
        )

        assert response.status_code == 422

    finally:
        app.dependency_overrides.clear()


def test_batch_upload_rejects_more_than_20_files():
    fake_db = FakeDB()

    def override_get_db():
        yield fake_db

    app.dependency_overrides[get_db] = override_get_db

    try:
        client = TestClient(app)

        files = [
            ("files", (f"image-{i}.jpg", make_test_image("red"), "image/jpeg"))
            for i in range(21)
        ]

        response = client.post("/images/batch-upload", files=files)

        assert response.status_code == 400
        assert "at most 20 images" in response.json()["detail"]

    finally:
        app.dependency_overrides.clear()
