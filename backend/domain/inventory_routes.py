"""Expose the school lending inventory and non-biological reference registration."""
from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import inventory
from domain.contracts import EyepieceInput, GridInput, SchoolInput

router = APIRouter(tags=["设备、学校和格栅标准"])


@router.get("/optical-inventory")
def inventory_list(_actor=Depends(allow())):
    with transaction() as conn:
        return {
            "schools": conn.execute("SELECT * FROM schools ORDER BY code LIMIT 100").fetchall(),
            "eyepieces": conn.execute("SELECT * FROM eyepieces ORDER BY code LIMIT 100").fetchall(),
            "slides": conn.execute("SELECT * FROM grid_standards ORDER BY code LIMIT 100").fetchall(),
        }


@router.post("/schools", status_code=201)
def school(body: SchoolInput, _actor=Depends(allow("admin"))):
    with transaction() as conn:
        return inventory.add_school(conn, body)


@router.post("/eyepieces", status_code=201)
def eyepiece(body: EyepieceInput, _actor=Depends(allow("admin"))):
    with transaction() as conn:
        return inventory.add_eyepiece(conn, body)


@router.post("/grid-standards", status_code=201)
def standard(body: GridInput, _actor=Depends(allow("admin"))):
    with transaction() as conn:
        return inventory.add_standard(conn, body)
