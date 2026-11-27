"""Shared pytest fixtures.

utils.llm refuses to import without OPENAI_API_KEY, so a dummy value is set
before any project module is imported. No test makes a real LLM call.
"""

import os
import sys
from pathlib import Path

import pytest

os.environ.setdefault("OPENAI_API_KEY", "test-key-not-real")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from storage.claim_store import ClaimStore  # noqa: E402


def make_result(**overrides):
    """A finished workflow state with sensible defaults."""
    result = {
        "raw_claim": "Sample claim text",
        "claimant_name": "Test Claimant",
        "claim_type": "auto",
        "claimed_amount": 10000.0,
        "incident_date": "2026-01-15",
        "docs_valid": True,
        "missing_docs": [],
        "fraud_score": 0.1,
        "fraud_flags": [],
        "damage_estimate": 7500.0,
        "coverage_status": "covered",
        "coverage_reason": "Within policy",
        "risk_level": "low",
        "needs_human_review": False,
        "human_decision": "",
        "decision": "approved",
        "decision_reason": "Claim is covered with low fraud indicators",
        "payout_amount": 7500.0,
    }
    result.update(overrides)
    return result


@pytest.fixture
def store(tmp_path):
    return ClaimStore(str(tmp_path / "claims.db"))
