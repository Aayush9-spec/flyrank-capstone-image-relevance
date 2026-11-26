from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core.database import get_db


class FakeDB:
    def __init__(self, suggestion):
        self.suggestion = suggestion

    def scalar(self, query):
        return self.suggestion

    def commit(self):
        pass

    def refresh(self, suggestion):
        pass


@pytest.mark.parametrize(
    ("decision", "expected"),
    [
        ("approve", "approved"),
        ("reject", "rejected"),
    ],
)
def test_review_decisions(decision, expected):
    suggestion = SimpleNamespace(
        id=2,
        tenant_id=1,
        post_id=1,
        image_id=1,
        review_status="pending",
    )
    fake_db = FakeDB(suggestion)

    def override_get_db():
        yield fake_db

    app.dependency_overrides[get_db] = override_get_db

    try:
        client = TestClient(app)
        response = client.patch(
            "/reviews/2?tenant_id=1",
            json={"decision": decision},
        )

        assert response.status_code == 200
        assert response.json()["review_status"] == expected
    finally:
        app.dependency_overrides.clear()


def test_review_rejects_wrong_tenant():
    fake_db = FakeDB(None)

    def override_get_db():
        yield fake_db

    app.dependency_overrides[get_db] = override_get_db

    try:
        client = TestClient(app)
        response = client.patch(
            "/reviews/2?tenant_id=999",
            json={"decision": "approve"},
        )

        assert response.status_code == 404
    finally:
        app.dependency_overrides.clear()
