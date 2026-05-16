"""API request and response schemas."""

from pydantic import BaseModel


class ClaimRequest(BaseModel):
    """Claim processing request body."""

    raw_claim: str


class ClaimResponse(BaseModel):
    """Claim processing response body."""

    claimant_name: str
    claim_type: str
    claimed_amount: float
    docs_valid: bool
    missing_docs: list[str]
    fraud_score: float
    fraud_flags: list[str]
    damage_estimate: float
    coverage_status: str
    risk_level: str
    needs_human_review: bool
    decision: str
    decision_reason: str
    payout_amount: float
