"""Queue and calculate two instrument-specific curves for the optical pair."""
from core.jobs import enqueue
from domain.comparison_book import get
from domain.grid_evidence import evidence
from domain.optical_comparison import compare


def submit(conn, code):
    get(conn, code)
    return enqueue(conn, "compare_eyepiece_curves", {"pair": code})


def calculate(conn, code):
    pair = get(conn, code)
    first, second = (evidence(conn, pair[field]) for field in ("lending_scan", "receiving_scan"))
    return {"pair": code, **compare(first, second)}
