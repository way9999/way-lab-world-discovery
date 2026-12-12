"""Synthetic literal-substring falsifier, not a CJK language segmenter or search API."""
from __future__ import annotations

from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "cjk_substring.json"
METHODS = ("instr", "window_receipt", "trigram_fallback", "raw_trigram", "bigram_bag")


def window_match(text, query):
    # Independent character-window comparison, not SQL or ngram membership.
    return bool(query) and any(all(text[start + offset] == char
                                  for offset, char in enumerate(query))
                               for start in range(len(text) - len(query) + 1))


def measure(catalog, queries):
    rows = []
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE TABLE documents(id TEXT PRIMARY KEY, text TEXT NOT NULL)")
        db.execute("CREATE VIRTUAL TABLE grams USING fts5(id UNINDEXED, text, tokenize='trigram case_sensitive 1')")
        pairs = [(d["id"], d["text"]) for d in catalog]
        db.executemany("INSERT INTO documents VALUES (?,?)", pairs)
        db.executemany("INSERT INTO grams(id,text) VALUES (?,?)", pairs)
        for case in queries:
            query = case["query"]
            actual = {method: [] for method in METHODS}
            if query:
                actual["instr"] = [r[0] for r in db.execute(
                    "SELECT id FROM documents WHERE instr(text,?)>0 ORDER BY id", (query,))]
                actual["window_receipt"] = sorted(d["id"] for d in catalog if window_match(d["text"], query))
                literal = '"' + query.replace('"', '""') + '"'
                actual["raw_trigram"] = [r[0] for r in db.execute(
                    "SELECT id FROM grams WHERE grams MATCH ? ORDER BY id", (literal,))]
                actual["trigram_fallback"] = (actual["instr"] if len(query) < 3
                                                else actual["raw_trigram"])
                width = min(2, len(query))
                terms = {query[i:i + width] for i in range(len(query) - width + 1)}
                actual["bigram_bag"] = sorted(d["id"] for d in catalog
                                               if all(term in d["text"] for term in terms))
            rows.append({"id": case["id"], "query": query, "expected": case["expected"],
                         "actual": actual,
                         "matches": {m: ids == case["expected"] for m, ids in actual.items()}})
    return rows


def evaluate(fixture):
    rows = measure(fixture["catalog"], fixture["queries"])
    cases = {row["id"]: row for row in rows}
    reverse = measure(list(reversed(fixture["catalog"])), list(reversed(fixture["queries"])))
    equivalent = all(row["matches"][m] for row in rows
                     for m in ("instr", "window_receipt", "trigram_fallback"))
    separated = cases["separated-reordered"]
    repeated = cases["multiplicity"]
    checks = {
        "manual_oracles": equivalent,
        "separated_and_reordered_false_positives": (
            separated["actual"]["instr"] == ["literal"]
            and separated["actual"]["bigram_bag"] == ["literal", "reordered", "split"]),
        "multiplicity_false_positive": (repeated["actual"]["instr"] == []
                                         and repeated["actual"]["bigram_bag"] == ["repeat"]),
        "short_query_index_misses": all(cases[name]["actual"]["raw_trigram"] == []
                                         and bool(cases[name]["actual"]["instr"])
                                         for name in ("chinese-short", "single-character", "korean-short")),
        "reverse_order": cases == {row["id"]: row for row in reverse},
    }
    return {"probe": "PROBE-CJK-SUBSTRING-29", "synthetic": True,
            "decision": "reject_ngram_bag_as_literal_substring" if all(checks.values()) else "no_signal",
            "checks": checks, "cases": rows,
            "exact_query_counts": {m: sum(row["matches"][m] for row in rows) for m in METHODS},
            "query_count": len(rows), "document_count": len(fixture["catalog"]),
            "sqlite_version": sqlite3.sqlite_version,
            "claim_ceiling": "Designed literal substring cases only; not natural-query recall, CJK segmentation, speed, upstream reproduction, demand or breakthrough. Existing SQLite suffices; no new wrapper."}


def falsify():
    raw = FIXTURE.read_bytes()
    result = evaluate(json.loads(raw))
    result["fixture_sha256"] = hashlib.sha256(raw).hexdigest()
    return result
