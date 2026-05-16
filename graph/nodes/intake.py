"""Intake node for extracting structured claim fields."""

import json
from typing import TypedDict

from langchain_core.prompts import ChatPromptTemplate

from graph.state import ClaimState
from utils.llm import llm


class IntakeOutput(TypedDict):
    """Typed output for intake node."""

    claimant_name: str
    claim_type: str
    claimed_amount: float
    incident_date: str


def intake_node(state: ClaimState) -> IntakeOutput:
    """Extract core claim fields from raw claim text."""
    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "Extract insurance claim fields. Reply ONLY with valid JSON. No extra text.",
            ),
            (
                "human",
                "Raw claim: {raw_claim}. Return JSON with claimant_name, claim_type, claimed_amount (float), incident_date.",
            ),
        ]
    )

    try:
        response = llm.invoke(prompt.format_messages(raw_claim=state["raw_claim"]))
        parsed = json.loads(response.content)
        return {
            "claimant_name": str(parsed.get("claimant_name", "")),
            "claim_type": str(parsed.get("claim_type", "other")),
            "claimed_amount": float(parsed.get("claimed_amount", 0.0)),
            "incident_date": str(parsed.get("incident_date", "")),
        }
    except (ValueError, TypeError, json.JSONDecodeError):
        return {
            "claimant_name": "",
            "claim_type": "other",
            "claimed_amount": 0.0,
            "incident_date": "",
        }
