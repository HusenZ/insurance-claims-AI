"""Tests for the rule-based (non-LLM) branches of the workflow nodes."""

import pytest

from graph.nodes.damage_assessor import damage_assessor_node
from graph.nodes.decision import decision_node
from graph.nodes.document_validator import document_validator_node
from graph.nodes.fraud_detector import fraud_detector_node
from graph.nodes.policy_checker import policy_checker_node
from graph.nodes.supervisor import supervisor_node
from tests.conftest import make_result


@pytest.mark.parametrize(
    "overrides, risk, review",
    [
        ({"fraud_score": 0.75}, "high", True),
        ({"damage_estimate": 80000}, "high", True),
        ({"coverage_status": "not_covered"}, "high", True),
        ({"fraud_score": 0.5}, "medium", False),
        ({"damage_estimate": 40000}, "medium", False),
        ({}, "low", False),
    ],
)
def test_supervisor_routing(overrides, risk, review):
    out = supervisor_node(make_result(**overrides))
    assert out == {"risk_level": risk, "needs_human_review": review}


def test_decision_rejects_high_fraud():
    out = decision_node(make_result(fraud_score=0.9))
    assert out["decision"] == "rejected"
    assert out["payout_amount"] == 0.0


def test_decision_rejects_not_covered():
    out = decision_node(make_result(coverage_status="not_covered"))
    assert out["decision"] == "rejected"


def test_decision_approves_covered_low_fraud():
    out = decision_node(make_result(damage_estimate=4200.0))
    assert out == {
        "decision": "approved",
        "decision_reason": "Claim is covered with low fraud indicators",
        "payout_amount": 4200.0,
    }


def test_document_validator_skips_small_claims():
    assert document_validator_node(make_result(claimed_amount=4999)) == {
        "docs_valid": True,
        "missing_docs": [],
    }


def test_fraud_detector_flags_very_large_claims():
    out = fraud_detector_node(make_result(claimed_amount=150000))
    assert out == {"fraud_score": 0.85, "fraud_flags": ["unusually_high_amount"]}


def test_damage_assessor_default_estimate_for_small_non_property():
    out = damage_assessor_node(make_result(claim_type="auto", claimed_amount=10000))
    assert out == {"damage_estimate": 7500.0}


def test_policy_checker_rejects_other_type():
    out = policy_checker_node(make_result(claim_type="other"))
    assert out["coverage_status"] == "not_covered"
