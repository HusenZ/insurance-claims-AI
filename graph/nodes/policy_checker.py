"""Policy coverage checking node."""

import json
from typing import TypedDict

from langchain_core.prompts import ChatPromptTemplate

from graph.state import ClaimState
from utils.llm import llm


class PolicyCheckerOutput(TypedDict):
    """Typed output for policy checker node."""

    coverage_status: str
    coverage_reason: str


def policy_checker_node(state: ClaimState) -> PolicyCheckerOutput:
    """Determine claim coverage status and reason."""
    if state["claim_type"] == "other":
        return {
            "coverage_status": "not_covered",
            "coverage_reason": "Claim type not in policy",
        }

    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "Check insurance policy coverage. Reply ONLY with valid JSON.",
            ),
            (
                "human",
                "Claim type: {claim_type}. Damage estimate: {damage_estimate}. Return JSON with coverage_status and coverage_reason.",
            ),
        ]
    )

    try:
        response = llm.invoke(
            prompt.format_messages(
                claim_type=state["claim_type"], damage_estimate=state["damage_estimate"]
            )
        )
        parsed = json.loads(response.content)
        status = str(parsed.get("coverage_status", "partial"))
        reason = str(parsed.get("coverage_reason", "Requires policy verification"))
        return {"coverage_status": status, "coverage_reason": reason}
    except (ValueError, TypeError, json.JSONDecodeError):
        return {
            "coverage_status": "partial",
            "coverage_reason": "Unable to verify full coverage from available data",
        }
