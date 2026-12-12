"""Bounded synthetic retry-summary falsifier, not a test runner or crash reproducer."""
from __future__ import annotations

from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "retry_evidence.json"
METHODS = ("sqlite", "receipt", "last_only")


def validate(plans, attempts):
    budgets = {}
    for plan in plans:
        key, budget = plan["id"], plan["budget"]
        if not isinstance(key, str) or not key or key in budgets or type(budget) is not int or budget < 1:
            raise ValueError("invalid plan")
        budgets[key] = budget
    seen, passed = set(), {}
    for row in attempts:
        key, ordinal, outcome = row["id"], row["ordinal"], row["outcome"]
        if (key not in budgets or type(ordinal) is not int or not 1 <= ordinal <= budgets[key]
                or not isinstance(outcome, str) or outcome not in ("pass", "fail", "crash")
                or (key, ordinal) in seen):
            raise ValueError("invalid attempt")
        seen.add((key, ordinal))
        if outcome == "pass":
            passed[key] = min(passed.get(key, ordinal), ordinal)
    if any(key in passed and ordinal > passed[key] for key, ordinal in seen):
        raise ValueError("attempt after terminal pass")
    return budgets


def summarize(plans, attempts, method):
    budgets = validate(plans, attempts)
    if method not in METHODS:
        raise ValueError("unknown method")
    groups = {key: [] for key in budgets}
    for row in attempts:
        groups[row["id"]].append(row)
    sql = {}
    if method == "sqlite":
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute("CREATE TABLE attempt(id TEXT, ordinal INTEGER, outcome TEXT)")
            db.executemany("INSERT INTO attempt VALUES (?,?,?)",
                           ((r["id"], r["ordinal"], r["outcome"]) for r in attempts))
            sql = {key: (count, maximum, passes) for key, count, maximum, passes in db.execute(
                "SELECT id,COUNT(*),MAX(ordinal),SUM(outcome='pass') FROM attempt GROUP BY id")}
    result = []
    for key in sorted(budgets):
        rows = sorted(groups[key], key=lambda row: row["ordinal"])
        outcomes = [row["outcome"] for row in rows]
        count = len(rows)
        if method == "last_only":
            state = "clean" if outcomes and outcomes[-1] == "pass" else "failed" if outcomes else "incomplete"
        else:
            if method == "sqlite":
                n, maximum, passes = sql.get(key, (0, 0, 0))
                contiguous = n == maximum
                terminal = passes == 1
                exhausted = maximum == budgets[key]
            else:
                contiguous = all(row["ordinal"] == i for i, row in enumerate(rows, 1))
                terminal = bool(outcomes) and outcomes[-1] == "pass"
                exhausted = count == budgets[key]
            if not count or not contiguous or not (terminal or exhausted):
                state = "incomplete"
            elif terminal:
                state = "clean" if count == 1 else "recovered"
            else:
                state = "failed"
        result.append(dict(id=key, state=state, outcomes=outcomes, observed=count))
    return result


def invalid_cases():
    plan = [{"id": "a", "budget": 2}]
    row = {"id": "a", "ordinal": 1, "outcome": "fail"}
    return [
        ("duplicate-plan", plan + plan, []),
        ("boolean-budget", [{"id": "a", "budget": True}], []),
        ("zero-budget", [{"id": "a", "budget": 0}], []),
        ("duplicate-attempt", plan, [row, row]),
        ("unknown-test", plan, [{**row, "id": "b"}]),
        ("boolean-ordinal", plan, [{**row, "ordinal": True}]),
        ("zero-ordinal", plan, [{**row, "ordinal": 0}]),
        ("over-budget", plan, [{**row, "ordinal": 3}]),
        ("unknown-outcome", plan, [{**row, "outcome": "timeout"}]),
        ("post-pass", plan, [{**row, "outcome": "pass"}, {**row, "ordinal": 2}]),
    ]


def evaluate(fixture):
    cases = []
    for case in fixture["cases"]:
        actual = {m: summarize(case["plans"], case["attempts"], m) for m in METHODS}
        cases.append(dict(id=case["id"], expected=case["expected"], actual=actual))
    indexed = {c["id"]: c for c in cases}
    rejected = {m: [] for m in METHODS}
    for method in METHODS:
        for name, plans, attempts in invalid_cases():
            try:
                summarize(plans, attempts, method)
            except ValueError:
                rejected[method].append(name)
    checks = {
        "manual_oracles": all(c["actual"][m] == c["expected"] for c in cases for m in ("sqlite", "receipt")),
        "retry_is_not_clean": all(indexed[name]["actual"]["last_only"][0]["state"] == "clean"
                                  and indexed[name]["actual"]["sqlite"][0]["state"] == "recovered"
                                  for name in ("fail-pass", "crash-pass")),
        "gap_veto": indexed["gap-pass"]["actual"]["sqlite"][0]["state"] == "incomplete"
                    and indexed["gap-pass"]["actual"]["last_only"][0]["state"] == "clean",
        "reverse_order": all(summarize(list(reversed(c["plans"])), list(reversed(c["attempts"])), m)
                             == indexed[c["id"]]["actual"][m] for c in fixture["cases"] for m in METHODS),
        "invalid_rejected": all(len(names) == len(invalid_cases()) for names in rejected.values()),
    }
    return dict(probe="PROBE-RETRY-EVIDENCE-35", synthetic=True,
                decision="reject_last_result_as_clean_evidence" if all(checks.values()) else "no_signal",
                checks=checks, cases=cases, rejected=rejected, sqlite_version=sqlite3.sqlite_version,
                claim_ceiling="Designed attempt summaries only; no runner integration, real crash, upstream reproduction, repair, demand or breakthrough. Ordinary SQL suffices; no new wrapper.")


def falsify():
    raw = FIXTURE.read_bytes()
    result = evaluate(json.loads(raw))
    result["fixture_sha256"] = hashlib.sha256(raw).hexdigest()
    return result
