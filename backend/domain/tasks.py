"""Dispatch durable eyepiece magnification comparison jobs."""
from core.errors import DomainError
from domain.fit_jobs import calculate


def run(conn, kind, payload):
    if kind != "compare_eyepiece_curves":
        raise DomainError(422, "Unknown metrology task")
    return calculate(conn, payload["pair"])
