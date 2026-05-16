"""Document validation node."""

import json
from typing import TypedDict

from langchain_core.prompts import ChatPromptTemplate

from graph.state import ClaimState
from utils.llm import llm


class DocumentValidatorOutput(TypedDict):
    """Typed output for document validation node."""

    docs_valid: bool
    missing_docs: list[str]


def document_validator_node(state: ClaimState) -> DocumentValidatorOutput:
    """Validate expected claim documents using heuristic and LLM checks."""
    claimed_amount = state["claimed_amount"]

    if claimed_amount < 5000:
        return {"docs_valid": True, "missing_docs": []}

    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", "You are a document checker. Reply ONLY with valid JSON."),
            (
                "human",
                "Claim type: {claim_type}. Claimed amount: {claimed_amount}. Return JSON: docs_valid (bool), missing_docs (list of strings).",
            ),
        ]
    )

    missing_docs: list[str] = []
    docs_valid = True

    try:
        response = llm.invoke(
            prompt.format_messages(
                claim_type=state["claim_type"], claimed_amount=claimed_amount
            )
        )
        parsed = json.loads(response.content)
        docs_valid = bool(parsed.get("docs_valid", True))
        raw_missing = parsed.get("missing_docs", [])
        if isinstance(raw_missing, list):
            missing_docs = [str(item) for item in raw_missing]
    except (ValueError, TypeError, json.JSONDecodeError):
        docs_valid = False
        missing_docs = ["standard_documents_unclear"]

    if claimed_amount > 50000 and "independent_assessment" not in missing_docs:
        missing_docs.append("independent_assessment")

    docs_valid = docs_valid and len(missing_docs) == 0
    return {"docs_valid": docs_valid, "missing_docs": missing_docs}
