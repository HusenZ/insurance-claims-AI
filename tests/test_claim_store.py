"""Tests for the SQLite claim store."""

import pytest

from storage.claim_store import (
    STATUS_DECIDED,
    STATUS_PENDING_DOCUMENTS,
    STATUS_PENDING_REVIEW,
    STATUS_REVIEWED,
    ClaimNotFoundError,
    ClaimStore,
    InvalidReviewError,
    derive_status,
)
from tests.conftest import make_result


@pytest.mark.parametrize(
    "overrides, expected",
    [
        ({}, STATUS_DECIDED),
        ({"docs_valid": False}, STATUS_PENDING_DOCUMENTS),
        ({"needs_human_review": True}, STATUS_PENDING_REVIEW),
        ({"docs_valid": False, "needs_human_review": True}, STATUS_PENDING_DOCUMENTS),
    ],
)
def test_derive_status(overrides, expected):
    assert derive_status(make_result(**overrides)) == expected


def test_save_and_get_round_trip(store):
    saved = store.save_processed("raw text", make_result())
    fetched = store.get(saved["claim_id"])

    assert fetched["claim_id"] == saved["claim_id"]
    assert fetched["raw_claim"] == "raw text"
    assert fetched["status"] == STATUS_DECIDED
    assert fetched["result"]["payout_amount"] == 7500.0


def test_data_survives_reopening_the_database(tmp_path):
    path = str(tmp_path / "claims.db")
    claim_id = ClaimStore(path).save_processed("raw", make_result())["claim_id"]

    assert ClaimStore(path).get(claim_id)["status"] == STATUS_DECIDED


def test_get_unknown_claim_raises(store):
    with pytest.raises(ClaimNotFoundError):
        store.get("does-not-exist")


def test_list_is_newest_first_and_filters_by_status(store):
    first = store.save_processed("a", make_result())
    second = store.save_processed("b", make_result(needs_human_review=True))
    third = store.save_processed("c", make_result())

    ids = [r["claim_id"] for r in store.list()]
    assert ids == [third["claim_id"], second["claim_id"], first["claim_id"]]

    pending = store.list(status=STATUS_PENDING_REVIEW)
    assert [r["claim_id"] for r in pending] == [second["claim_id"]]


def test_list_paging(store):
    for i in range(5):
        store.save_processed(f"claim {i}", make_result())

    assert len(store.list(limit=2)) == 2
    assert len(store.list(limit=2, offset=4)) == 1
    assert store.list(limit=2, offset=10) == []


def test_list_rejects_unknown_status(store):
    with pytest.raises(ValueError):
        store.list(status="bogus")


def _pending(store, **overrides):
    return store.save_processed(
        "raw", make_result(needs_human_review=True, decision="partial", **overrides)
    )["claim_id"]


def test_apply_review_updates_claim_and_records_history(store):
    claim_id = _pending(store)

    record = store.apply_review(claim_id, "adjuster-1", "approved", 6000.0, "Photos check out")

    assert record["status"] == STATUS_REVIEWED
    assert record["result"]["decision"] == "approved"
    assert record["result"]["human_decision"] == "approved"
    assert record["result"]["payout_amount"] == 6000.0
    assert record["result"]["needs_human_review"] is False
    assert store.get(claim_id)["status"] == STATUS_REVIEWED

    history = store.history(claim_id)
    assert len(history) == 1
    assert history[0]["reviewer"] == "adjuster-1"
    assert history[0]["previous_decision"] == "partial"
    assert history[0]["new_decision"] == "approved"
    assert history[0]["note"] == "Photos check out"


def test_review_without_note_gets_default_reason(store):
    claim_id = _pending(store)
    record = store.apply_review(claim_id, "adjuster-1", "partial", 100.0)
    assert record["result"]["decision_reason"] == "Human review by adjuster-1"


def test_cannot_review_a_claim_twice(store):
    claim_id = _pending(store)
    store.apply_review(claim_id, "adjuster-1", "rejected", 0.0)

    with pytest.raises(InvalidReviewError):
        store.apply_review(claim_id, "adjuster-2", "approved", 100.0)
    assert len(store.history(claim_id)) == 1


@pytest.mark.parametrize(
    "overrides",
    [{}, {"docs_valid": False}],
)
def test_cannot_review_claims_not_waiting_for_review(store, overrides):
    claim_id = store.save_processed("raw", make_result(**overrides))["claim_id"]
    with pytest.raises(InvalidReviewError):
        store.apply_review(claim_id, "adjuster-1", "approved", 100.0)


@pytest.mark.parametrize(
    "reviewer, decision, payout, message",
    [
        ("  ", "approved", 100.0, "Reviewer"),
        ("adjuster-1", "maybe", 100.0, "Decision"),
        ("adjuster-1", "approved", -1.0, "negative"),
        ("adjuster-1", "rejected", 50.0, "rejected"),
        ("adjuster-1", "approved", 10000.01, "exceeds"),
    ],
)
def test_invalid_reviews_are_refused(store, reviewer, decision, payout, message):
    claim_id = _pending(store)

    with pytest.raises(InvalidReviewError, match=message):
        store.apply_review(claim_id, reviewer, decision, payout)

    assert store.get(claim_id)["status"] == STATUS_PENDING_REVIEW
    assert store.history(claim_id) == []


def test_review_unknown_claim_raises(store):
    with pytest.raises(ClaimNotFoundError):
        store.apply_review("nope", "adjuster-1", "approved", 1.0)
