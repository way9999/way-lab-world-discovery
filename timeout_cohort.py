"""Synthetic planned-cohort benchmark falsifier, not an upstream benchmark runner."""
from __future__ import annotations

from contextlib import closing
import hashlib
import json
import math
from pathlib import Path
import sqlite3

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "timeout_cohort.json"


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def validate(plans, runs):
    budgets = {}
    for algorithm, task, budget in plans:
        if not all(isinstance(v, str) and v for v in (algorithm, task)):
            raise ValueError("nonempty task coordinates required")
        key = algorithm, task
        if key in budgets or not number(budget) or budget <= 0:
            raise ValueError("duplicate plan or invalid budget")
        budgets[key] = budget
    observed = set()
    for algorithm, task, status, elapsed in runs:
        key = algorithm, task
        if key not in budgets or key in observed:
            raise ValueError("unplanned or duplicate observation")
        if status not in ("ok", "timeout", "crash") or not number(elapsed) or elapsed < 0:
            raise ValueError("invalid observation")
        if status == "ok" and elapsed > budgets[key]:
            raise ValueError("success exceeds declared budget")
        if status == "timeout" and elapsed < budgets[key]:
            raise ValueError("timeout precedes declared budget")
        observed.add(key)


def summarize(plans, runs, method="sqlite"):
    """PAR2 uses source budgets; absent observations leave full-cohort score unknown."""
    validate(plans, runs)
    if method == "sqlite":
        with closing(sqlite3.connect(":memory:")) as db:
            db.executescript("""
                CREATE TABLE plans (algorithm TEXT, task TEXT, budget REAL,
                                    PRIMARY KEY (algorithm, task));
                CREATE TABLE runs (algorithm TEXT, task TEXT, status TEXT, elapsed REAL,
                                   PRIMARY KEY (algorithm, task));
            """)
            db.executemany("INSERT INTO plans VALUES (?,?,?)", plans)
            db.executemany("INSERT INTO runs VALUES (?,?,?,?)", runs)
            rows = db.execute("""
                SELECT p.algorithm, COUNT(*), COUNT(r.status),
                       SUM(CASE WHEN r.status='ok' THEN 1 ELSE 0 END),
                       SUM(CASE WHEN r.status='timeout' THEN 1 ELSE 0 END),
                       SUM(CASE WHEN r.status='crash' THEN 1 ELSE 0 END),
                       COUNT(*)-COUNT(r.status),
                       AVG(CASE WHEN r.status='ok' THEN r.elapsed END),
                       CASE WHEN COUNT(*)=COUNT(r.status) THEN
                           AVG(CASE WHEN r.status='ok' THEN r.elapsed ELSE 2*p.budget END)
                       END
                FROM plans p LEFT JOIN runs r
                  ON p.algorithm=r.algorithm AND p.task=r.task
                GROUP BY p.algorithm ORDER BY p.algorithm
            """)
            names = ("algorithm", "planned", "observed", "solved", "timeout", "crash",
                     "missing", "success_mean", "par2")
            return [dict(zip(names, row)) for row in rows]
    if method != "receipt":
        raise ValueError("unknown mechanism")
    # Independent arithmetic, sharing only the declared input contract with SQL.
    observations = {(a, t): (s, e) for a, t, s, e in runs}
    groups = {}
    for algorithm, task, budget in plans:
        groups.setdefault(algorithm, []).append((budget, observations.get((algorithm, task))))
    result = []
    for algorithm, entries in sorted(groups.items()):
        successes = [event[1] for _, event in entries if event and event[0] == "ok"]
        observed = sum(event is not None for _, event in entries)
        result.append({"algorithm": algorithm, "planned": len(entries), "observed": observed,
                       "solved": len(successes),
                       "timeout": sum(event is not None and event[0] == "timeout" for _, event in entries),
                       "crash": sum(event is not None and event[0] == "crash" for _, event in entries),
                       "missing": len(entries) - observed,
                       "success_mean": sum(successes) / len(successes) if successes else None,
                       "par2": sum(event[1] if event[0] == "ok" else 2 * budget
                                   for budget, event in entries) / len(entries)
                               if observed == len(entries) else None})
    return result


