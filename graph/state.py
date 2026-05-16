"""Claim workflow state definition."""

from typing import TypedDict


class ClaimState(TypedDict):
    """State container for insurance claim processing."""

    raw_claim: str
    claimant_name: str
    claim_type: str
    claimed_amount: float
    incident_date: str
    docs_valid: bool
    missing_docs: list[str]
    fraud_score: float
    fraud_flags: list[str]
    damage_estimate: float
    coverage_status: str
    coverage_reason: str
    risk_level: str
    needs_human_review: bool
    human_decision: str
    decision: str
    decision_reason: str
    payout_amount: float
