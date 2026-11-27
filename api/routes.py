"""API routes for insurance claim workflows."""

import os
from functools import lru_cache
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from api.schemas import (
    ClaimDetail,
    ClaimListResponse,
    ClaimRequest,
    ClaimResponse,
    ClaimSummary,
    HumanReviewRequest,
)
from graph.state import ClaimState
from graph.workflow import app_graph
from storage.claim_store import (
    VALID_STATUSES,
    ClaimNotFoundError,
    ClaimStore,
    InvalidReviewError,
)

router = APIRouter(prefix="/claims", tags=["claims"])


@lru_cache(maxsize=1)
def get_store() -> ClaimStore:
    """Return the shared claim store (overridden in tests)."""
    return ClaimStore(os.getenv("CLAIMS_DB_PATH", "claims.db"))


def _initial_state(raw_claim: str) -> ClaimState:
    return {
        "raw_claim": raw_claim,
        "claimant_name": "",
        "claim_type": "",
        "claimed_amount": 0.0,
        "incident_date": "",
        "docs_valid": False,
        "missing_docs": [],
        "fraud_score": 0.0,
        "fraud_flags": [],
        "damage_estimate": 0.0,
        "coverage_status": "",
        "coverage_reason": "",
        "risk_level": "low",
        "needs_human_review": False,
        "human_decision": "",
        "decision": "",
        "decision_reason": "",
        "payout_amount": 0.0,
    }


def _to_response(record: dict[str, Any]) -> ClaimResponse:
    return ClaimResponse(
        claim_id=record["claim_id"], status=record["status"], **record["result"]
    )


def _to_summary(record: dict[str, Any]) -> ClaimSummary:
    result = record["result"]
    return ClaimSummary(
        claim_id=record["claim_id"],
        status=record["status"],
        created_at=record["created_at"],
        updated_at=record["updated_at"],
        claimant_name=result.get("claimant_name", ""),
        claim_type=result.get("claim_type", ""),
        claimed_amount=result.get("claimed_amount", 0.0),
        risk_level=result.get("risk_level", ""),
        decision=result.get("decision", ""),
        payout_amount=result.get("payout_amount", 0.0),
    )


@router.post("/process", response_model=ClaimResponse)
async def process_claim(
    request: ClaimRequest, store: ClaimStore = Depends(get_store)
) -> ClaimResponse:
    """Run the full claim workflow, store the result and return it."""
    try:
        result = await app_graph.ainvoke(_initial_state(request.raw_claim))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    record = store.save_processed(request.raw_claim, dict(result))
    return _to_response(record)


@router.get("", response_model=ClaimListResponse)
async def list_claims(
    status: Optional[str] = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    store: ClaimStore = Depends(get_store),
) -> ClaimListResponse:
    """List stored claims, newest first, optionally filtered by status."""
    if status is not None and status not in VALID_STATUSES:
        raise HTTPException(
            status_code=422,
            detail=f"status must be one of {sorted(VALID_STATUSES)}",
        )
    records = store.list(status=status, limit=limit, offset=offset)
    return ClaimListResponse(
        items=[_to_summary(r) for r in records], limit=limit, offset=offset
    )


@router.get("/{claim_id}", response_model=ClaimDetail)
async def get_claim(claim_id: str, store: ClaimStore = Depends(get_store)) -> ClaimDetail:
    """Return one claim with its full result and review history."""
    try:
        record = store.get(claim_id)
    except ClaimNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Claim not found") from exc

    fields = {
        **record["result"],
        "claim_id": record["claim_id"],
        "status": record["status"],
        "raw_claim": record["raw_claim"],
        "created_at": record["created_at"],
        "updated_at": record["updated_at"],
        "review_history": store.history(claim_id),
    }
    return ClaimDetail(**fields)


@router.post("/{claim_id}/review", response_model=ClaimResponse)
async def submit_human_decision(
    claim_id: str,
    review: HumanReviewRequest,
    store: ClaimStore = Depends(get_store),
) -> ClaimResponse:
    """Record a human reviewer's decision on a claim flagged for review."""
    try:
        record = store.apply_review(
            claim_id,
            reviewer=review.reviewer,
            decision=review.decision,
            payout_amount=review.payout_amount,
            note=review.note,
        )
    except ClaimNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Claim not found") from exc
    except InvalidReviewError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    return _to_response(record)
