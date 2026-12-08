"""Bind two immutable scan exports to a mutual-recognition request."""
from core.errors import DomainError
from domain.grid_evidence import evidence
from domain.pair_compatibility import validate_pair


def request_pair(conn, request, actor):
    lending, receiving = (evidence(conn, code) for code in (request.lending_scan, request.receiving_scan))
    validate_pair(lending, receiving, request.pickup_on)
    return conn.execute(
        """
        INSERT INTO optical_pairs(code,lending_scan,receiving_scan,pickup_on,return_on,submitted_by)
        VALUES (%s,%s,%s,%s,%s,%s) RETURNING *
        """, (request.code, request.lending_scan, request.receiving_scan, request.pickup_on, request.return_on, actor),
    ).fetchone()


def get(conn, code, *, lock=False):
    query = "SELECT * FROM optical_pairs WHERE code=%s"
    if lock:
        query += " FOR UPDATE"
    pair = conn.execute(query, (code,)).fetchone()
    if pair is None:
        raise DomainError(404, "Mutual recognition pair not found")
    return pair
