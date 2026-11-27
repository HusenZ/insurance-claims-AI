"""SQLite-backed storage for processed claims and human review events."""

from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Iterator

STATUS_PENDING_DOCUMENTS = "pending_documents"
STATUS_PENDING_REVIEW = "pending_review"
STATUS_DECIDED = "decided"
STATUS_REVIEWED = "reviewed"

VALID_STATUSES = {
    STATUS_PENDING_DOCUMENTS,
    STATUS_PENDING_REVIEW,
    STATUS_DECIDED,
    STATUS_REVIEWED,
}

VALID_REVIEW_DECISIONS = {"approved", "rejected", "partial"}

_SCHEMA = """
CREATE TABLE IF NOT EXISTS claims (
    id          TEXT PRIMARY KEY,
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL,
    raw_claim   TEXT NOT NULL,
    status      TEXT NOT NULL,
    result_json TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_claims_status ON claims (status);

CREATE TABLE IF NOT EXISTS review_events (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    claim_id          TEXT NOT NULL REFERENCES claims (id),
    reviewer          TEXT NOT NULL,
    previous_decision TEXT NOT NULL,
    new_decision      TEXT NOT NULL,
    payout_amount     REAL NOT NULL,
    note              TEXT NOT NULL,
    created_at        TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_review_events_claim ON review_events (claim_id);
"""


class ClaimNotFoundError(LookupError):
    """Raised when a claim id does not exist in the store."""


class InvalidReviewError(ValueError):
    """Raised when a human review cannot be applied to a claim."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def derive_status(result: dict[str, Any]) -> str:
    """Work out a claim's queue status from the workflow result."""
    if not result.get("docs_valid", False):
        return STATUS_PENDING_DOCUMENTS
    if result.get("needs_human_review", False):
        return STATUS_PENDING_REVIEW
    return STATUS_DECIDED


class ClaimStore:
    """Stores workflow results so claims can be fetched, listed and reviewed."""

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        with self._connect() as conn:
            conn.executescript(_SCHEMA)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    @staticmethod
    def _row_to_record(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "claim_id": row["id"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "raw_claim": row["raw_claim"],
            "status": row["status"],
            "result": json.loads(row["result_json"]),
        }

    def save_processed(self, raw_claim: str, result: dict[str, Any]) -> dict[str, Any]:
        """Persist a finished workflow run and return the stored record."""
        claim_id = uuid.uuid4().hex
        timestamp = _now()
        status = derive_status(result)
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO claims (id, created_at, updated_at, raw_claim, status, result_json)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (claim_id, timestamp, timestamp, raw_claim, status, json.dumps(result)),
            )
        return {
            "claim_id": claim_id,
            "created_at": timestamp,
            "updated_at": timestamp,
            "raw_claim": raw_claim,
            "status": status,
            "result": result,
        }

    def get(self, claim_id: str) -> dict[str, Any]:
        """Return one claim record, or raise ClaimNotFoundError."""
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM claims WHERE id = ?", (claim_id,)).fetchone()
        if row is None:
            raise ClaimNotFoundError(claim_id)
        return self._row_to_record(row)

    def list(
        self, status: str | None = None, limit: int = 20, offset: int = 0
    ) -> list[dict[str, Any]]:
        """List claims newest first, optionally filtered by status."""
        if status is not None and status not in VALID_STATUSES:
            raise ValueError(f"Unknown status '{status}'")
        query = "SELECT * FROM claims"
        params: list[Any] = []
        if status is not None:
            query += " WHERE status = ?"
            params.append(status)
        query += " ORDER BY created_at DESC, rowid DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])
        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [self._row_to_record(row) for row in rows]

    def history(self, claim_id: str) -> list[dict[str, Any]]:
        """Return the review events for a claim, oldest first."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT reviewer, previous_decision, new_decision, payout_amount, note, created_at"
                " FROM review_events WHERE claim_id = ? ORDER BY id",
                (claim_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def apply_review(
        self,
        claim_id: str,
        reviewer: str,
        decision: str,
        payout_amount: float,
        note: str = "",
    ) -> dict[str, Any]:
        """Record a human decision on a claim that is waiting for review."""
        reviewer = reviewer.strip()
        if not reviewer:
            raise InvalidReviewError("Reviewer is required")
        if decision not in VALID_REVIEW_DECISIONS:
            raise InvalidReviewError(
                f"Decision must be one of {sorted(VALID_REVIEW_DECISIONS)}"
            )
        if payout_amount < 0:
            raise InvalidReviewError("Payout amount cannot be negative")
        if decision == "rejected" and payout_amount != 0:
            raise InvalidReviewError("A rejected claim must have a payout of 0")

        record = self.get(claim_id)
        if record["status"] != STATUS_PENDING_REVIEW:
            raise InvalidReviewError(
                f"Claim is '{record['status']}', only '{STATUS_PENDING_REVIEW}' claims can be reviewed"
            )

        result = dict(record["result"])
        claimed = float(result.get("claimed_amount", 0.0))
        if payout_amount > claimed:
            raise InvalidReviewError(
                f"Payout {payout_amount} exceeds claimed amount {claimed}"
            )

        previous_decision = str(result.get("decision", ""))
        result["human_decision"] = decision
        result["decision"] = decision
        result["decision_reason"] = note or f"Human review by {reviewer}"
        result["payout_amount"] = payout_amount
        result["needs_human_review"] = False

        timestamp = _now()
        with self._connect() as conn:
            conn.execute(
                "UPDATE claims SET status = ?, result_json = ?, updated_at = ? WHERE id = ?",
                (STATUS_REVIEWED, json.dumps(result), timestamp, claim_id),
            )
            conn.execute(
                "INSERT INTO review_events (claim_id, reviewer, previous_decision, new_decision,"
                " payout_amount, note, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (claim_id, reviewer, previous_decision, decision, payout_amount, note, timestamp),
            )

        record.update(status=STATUS_REVIEWED, result=result, updated_at=timestamp)
        return record
