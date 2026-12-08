"""End-to-end checks for the 24-pair GRID-Q15 batch recheck campaign.

A PostgreSQL server is not available in every development sandbox, so the
fixtures implement an in-memory connection that mirrors the psycopg
``dict_row`` surface (execute/fetchone/fetchall, cursor.executemany) used by
the domain modules.  The classification and curve-fitting code under test is
the production code.
"""
import sys
import time
from datetime import date, timedelta
from pathlib import Path

import pytest
from psycopg.types.json import Jsonb

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from domain import batch_review  # noqa: E402
from domain.contracts import BatchReviewInput  # noqa: E402

REVIEW_ON = date(2026, 12, 8)
PICKUP = date(2026, 12, 9)
RETURN = date(2026, 12, 16)
WINDOW = 30
POSITIONS = (0, 20, 40, 50, 60, 80, 100)
NOMINAL = 10.0
PITCH = 50.0


def readings(center_x):
    # Mild quadratic field curvature keeps every unit within +-2% of nominal
    # while giving the Chebyshev fit a non-trivial but stable residual.
    return [{"radius_hundredths": r,
             "image_pitch_um": round(PITCH * (center_x + 0.02 * (r / 100 - 0.5) ** 2), 3)}
            for r in POSITIONS]


class FakeCursor:
    def __init__(self, conn):
        self.conn = conn

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def executemany(self, statement, params_list):
        if "INSERT INTO batch_review_pairs" in statement:
            target = self.conn._staging_pairs if self.conn._staging_pairs is not None else self.conn.review_pairs
            for params in params_list:
                review, pair, decision, eyepiece, diff_pct, offset_pct, reasons = params
                target.append({"review": review, "pair": pair, "decision": decision})
        else:  # pragma: no cover - defensive
            raise AssertionError(statement)


class FakeConn:
    """In-memory stand-in for a psycopg connection with dict_row."""

    def __init__(self, pairs, scans):
        self.pairs = pairs
        self.scans = scans
        self.reviews = {}
        self.review_pairs = []
        self.commits = 0
        self._staging_reviews = None
        self._staging_pairs = None
        self.last_statement = ""

    def transaction(self):
        return FakeTransaction(self)

    def cursor(self):
        return FakeCursor(self)

    def execute(self, statement, params=None):
        self.last_statement = statement
        if "FROM optical_pairs WHERE code = ANY" in statement:
            wanted = params[0]
            rows = [self.pairs[code] for code in wanted if code in self.pairs]
            return Result(rows)
        if "FROM grid_scans s" in statement:
            rows = []
            for code in params[0]:
                scan = self.scans[code]
                rows.append({
                    "code": code, "scan": code, "eyepiece": scan["eyepiece"], "slide": scan["slide"],
                    "measured_on": scan["measured_on"], "school": scan["school"],
                    "aperture_hundredths": 2320, "nominal_x": NOMINAL, "sleeve_family": "plain",
                    "pitch_um": PITCH, "trace_ref": "STONE-SCALE-Q15",
                    "valid_from": date(2026, 6, 1), "valid_until": date(2027, 1, 31),
                })
            return Result(rows)
        if "FROM grid_readings" in statement:
            rows = [point for code in params[0] for point in (
                {"scan": code, **point} for point in self.scans[code]["readings"])]
            return Result(rows)
        if "count(*) AS fresh_scans" in statement:
            eyepieces, review_on, _window_days, cap = params
            latest = {}
            for scan in self.scans.values():
                if scan["eyepiece"] in eyepieces and scan["measured_on"] <= cap:
                    latest[scan["eyepiece"]] = max(latest.get(scan["eyepiece"], date.min), scan["measured_on"])
            cutoff = review_on - timedelta(days=WINDOW)
            rows = [{"eyepiece": ep, "fresh_scans": 1, "latest_scan_on": day}
                    for ep, day in latest.items() if day > cutoff]
            return Result(rows)
        if "SELECT code,result FROM batch_reviews" in statement:
            row = self.reviews.get(params[0])
            return Result([row] if row else [])
        if "SELECT result FROM batch_reviews" in statement:
            row = self.reviews.get(params[0])
            if row is None:
                return Result([])
            return Result([row])
        if "INSERT INTO batch_reviews(" in statement:
            code = params[0]
            payload = params[7].obj if isinstance(params[7], Jsonb) else params[7]
            target = self._staging_reviews if self._staging_reviews is not None else self.reviews
            target[code] = {"code": code, "result": payload}
            return Result([{"code": code}])
        raise AssertionError(f"unexpected SQL: {statement}")  # pragma: no cover


class FakeTransaction:
    def __init__(self, conn):
        self.conn = conn

    def __enter__(self):
        self.conn._staging_reviews = dict(self.conn.reviews)
        self.conn._staging_pairs = list(self.conn.review_pairs)
        return self

    def __exit__(self, exc_type, *_rest):
        if exc_type is None:
            self.conn.reviews = self.conn._staging_reviews
            self.conn.review_pairs = self.conn._staging_pairs
            self.conn._staging_reviews = self.conn._staging_pairs = None
            self.conn.commits += 1
        else:
            self.conn._staging_reviews = self.conn._staging_pairs = None
        return False


class Result:
    def __init__(self, rows):
        self._rows = rows

    def fetchall(self):
        return list(self._rows)

    def fetchone(self):
        return self._rows[0] if self._rows else None


