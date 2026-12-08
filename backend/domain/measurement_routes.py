"""Import radius measurements and open a pair-wise magnification comparison."""
from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import comparison_book, fit_jobs, grid_evidence
from domain.contracts import PairInput, ScanInput

router = APIRouter(tags=["格栅读数与互认曲线"])


@router.post("/grid-scans", status_code=201)
def scan(body: ScanInput, actor=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return grid_evidence.record_scan(conn, body, actor["username"])


@router.get("/grid-scans/{code}")
def evidence(code: str, _actor=Depends(allow())):
    with transaction() as conn:
        return grid_evidence.evidence(conn, code)


@router.post("/optical-pairs", status_code=201)
def pair(body: PairInput, actor=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return comparison_book.request_pair(conn, body, actor["username"])


@router.post("/optical-pairs/{code}/curve-jobs", status_code=202)
def schedule(code: str, _actor=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return fit_jobs.submit(conn, code)
