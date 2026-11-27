"""API request and response schemas."""

from pydantic import BaseModel, Field


class ClaimRequest(BaseModel):
    """Claim processing request body."""

    raw_claim: str


class ClaimResponse(BaseModel):
    """Claim processing response body."""

    claim_id: str
    status: str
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


class ClaimSummary(BaseModel):
    """One row in the claims list."""

    claim_id: str
    status: str
    created_at: str
    updated_at: str
    claimant_name: str
    claim_type: str
    claimed_amount: float
    risk_level: str
    decision: str
    payout_amount: float


class ClaimListResponse(BaseModel):
    """Paged list of claims."""

    items: list[ClaimSummary]
    limit: int
    offset: int


class ReviewEvent(BaseModel):
    """A recorded human review action."""

    reviewer: str
    previous_decision: str
    new_decision: str
    payout_amount: float
    note: str
    created_at: str


class ClaimDetail(ClaimResponse):
    """Full claim record with its review history."""

    raw_claim: str
    created_at: str
    updated_at: str
    human_decision: str = ""
    review_history: list[ReviewEvent] = []


class HumanReviewRequest(BaseModel):
    """Body for submitting a human review decision."""

    reviewer: str = Field(min_length=1)
    decision: str = Field(description="approved, rejected or partial")
    payout_amount: float = Field(ge=0)
    note: str = ""
