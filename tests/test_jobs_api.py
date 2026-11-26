from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.main import app
from app.core.database import get_db


class FakeScalars:
    def __init__(self, jobs):
        self.jobs = jobs

    def all(self):
        return self.jobs


class FakeDB:
    def __init__(self, jobs):
        self.jobs = jobs
        self.query_count = 0

    def scalars(self, query):
        self.query_count += 1
        return FakeScalars(self.jobs)


def run_progress_request(jobs, batch_id=None):
    fake_db = FakeDB(jobs)

    def override_get_db():
        yield fake_db

    app.dependency_overrides[get_db] = override_get_db

    try:
        client = TestClient(app)

        params = {"tenant_id": 1}
        if batch_id is not None:
            params["batch_id"] = batch_id

        response = client.get("/jobs/batch/progress", params=params)

        return response, fake_db

    finally:
        app.dependency_overrides.clear()


def test_batch_progress_counts_all_job_statuses():
    jobs = [
        SimpleNamespace(status="completed"),
        SimpleNamespace(status="completed"),
        SimpleNamespace(status="failed"),
        SimpleNamespace(status="pending"),
        SimpleNamespace(status="processing"),
    ]

    response, fake_db = run_progress_request(
        jobs,
        batch_id="12345678-1234-1234-1234-123456789012",
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total_jobs"] == 5
    assert data["completed"] == 2
    assert data["failed"] == 1
    assert data["pending"] == 1
    assert data["processing"] == 1
    assert data["progress_percent"] == 60.0
    assert data["batch_id"] == "12345678-1234-1234-1234-123456789012"
    assert fake_db.query_count == 1


def test_batch_progress_returns_zero_for_empty_batch():
    response, _ = run_progress_request(
        [],
        batch_id="12345678-1234-1234-1234-123456789012",
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total_jobs"] == 0
    assert data["completed"] == 0
    assert data["failed"] == 0
    assert data["progress_percent"] == 0.0


def test_batch_progress_without_batch_id():
    jobs = [
        SimpleNamespace(status="completed"),
        SimpleNamespace(status="pending"),
    ]

    response, _ = run_progress_request(jobs)

    assert response.status_code == 200

    data = response.json()

    assert data["batch_id"] is None
    assert data["total_jobs"] == 2
    assert data["progress_percent"] == 50.0
