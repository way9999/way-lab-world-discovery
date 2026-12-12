"""Synthetic feedback eligibility: byte receipts are not current authorization."""
from __future__ import annotations

from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "feedback_gate.json"


def put(db: sqlite3.Connection, record: dict) -> None:
    db.execute("CREATE TABLE IF NOT EXISTS feedback (owner TEXT, release_at INTEGER, download INTEGER, annotation TEXT)")
    db.execute("DELETE FROM feedback")
    db.execute("INSERT INTO feedback VALUES (?,?,?,?)",
               (record["owner"], record["release_at"], record["download"], record["annotation"]))


def live(db: sqlite3.Connection, requester: str, now: int) -> str | None:
    row = db.execute("SELECT annotation FROM feedback WHERE owner=? AND release_at<=? AND download=1 AND annotation IS NOT NULL",
                     (requester, now)).fetchone()
    return None if row is None else row[0]


def receipt(db: sqlite3.Connection, requester: str, now: int) -> dict:
    text = live(db, requester, now)
    return {"owner": requester, "text": text,
            "sha256": None if text is None else hashlib.sha256(text.encode("utf-8")).hexdigest()}


def snapshot_fetch(saved: dict, requester: str) -> str | None:
    return saved["text"] if saved["owner"] == requester else None


def gated_fetch(db: sqlite3.Connection, saved: dict, requester: str, now: int) -> str | None:
    current = live(db, requester, now)
    if current is None:
        return None
    cached = snapshot_fetch(saved, requester)
    return cached if cached == current else current


def evaluate(fixture: dict) -> dict:
    cases, transitions = [], []
    for case in fixture["cases"]:
        with closing(sqlite3.connect(":memory:")) as db:
            put(db, case["record"])
            owner, now = case["requester"], case["now"]
            saved = receipt(db, owner, now)
            actual = {"baseline": live(db, owner, now),
                      "snapshot": snapshot_fetch(saved, owner),
                      "gated": gated_fetch(db, saved, owner, now)}
            cases.append({"id": case["id"], "expected": case["expected"], "actual": actual,
                          "matches": all(value == case["expected"] for value in actual.values())})
    for case in fixture["transitions"]:
        with closing(sqlite3.connect(":memory:")) as db:
            owner, now = case["requester"], case["now"]
            put(db, case["before"])
            saved = receipt(db, owner, now)
            initial = live(db, owner, now)
            put(db, case["after"])
            actual = {"baseline": live(db, owner, now),
                      "snapshot": snapshot_fetch(saved, owner),
                      "gated": gated_fetch(db, saved, owner, now)}
            intact = (saved["text"] is not None and saved["sha256"] ==
                      hashlib.sha256(saved["text"].encode("utf-8")).hexdigest())
            transitions.append({"id": case["id"], "initial": initial,
                                "expected_before": case["expected_before"],
                                "expected_after": case["expected_after"],
                                "expected_snapshot_after": case["expected_snapshot_after"],
                                "actual": actual, "receipt_hash_matches": intact,
                                "checks": {"initial": initial == case["expected_before"],
                                           "baseline": actual["baseline"] == case["expected_after"],
                                           "gated": actual["gated"] == case["expected_after"],
                                           "snapshot_prediction": actual["snapshot"] == case["expected_snapshot_after"]}})
    indexed = {row["id"]: row for row in transitions}
    revoked = [indexed[name] for name in ("release-revoked", "download-revoked")]
    activated = indexed["release-activated"]
    checks = {"static_manual_oracles": all(row["matches"] for row in cases),
              "transition_manual_oracles": all(all(row["checks"].values()) for row in transitions),
              "revocation_disclosures": all(row["expected_after"] is None and
                                             row["actual"]["snapshot"] is not None for row in revoked),
              "stale_bytes_still_hash_correct": all(row["receipt_hash_matches"] for row in revoked),
              "activation_missed": activated["actual"]["snapshot"] is None and
                                   activated["expected_after"] is not None}
    return {"probe": "PROBE-FEEDBACK-GATE-19", "synthetic": True,
            "baseline": "ordinary parameterized SQLite current owner/release/download gate",
            "cases": cases, "transitions": transitions, "checks": checks,
            "decision": "reject_snapshot_as_live_feedback_authorization" if all(checks.values()) else "no_signal",
            "claim_ceiling": "Synthetic subsequent-fetch policy only, not revocation of already downloaded bytes, upstream reproduction, demand, UI or breakthrough."}


def falsify() -> dict:
    raw = FIXTURE.read_bytes()
    result = evaluate(json.loads(raw))
    result["fixture_sha256"] = hashlib.sha256(raw).hexdigest()
    result["sqlite_version"] = sqlite3.sqlite_version
    return result
