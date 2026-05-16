"""Fraud risk scoring node."""

import json
from typing import TypedDict

from langchain_core.prompts import ChatPromptTemplate

from graph.state import ClaimState
from utils.llm import llm


class FraudDetectorOutput(TypedDict):
    """Typed output for fraud detector node."""

    fraud_score: float
    fraud_flags: list[str]


def fraud_detector_node(state: ClaimState) -> FraudDetectorOutput:
    """Estimate fraud likelihood and flags for a claim."""
    claimed_amount = state["claimed_amount"]

    if claimed_amount > 100000:
        return {"fraud_score": 0.85, "fraud_flags": ["unusually_high_amount"]}

    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "Score insurance fraud risk 0.0-1.0. Reply ONLY with valid JSON.",
            ),
            (
                "human",
                "Claim type: {claim_type}; amount: {claimed_amount}; incident date: {incident_date}. Return JSON with fraud_score and fraud_flags.",
            ),
        ]
    )

    try:
        response = llm.invoke(
            prompt.format_messages(
                claim_type=state["claim_type"],
                claimed_amount=claimed_amount,
                incident_date=state["incident_date"],
            )
        )
        parsed = json.loads(response.content)
        score = float(parsed.get("fraud_score", 0.2))
        score = min(max(score, 0.0), 1.0)
        raw_flags = parsed.get("fraud_flags", [])
        flags = [str(item) for item in raw_flags] if isinstance(raw_flags, list) else []
        return {"fraud_score": score, "fraud_flags": flags}
    except (ValueError, TypeError, json.JSONDecodeError):
        return {"fraud_score": 0.2, "fraud_flags": []}
