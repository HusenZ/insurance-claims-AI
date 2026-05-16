"""API routes for insurance claim workflows."""

from fastapi import APIRouter, HTTPException

from api.schemas import ClaimRequest, ClaimResponse
from graph.state import ClaimState
from graph.workflow import app_graph

router = APIRouter(prefix="/claims", tags=["claims"])


@router.post("/process", response_model=ClaimResponse)
async def process_claim(request: ClaimRequest) -> ClaimResponse:
    """Run the full claim workflow and return structured results."""
    initial_state: ClaimState = {
        "raw_claim": request.raw_claim,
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

    try:
        result = await app_graph.ainvoke(initial_state)
        return ClaimResponse(**result)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/human-review/{claim_id}")
async def submit_human_decision(claim_id: str, decision: str) -> dict[str, str]:
    """Record a placeholder human review decision for a claim."""
    return {"message": f"Decision '{decision}' recorded for claim {claim_id}"}