def invalid_cases():
    plan = [["solver", "a", 10]]
    return [
        ("duplicate-plan", plan * 2, []),
        ("duplicate-run", plan, [["solver", "a", "ok", 1]] * 2),
        ("unplanned", plan, [["solver", "other", "ok", 1]]),
        ("unknown-status", plan, [["solver", "a", "unknown", 1]]),
        ("negative-elapsed", plan, [["solver", "a", "crash", -1]]),
        ("nan-elapsed", plan, [["solver", "a", "ok", float("nan")]]),
        ("infinite-elapsed", plan, [["solver", "a", "ok", float("inf")]]),
        ("late-success", plan, [["solver", "a", "ok", 11]]),
        ("early-timeout", plan, [["solver", "a", "timeout", 9]]),
        ("zero-budget", [["solver", "a", 0]], []),
        ("infinite-budget", [["solver", "a", float("inf")]], []),
        ("boolean-budget", [["solver", "a", True]], []),
        ("boolean-elapsed", plan, [["solver", "a", "ok", True]])]


def evaluate(fixture):
    cases = []
    order_invariant = True
    for case in fixture["cases"]:
        actual = {method: summarize(case["plans"], case["runs"], method)
                  for method in ("sqlite", "receipt")}
        order_invariant &= all(summarize(case["plans"][::-1], case["runs"][::-1], method) == rows
                               for method, rows in actual.items())
        cases.append({"id": case["id"], "expected": case["expected"], "actual": actual,
                      "matches": {method: rows == case["expected"] for method, rows in actual.items()},
                      "success_only": [{"algorithm": r["algorithm"], "mean": r["success_mean"]}
                                       for r in actual["sqlite"]]})
    by_id = {c["id"]: c["actual"]["sqlite"] for c in cases}
    reversal = by_id["rank-reversal"]
    success_ranking = [r["algorithm"] for r in sorted(reversal, key=lambda r: r["success_mean"])]
    cohort_ranking = [r["algorithm"] for r in sorted(reversal, key=lambda r: r["par2"])]
    rejected = {}
    for method in ("sqlite", "receipt"):
        rejected[method] = []
        for name, plans, runs in invalid_cases():
            try:
                summarize(plans, runs, method)
            except ValueError:
                rejected[method].append(name)
    low, high = by_id["variable-budget"][0], by_id["budget-shift"][0]
    checks = {
        "manual_oracles": all(all(c["matches"].values()) for c in cases),
        "order_invariant": order_invariant,
        "declared_ranking_reverses": success_ranking == ["flash", "steady"] and cohort_ranking == ["steady", "flash"],
        "budgets_not_elapsed": low["success_mean"] == high["success_mean"] == 4 and low["par2"] == 5 and high["par2"] == 22,
        "missing_not_silently_penalized": by_id["missing"][0]["par2"] is None and by_id["missing"][0]["missing"] == 1,
        "all_failed_not_zero": by_id["all-failed"][0]["success_mean"] is None and by_id["all-failed"][0]["par2"] == 20,
        "invalid_inputs_rejected": all(names == [c[0] for c in invalid_cases()] for names in rejected.values())}
    return {"probe": "PROBE-TIMEOUT-COHORT-23", "synthetic": True, "oracle": fixture["oracle"],
            "sqlite_version": sqlite3.sqlite_version, "cases": cases, "checks": checks,
            "rankings": {"success_only": success_ranking, "declared_full_cohort": cohort_ranking},
            "rejected": rejected,
            "decision": "reject_success_only_as_full_cohort_comparison" if all(checks.values()) else "no_signal",
            "claim_ceiling": "Synthetic declared scoring rule only; no upstream reproduction, demand or optimal ranking claim. Ordinary SQL suffices; no new wrapper justified."}


def falsify():
    raw = FIXTURE.read_bytes()
    result = evaluate(json.loads(raw))
    result["fixture_sha256"] = hashlib.sha256(raw).hexdigest()
    return result
