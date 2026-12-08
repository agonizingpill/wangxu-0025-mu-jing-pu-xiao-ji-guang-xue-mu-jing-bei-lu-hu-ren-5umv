"""HTTP-layer checks for the batch recheck endpoint using dependency override."""
import sys
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from main import app  # noqa: E402
from core import access  # noqa: E402
from domain import batch_review  # noqa: E402
from domain.contracts import BatchReviewInput  # noqa: E402
from tests.test_batch_review import FakeConn, build_dataset  # noqa: E402

ACTOR = {"id": 7, "username": "operator", "role": "operator"}


@pytest.fixture()
def client(monkeypatch):
    conn = FakeConn(*build_dataset())

    @staticmethod
    def fake_transaction():
        class Ctx:
            def __enter__(self_inner):
                return conn

            def __exit__(self_inner, *exc):
                return False

        return Ctx()

    monkeypatch.setattr("domain.batch_review_routes.transaction", fake_transaction)
    app.dependency_overrides[access.identity] = lambda: ACTOR
    yield TestClient(app), conn
    app.dependency_overrides.clear()


def payload():
    return {
        "code": "REVIEW-Q15-2026-12-08",
        "reviewed_on": date(2026, 12, 8).isoformat(),
        "pair_codes": [f"PAIR-{i:02d}" for i in range(1, 25)],
        "scan_window_days": 30,
    }


def test_endpoint_creates_then_reuses_review(client):
    http, conn = client
    first = http.post("/batch-reviews", json=payload())
    assert first.status_code == 201
    body = first.json()
    assert body["reused"] is False
    assert body["summary"] == {"lendable": 19, "retest_required": 4, "cannot_lend": 1}

    second = http.post("/batch-reviews", json=payload())
    assert second.status_code == 201 and second.json()["reused"] is True
    assert len(conn.review_pairs) == 24  # retry wrote nothing extra

    fetched = http.get("/batch-reviews/REVIEW-Q15-2026-12-08")
    assert fetched.status_code == 200
    assert fetched.json()["summary"] == body["summary"]


def test_endpoint_rejects_duplicate_pair_codes(client):
    http, _conn = client
    bad = payload()
    bad["pair_codes"].append("PAIR-01")
    response = http.post("/batch-reviews", json=bad)
    assert response.status_code == 422


def test_endpoint_reports_missing_docket(client):
    http, conn = client
    bad = payload()
    bad["code"] = "REVIEW-BAD"
    bad["pair_codes"] = ["PAIR-01", "PAIR-99"]
    response = http.post("/batch-reviews", json=bad)
    assert response.status_code == 404
    assert conn.reviews == {}
