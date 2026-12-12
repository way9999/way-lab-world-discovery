"""Bounded causal-freshness falsifier; not a distributed merge or sync API."""
from __future__ import annotations

from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "causal_edit.json"
METHODS = ("sqlite", "receipt", "hash", "row_version")


def validate(initial, writes, reads, patch):
    def values(obj):
        return (isinstance(obj, dict) and bool(obj)
                and all(isinstance(k, str) and k and (v is None or isinstance(v, str))
                        for k, v in obj.items()))
    if not values(initial):
        raise ValueError("nonempty text/null fields required")
    if (not isinstance(reads, list) or not reads
            or any(not isinstance(k, str) or k not in initial for k in reads)
            or len(set(reads)) != len(reads)):
        raise ValueError("unique existing read fields required")
    if not values(patch) or not patch.keys() <= set(reads):
        raise ValueError("edit fields must be declared reads")
    if (not isinstance(writes, list)
            or any(not values(w) or not w.keys() <= initial.keys() for w in writes)):
        raise ValueError("writes must use existing text/null fields")


def read(db):
    return {name: {"value": value, "revision": revision}
            for name, value, revision in db.execute("SELECT name,value,revision FROM fields ORDER BY name")}


def content_token(state, reads):
    raw = json.dumps({k: state[k]["value"] for k in reads}, sort_keys=True,
                     ensure_ascii=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def trial(path, case, method):
    initial, writes, reads, patch = (case[k] for k in ("initial", "writes", "reads", "patch"))
    validate(initial, writes, reads, patch)
    if method not in METHODS:
        raise ValueError("unknown mechanism")
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("CREATE TABLE fields(name TEXT PRIMARY KEY,value TEXT,revision INTEGER NOT NULL)")
        db.executemany("INSERT INTO fields VALUES (?,?,0)", sorted(initial.items()))
        captured = read(db)
    # Real committed receiver events, including no-value-change writes.
    for event in writes:
        with closing(sqlite3.connect(path)) as db, db:
            db.executemany("UPDATE fields SET value=?,revision=revision+1 WHERE name=?",
                           [(v, k) for k, v in event.items()])
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        before = read(db)
        if method == "sqlite":
            db.execute("CREATE TEMP TABLE expected(name TEXT PRIMARY KEY,revision INTEGER)")
            db.executemany("INSERT INTO expected VALUES (?,?)", [(k, captured[k]["revision"]) for k in reads])
            # The write lock covers both predicate evaluation and every edited field.
            accepted = bool(db.execute("""SELECT NOT EXISTS (
                SELECT 1 FROM expected e LEFT JOIN fields f ON f.name=e.name
                WHERE f.name IS NULL OR f.revision != e.revision)""").fetchone()[0])
        elif method == "receipt":
            accepted = all(before[k]["revision"] == captured[k]["revision"] for k in reads)
        elif method == "hash":
            accepted = content_token(before, reads) == content_token(captured, reads)
        else:
            accepted = sum(r["revision"] for r in before.values()) == sum(r["revision"] for r in captured.values())
        if accepted:
            db.executemany("UPDATE fields SET value=?,revision=revision+1 WHERE name=?",
                           [(v, k) for k, v in patch.items()])
    with closing(sqlite3.connect(path)) as db:
        after = read(db)
    return {"accepted": accepted, "before": before, "after": after,
            "content_unchanged": content_token(before, reads) == content_token(captured, reads)}


def invalid_cases():
    return [
        ("empty-read", {"a": "x"}, [], [], {"a": "y"}),
        ("duplicate-read", {"a": "x"}, [], ["a", "a"], {"a": "y"}),
        ("unknown-read", {"a": "x"}, [], ["b"], {"b": "y"}),
        ("undeclared-edit", {"a": "x", "b": "z"}, [], ["a"], {"b": "y"}),
        ("empty-edit", {"a": "x"}, [], ["a"], {}),
        ("unknown-write", {"a": "x"}, [{"b": "y"}], ["a"], {"a": "y"}),
        ("boolean-value", {"a": True}, [], ["a"], {"a": "y"}),
        ("numeric-edit", {"a": "x"}, [], ["a"], {"a": 1}),
    ]


def evaluate(fixture):
    cases = []
    persistence = True
    with tempfile.TemporaryDirectory(prefix="causal-edit-") as tmp:
        for index, case in enumerate(fixture["cases"]):
            actual = {}
            matches = {}
            for method in METHODS:
                row = trial(Path(tmp) / f"{index}-{method}.sqlite", case, method)
                actual[method] = row
                accept = case["expected_accept"][method]
                expected = case["expected_edited"] if accept else case["expected_current"]
                matches[method] = (row["accepted"] == accept
                                   and {k: r["value"] for k, r in row["before"].items()} == case["expected_current"]
                                   and {k: r["value"] for k, r in row["after"].items()} == expected)
                persistence &= all(
                    r == {"value": case["patch"][k], "revision": row["before"][k]["revision"] + 1}
                    if row["accepted"] and k in case["patch"] else r == row["before"][k]
                    for k, r in row["after"].items())
            cases.append({"id": case["id"], "expected_accept": case["expected_accept"],
                          "actual": actual, "matches": matches})
        rejected = []
        for name, initial, writes, reads, patch in invalid_cases():
            path = Path(tmp) / (name + ".sqlite")
            try:
                trial(path, dict(initial=initial, writes=writes, reads=reads, patch=patch), "sqlite")
            except ValueError:
                if not path.exists():
                    rejected.append(name)
    by_id = {c["id"]: c["actual"] for c in cases}
    stale = [by_id.get(name, {}) for name in ("aba", "same-value")]
    checks = {
        "manual_oracles": bool(cases) and all(all(c["matches"].values()) for c in cases),
        "committed_reopen_state": persistence,
        "invalid_before_mutation": len(rejected) == len(invalid_cases()),
        "hash_accepts_stale_history": all(
            r.get("hash", {}).get("accepted") is True and r["hash"]["content_unchanged"]
            and r["sqlite"]["accepted"] is False and r["receipt"]["accepted"] is False for r in stale),
        "row_version_rejects_disjoint": (by_id.get("disjoint", {}).get("sqlite", {}).get("accepted") is True
                                        and by_id["disjoint"]["receipt"]["accepted"] is True
                                        and by_id["disjoint"]["row_version"]["accepted"] is False),
    }
    return {"probe": "PROBE-CAUSAL-EDIT-25", "synthetic": True, "cases": cases,
            "checks": checks, "rejected": rejected,
            "decision": "reject_content_hash_as_causal_version" if all(checks.values()) else "no_signal",
            "claim_ceiling": "Declared read-set policy, sequential SQLite commits/reopen only; no distributed merge, upstream reproduction, demand or breakthrough. Ordinary SQL suffices; no new wrapper."}


def falsify():
    raw = FIXTURE.read_bytes()
    result = evaluate(json.loads(raw))
    result["fixture_sha256"] = hashlib.sha256(raw).hexdigest()
    return result
