"""Batch recheck campaign launched from the original pair dockets."""
from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import batch_review
from domain.contracts import BatchReviewInput

router = APIRouter(tags=["成批复核"])


@router.post("/batch-reviews", status_code=201)
def review(body: BatchReviewInput, actor=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        result, reused = batch_review.run_review(conn, body, actor["username"])
    return {"reused": reused, **result}


@router.get("/batch-reviews/{code}")
def get_review(code: str, _actor=Depends(allow())):
    with transaction() as conn:
        return batch_review.stored_review(conn, code)
