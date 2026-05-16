"""Supervisor node for risk routing."""

from typing import TypedDict

from graph.state import ClaimState


class SupervisorOutput(TypedDict):
    """Typed output for supervisor node."""

    risk_level: str
    needs_human_review: bool


def supervisor_node(state: ClaimState) -> SupervisorOutput:
    """Compute risk level and whether human review is required."""
    if (
        state["fraud_score"] > 0.7
        or state["damage_estimate"] > 75000
        or state["coverage_status"] == "not_covered"
    ):
        return {"risk_level": "high", "needs_human_review": True}

    if state["fraud_score"] > 0.4 or state["damage_estimate"] > 30000:
        return {"risk_level": "medium", "needs_human_review": False}

    return {"risk_level": "low", "needs_human_review": False}
