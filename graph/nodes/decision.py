"""Final decision node."""

import json
from typing import TypedDict

from langchain_core.prompts import ChatPromptTemplate

from graph.state import ClaimState
from utils.llm import llm


class DecisionOutput(TypedDict):
    """Typed output for final decision node."""

    decision: str
    decision_reason: str
    payout_amount: float


def decision_node(state: ClaimState) -> DecisionOutput:
    """Produce the final claim decision and payout."""
    if state["fraud_score"] > 0.8:
        return {
            "decision": "rejected",
            "decision_reason": "High fraud risk score",
            "payout_amount": 0.0,
        }

    if state["coverage_status"] == "not_covered":
        return {
            "decision": "rejected",
            "decision_reason": "Claim not covered by policy",
            "payout_amount": 0.0,
        }

    if state["coverage_status"] == "covered" and state["fraud_score"] < 0.3:
        return {
            "decision": "approved",
            "decision_reason": "Claim is covered with low fraud indicators",
            "payout_amount": max(0.0, state["damage_estimate"]),
        }

    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "Make insurance claim decision. Reply ONLY with valid JSON.",
            ),
            (
                "human",
                "Coverage: {coverage_status}; fraud: {fraud_score}; damage: {damage_estimate}; risk: {risk_level}; human: {human_decision}. Return JSON with decision, decision_reason, payout_amount.",
            ),
        ]
    )

    try:
        response = llm.invoke(
            prompt.format_messages(
                coverage_status=state["coverage_status"],
                fraud_score=state["fraud_score"],
                damage_estimate=state["damage_estimate"],
                risk_level=state["risk_level"],
                human_decision=state["human_decision"] or "none",
            )
        )
        parsed = json.loads(response.content)
        return {
            "decision": str(parsed.get("decision", "partial")),
            "decision_reason": str(
                parsed.get("decision_reason", "Requires additional verification")
            ),
            "payout_amount": max(0.0, float(parsed.get("payout_amount", 0.0))),
        }
    except (ValueError, TypeError, json.JSONDecodeError):
        return {
            "decision": "partial",
            "decision_reason": "Automated decision fallback due to parsing failure",
            "payout_amount": round(max(0.0, state["damage_estimate"]) * 0.5, 2),
        }
