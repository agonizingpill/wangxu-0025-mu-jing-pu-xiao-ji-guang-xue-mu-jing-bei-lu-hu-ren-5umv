"""Authorize recognition and seal a verified interschool teaching kit."""
from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import calibration_certificates, comparison_book, loan_kits
from domain.contracts import KitInput, WitnessInput

router = APIRouter(tags=["倍率证书和校际装箱"])


@router.get("/optical-pairs/{code}")
def docket(code: str, _actor=Depends(allow())):
    with transaction() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        return {"pair": comparison_book.get(conn, code),
                "certificate": calibration_certificates.certificate(conn, code), "kit": loan_kits.kit(conn, code)}


@router.post("/optical-pairs/{code}/certificates", status_code=201)
def certify(code: str, body: WitnessInput, actor=Depends(allow("admin"))):
    with transaction() as conn:
        return calibration_certificates.authorize(conn, code, body, actor["username"])


@router.post("/optical-pairs/{code}/loan-kits", status_code=201)
def pack(code: str, body: KitInput, actor=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return loan_kits.pack(conn, code, body, actor["username"])
