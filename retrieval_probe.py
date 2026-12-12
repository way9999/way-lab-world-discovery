"""Synthetic retrieval falsifier with explicit relevance IDs and a SQLite baseline."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import sqlite3

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "retrieval.json"
METHODS = ("overlap", "bm25", "fts5", "all_terms")


def _terms(query: str) -> list[str]:
    return sorted(set(re.findall(r"\w+", query.casefold(), flags=re.UNICODE)))


def _fts(connection: sqlite3.Connection, query: str, limit: int) -> list[str]:
    terms = _terms(query)
    if not terms:
        return []
    # Only quoted literal tokens enter MATCH, never user FTS operators.
    expression = " OR ".join('"' + term + '"' for term in terms)
    return [row[0] for row in connection.execute(
        "SELECT id FROM documents WHERE documents MATCH ? ORDER BY bm25(documents), id LIMIT ?",
        (expression, limit))]


def _rankings(connection: sqlite3.Connection, catalog: list[dict], query: str, limit: int, retriever) -> dict:
    ranked = retriever(catalog, query, limit=len(catalog))
    required = set(_terms(query))
    eligible = {item["id"] for item in catalog if required and required <= set(_terms(item["text"]))}
    return {"overlap": [row["id"] for row in retriever(catalog, query, limit=limit, method="overlap")],
            "bm25": [row["id"] for row in ranked[:limit]],
            "fts5": _fts(connection, query, limit),
            "all_terms": [row["id"] for row in ranked if row["id"] in eligible][:limit]}


def falsify(retriever) -> dict:
    raw = FIXTURE.read_bytes()
    fixture = json.loads(raw)
    catalog = fixture["catalog"]
    identifiers = {item["id"] for item in catalog}
    cases, checks = [], {}
    limit = 3
    with sqlite3.connect(":memory:") as connection:
        connection.execute("CREATE VIRTUAL TABLE documents USING fts5(id UNINDEXED, text, tokenize='unicode61 remove_diacritics 0')")
        connection.executemany("INSERT INTO documents(id,text) VALUES (?,?)",
                               ((item["id"], item["text"]) for item in catalog))
        for case in fixture["cases"]:
            relevant = set(case["relevant"])
            if not relevant <= identifiers:
                raise ValueError("oracle references an absent document")
            rankings = _rankings(connection, catalog, case["query"], limit, retriever)
            reversed_rankings = _rankings(connection, list(reversed(catalog)), case["query"], limit, retriever)
            # Rebuild FTS too: insertion-order independence must not be a tautology.
            connection.execute("DELETE FROM documents")
            connection.executemany("INSERT INTO documents(id,text) VALUES (?,?)",
                                   ((item["id"], item["text"]) for item in reversed(catalog)))
            reversed_rankings["fts5"] = _fts(connection, case["query"], limit)
            checks[case["id"] + "_order"] = rankings == reversed_rankings
            checks[case["id"] + "_shape"] = all(
                len(ids) <= limit and len(ids) == len(set(ids)) and set(ids) <= identifiers
                for ids in rankings.values())
            cases.append({**case, "rankings": rankings,
                          "hits": {method: len(relevant & set(ids)) for method, ids in rankings.items()}})
        for query in ("", " ", "!!!", '" OR * --', "absenttoken"):
            ranks = _rankings(connection, catalog, query, limit, retriever)
            checks["empty_literal_" + repr(query)] = all(not ids for ids in ranks.values())

    answerable = [case for case in cases if case["relevant"]]
    unanswerable = [case for case in cases if not case["relevant"]]
    total_relevant = sum(len(case["relevant"]) for case in answerable)
    metrics = {}
    for method in METHODS:
        hits = sum(case["hits"][method] for case in answerable)
        abstentions = sum(not case["rankings"][method] for case in unanswerable)
        metrics[method] = {"relevant_hits_at_3": hits, "relevant_total": total_relevant,
                           "micro_recall_at_3": hits / total_relevant,
                           "correct_abstentions": abstentions, "no_answer_cases": len(unanswerable),
                           "no_answer_accuracy": abstentions / len(unanswerable)}
    checks["literal_positive"] = all("offline-notes" in cases[0]["rankings"][method] for method in METHODS)
    lost_cases = [case["id"] for case in answerable
                  if case["hits"]["all_terms"] < case["hits"]["fts5"]]
    improves_abstention = metrics["all_terms"]["correct_abstentions"] > metrics["fts5"]["correct_abstentions"]
    decision = ("no_signal" if not all(checks.values()) else
                "reject_all_terms_as_general_replacement" if lost_cases or not improves_abstention else
                "retain_scoped_hypothesis_only")
    return {"probe": "PROBE-RETRIEVAL-ORACLE", "synthetic": True, "held_out": False,
            "fixture_sha256": hashlib.sha256(raw).hexdigest(), "sqlite_version": sqlite3.sqlite_version,
            "oracle": fixture["oracle"], "catalog_documents": len(catalog), "cases": cases,
            "metrics": metrics, "checks": checks, "lost_recall_cases": lost_cases,
            "decision": decision,
            "claim_ceiling": "Designed lexical-task judgments only; not independent user relevance, demand, upstream reproduction or breakthrough."}
