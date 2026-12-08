"""Sign optical mutual recognition after independent midpoint spot checks."""
from core.errors import DomainError
from domain.comparison_book import get
from domain.grid_evidence import evidence
from domain.optical_comparison import MAX_DIFFERENCE_PCT


def certificate(conn, code):
    return conn.execute("SELECT * FROM mutual_certificates WHERE pair=%s", (code,)).fetchone()


def authorize(conn, code, witness, actor):
    pair = get(conn, code, lock=True)
    if pair["submitted_by"] == actor:
        raise DomainError(409, "A different supervisor must sign optical recognition")
    job = conn.execute("SELECT kind,status,result FROM jobs WHERE id=%s", (witness.job_id,)).fetchone()
    if (
        not job or job["kind"] != "compare_eyepiece_curves" or job["status"] != "succeeded"
        or job["result"]["pair"] != code or job["result"]["outcome"] != "compatible"
    ):
        raise DomainError(409, "A compatible curve comparison for this pair is required")
    nominal = float(evidence(conn, pair["lending_scan"])["nominal_x"])
    checkpoint = next(point for point in job["result"]["cross_field"] if point["radius"] == .50)
    observed = (witness.observed_lending_x, witness.observed_receiving_x)
    expected = (checkpoint["lending_x"], checkpoint["receiving_x"])
    difference = max(abs(a - b) for a, b in zip(observed, expected, strict=True))
    difference = max(difference, abs(observed[0] - observed[1])) * 100 / nominal
    if difference > MAX_DIFFERENCE_PCT:
        raise DomainError(409, "Spot-check magnification differs from modeled or partner reading by over 1.2%")
    return conn.execute(
        """
        INSERT INTO mutual_certificates(pair,job_id,witness_ref,discrepancy_pct,signed_by)
        VALUES (%s,%s,%s,%s,%s) RETURNING *
        """, (code, witness.job_id, witness.witness_ref, round(difference, 3), actor),
    ).fetchone()