def build_dataset():
    """24 pairs: 19 healthy, 4 stale re-scans, 1 single-unit +2% offset."""
    pairs, scans = {}, {}

    def add_pair(index, qh_x, hs_x, measured_on, stale=False, faulty=False):
        qh_ep = f"QH-E{index:02d}"
        hs_ep = f"HS-E{index:02d}"
        qh_scan, hs_scan = f"{qh_ep}-SCAN", f"{hs_ep}-SCAN"
        pair_code = f"PAIR-{index:02d}"
        # Every pair clears 1.2%: inter-lab gap is 0.20x on a 10x lens = 2.0%.
        pairs[pair_code] = {
            "code": pair_code, "lending_scan": qh_scan, "receiving_scan": hs_scan,
            "pickup_on": PICKUP, "return_on": RETURN,
        }
        scans[qh_scan] = {"eyepiece": qh_ep, "slide": "GRID-Q15", "measured_on": measured_on,
                          "school": "QH-LAB", "readings": readings(qh_x)}
        scans[hs_scan] = {"eyepiece": hs_ep, "slide": "GRID-Q15", "measured_on": measured_on,
                          "school": "HS-LAB", "readings": readings(hs_x)}

    fresh_day = REVIEW_ON - timedelta(days=3)
    stale_day = REVIEW_ON - timedelta(days=44)
    # A 0.13x gap on a 10x lens is a 1.3% inter-lab difference (> 1.2%), while
    # both units individually stay inside the +-2% nominal-offset envelope.
    for index in range(1, 20):  # 19 healthy pairs with fresh re-scans
        add_pair(index, 9.95, 10.08, fresh_day)
    for index in range(20, 24):  # 4 pairs lacking a recent re-scan
        add_pair(index, 9.95, 10.08, stale_day)
    # Lending unit sits 2.5% above nominal: single-unit anomaly, still stopped
    # even though the pair-level gap mirrors the rest of the batch.
    add_pair(24, 10.25, 10.38, fresh_day, faulty=True)
    return pairs, scans


@pytest.fixture()
def conn():
    pairs, scans = build_dataset()
    return FakeConn(pairs, scans)


def request_obj():
    return BatchReviewInput(
        code="REVIEW-Q15-2026-12-08", reviewed_on=REVIEW_ON,
        pair_codes=[f"PAIR-{i:02d}" for i in range(1, 25)], scan_window_days=WINDOW,
    )


def test_classification_counts_and_systematic_batch_flag(conn):
    result, reused = batch_review.run_review(conn, request_obj(), "operator")
    assert reused is False
    assert result["pair_count"] == 24
    assert result["summary"] == {"lendable": 19, "retest_required": 4, "cannot_lend": 1}
    assert result["batch_systematic_difference"] is True
    # Every pair crosses 1.2%, yet no healthy unit is individually condemned.
    for item in result["items"]:
        assert item["maximum_difference_pct"] > 1.2
    lendable = [item for item in result["items"] if item["decision"] == "lendable"]
    assert all("nominal_offset" not in item["reasons"] for item in lendable)
    assert all("unstable_response_fit" not in item["reasons"] for item in lendable)

    stale = {item["pair"]: item for item in result["items"] if item["decision"] == "retest_required"}
    assert set(stale) == {f"PAIR-{i:02d}" for i in range(20, 24)}
    assert all("missing_fresh_rescan" in item["reasons"] for item in stale.values())
    assert all(item["latest_scan_on"] is None for item in stale.values())

    faulty = next(item for item in result["items"] if item["decision"] == "cannot_lend")
    assert faulty["pair"] == "PAIR-24" and faulty["lending_eyepiece"] == "QH-E24"
    assert "nominal_offset" in faulty["reasons"]
    assert faulty["maximum_nominal_offset_pct"] > 2.0


def test_returns_within_three_seconds(conn):
    start = time.perf_counter()
    batch_review.run_review(conn, request_obj(), "operator")
    assert time.perf_counter() - start < 3.0


def test_retry_is_idempotent_and_does_not_reconsume_slots(conn):
    request = request_obj()
    first, reused_first = batch_review.run_review(conn, request, "operator")
    second, reused_second = batch_review.run_review(conn, request, "operator")
    assert reused_first is False and reused_second is True
    assert first == second
    assert len(conn.reviews) == 1
    assert len(conn.review_pairs) == 24  # only the first run wrote rows
    assert batch_review.stored_review(conn, request.code) == first


def test_failure_rolls_back_without_touching_certificates_or_kits(conn, monkeypatch):
    def boom(*_args, **_kwargs):
        raise RuntimeError("storage failed while persisting the review")

    monkeypatch.setattr(conn, "cursor", boom)
    with pytest.raises(RuntimeError):
        with conn.transaction():
            batch_review.run_review(conn, request_obj(), "operator")
    assert conn.reviews == {} and conn.review_pairs == []
    # The failure surfaces before any certificate/kit table is touched.
    assert "mutual_certificates" not in conn.last_statement
    assert "interschool_kits" not in conn.last_statement


def test_successful_run_commits_through_transaction(conn):
    with conn.transaction():
        result, reused = batch_review.run_review(conn, request_obj(), "operator")
    assert reused is False and conn.commits == 1
    assert len(conn.review_pairs) == 24


def test_missing_pair_is_rejected_without_partial_write(conn):
    request = BatchReviewInput(
        code="REVIEW-BAD", reviewed_on=REVIEW_ON, pair_codes=["PAIR-01", "PAIR-99"],
    )
    from core.errors import DomainError
    with pytest.raises(DomainError) as exc:
        batch_review.run_review(conn, request, "operator")
    assert exc.value.status == 404
    assert conn.reviews == {}
