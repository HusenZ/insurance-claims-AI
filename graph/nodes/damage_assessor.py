"""Damage estimation node."""

import json
from typing import TypedDict

from langchain_core.prompts import ChatPromptTemplate

from graph.state import ClaimState
from utils.llm import llm


class DamageAssessorOutput(TypedDict):
    """Typed output for damage assessor node."""

    damage_estimate: float


def damage_assessor_node(state: ClaimState) -> DamageAssessorOutput:
    """Estimate likely payout based on claim type and amount."""
    claimed_amount = state["claimed_amount"]
    default_estimate = claimed_amount * 0.75

    if state["claim_type"] != "property" and claimed_amount <= 20000:
        return {"damage_estimate": round(default_estimate, 2)}

    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "Estimate insurance claim payout. Reply ONLY with valid JSON.",
            ),
            (
                "human",
                "Claim type: {claim_type}. Claimed amount: {claimed_amount}. Return JSON: damage_estimate (float).",
            ),
        ]
    )

    try:
        response = llm.invoke(
            prompt.format_messages(
                claim_type=state["claim_type"], claimed_amount=claimed_amount
            )
        )
        parsed = json.loads(response.content)
        estimate = float(parsed.get("damage_estimate", default_estimate))
        return {"damage_estimate": max(0.0, estimate)}
    except (ValueError, TypeError, json.JSONDecodeError):
        return {"damage_estimate": round(default_estimate, 2)}
