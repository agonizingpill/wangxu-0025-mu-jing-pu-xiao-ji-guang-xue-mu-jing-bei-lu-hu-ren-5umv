"""Mount optical stock, multi-radius measurements and loan handoff APIs."""
from fastapi import APIRouter

from domain import handoff_routes, inventory_routes, measurement_routes

router = APIRouter()
for module in (inventory_routes, measurement_routes, handoff_routes):
    router.include_router(module.router)
