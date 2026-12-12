"""Synthetic SQLite falsifier; no upstream code or general truth verifier."""
from __future__ import annotations

from contextlib import closing
import json
from pathlib import Path
import sqlite3

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "aggregation.json"


def normalize(value):
    """Fixture contract: exact boolean lexemes/0/1; missing is not a failure."""
    if value is None:
        return None
    if type(value) is bool:
        return int(value)
    if type(value) is int and value in (0, 1):
        return value
    if type(value) is str and value in ("true", "false", "0", "1"):
        return int(value in ("true", "1"))
    raise ValueError("unsupported boolean value")


def summarize(rows: list[list], *, normalized: bool) -> list[dict]:
    """Run the same aggregate; ablate only explicit import normalization."""
    with closing(sqlite3.connect(":memory:")) as connection:
        connection.execute("CREATE TABLE runs (cohort TEXT, solved BOOLEAN)")
        values = ((group, normalize(value)) for group, value in rows) if normalized else rows
        connection.executemany("INSERT INTO runs VALUES (?, ?)", values)
        return [{"group": group, "rows": count, "observed": observed, "rate": rate}
                for group, count, observed, rate in connection.execute(
                    "SELECT cohort, COUNT(*), COUNT(solved), AVG(solved) FROM runs GROUP BY cohort ORDER BY cohort")]


def generic_guard(summary: list[dict], expected: list[dict]) -> bool:
    """Deliberately domain-blind counts/range guard, not the strongest baseline."""
    return ([(r["group"], r["rows"], r["observed"]) for r in summary]
            == [(r["group"], r["rows"], r["observed"]) for r in expected]
            and all(r["rate"] is None if r["observed"] == 0
                    else r["rate"] is not None and 0 <= r["rate"] <= 1 for r in summary))


def falsify() -> dict:
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    cases = []
    for case in fixture["cases"]:
        baseline = summarize(case["rows"], normalized=True)
        ablation = summarize(case["rows"], normalized=False)
        cases.append({"id": case["id"], "expected": case["expected"],
                      "baseline": baseline, "raw_sqlite": ablation,
                      "baseline_matches_oracle": baseline == case["expected"],
                      "raw_matches_oracle": ablation == case["expected"]})
    rejected_values = []
    for value in fixture["invalid_values"]:
        try:
            summarize([["all", value]], normalized=True)
        except ValueError:
            rejected_values.append(value)
    counter = fixture["counterexample"]
    actual = summarize(counter["rows"], normalized=True)
    # Global success rate and all group counts remain identical; group meaning changed.
    grouped = next(case for case in fixture["cases"] if case["id"] == "grouped")
    original_global = summarize([["all", value] for _, value in grouped["rows"]], normalized=True)
    changed_global = summarize([["all", value] for _, value in counter["rows"]], normalized=True)
    checks = {"configured_baseline_matches_all_oracles": all(c["baseline_matches_oracle"] for c in cases),
              "normalization_ablation_changes_answer": any(not c["raw_matches_oracle"] for c in cases),
              "unknown_values_rejected": rejected_values == fixture["invalid_values"],
              "counterexample_passes_generic_guard": generic_guard(actual, counter["expected"]),
              "counterexample_preserves_global_rate": original_global == changed_global,
              "domain_oracle_detects_counterexample": actual != counter["expected"]}
    return {"probe": "PROBE-SQLITE-AGGREGATION", "synthetic": True,
            "sqlite_version": sqlite3.sqlite_version,
            "baseline": "explicit boolean normalization + domain-authored per-group expected counts/rates",
            "oracle": fixture["oracle"], "cases": cases, "rejected_values": rejected_values,
            "counterexample": {"actual": actual, "expected": counter["expected"],
                               "original_global": original_global, "changed_global": changed_global},
            "checks": checks,
            "decision": "reject_generic_benchmark_verifier" if all(checks.values()) else "no_signal",
            "claim_ceiling": "Synthetic SQLite behavior only; not an upstream reproduction, demand validation or impossibility proof.",
            "reason": "Configured domain baseline suffices; counts/ranges/global averages cannot infer cohort meaning."
                      if all(checks.values()) else "Pre-registered rejection conditions were not all met."}
