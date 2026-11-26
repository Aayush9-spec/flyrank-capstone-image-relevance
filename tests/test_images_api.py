from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.main import app
from app.core.database import get_db


class FakeDB:
    def __init__(self, image):
        self.image = image

    def scalar(self, query):
        return self.image


def make_image():
    return SimpleNamespace(
        id=1,
        filename="test-fox.jpg",
        subject="red fox",
        category="wildlife",
        attributes=["orange fur", "wild animal"],
        caption="A red fox standing on a rock.",
        vision_confidence=0.95,
        low_confidence=False,
        processing_status="completed",
    )


def run_image_request(image, image_id=1, tenant_id=1):
    fake_db = FakeDB(image)

    def override_get_db():
        yield fake_db

    app.dependency_overrides[get_db] = override_get_db

    try:
        client = TestClient(app)
        return client.get(
            f"/images/{image_id}?tenant_id={tenant_id}"
        )
    finally:
        app.dependency_overrides.clear()


def test_get_image_returns_metadata_and_confidence():
    response = run_image_request(make_image())

    assert response.status_code == 200
    assert response.json()["subject"] == "red fox"
    assert response.json()["low_confidence"] is False
    assert response.json()["processing_status"] == "completed"


def test_get_image_returns_404_when_missing():
    response = run_image_request(None)

    assert response.status_code == 404


def test_get_image_returns_404_for_wrong_tenant():
    response = run_image_request(None, tenant_id=999)

    assert response.status_code == 404
