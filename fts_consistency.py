"""External-content FTS5 synchronization, not relevance or demand evaluation."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "fts_consistency.json"
METHODS = ("triggers", "rebuild", "frozen")


def create(path, case, method):
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE document(id INTEGER PRIMARY KEY, text TEXT NOT NULL)")
        db.executemany("INSERT INTO document VALUES(?,?)", case["initial"])
        db.execute("CREATE VIRTUAL TABLE search USING fts5(text, content='document', content_rowid='id')")
        if method == "triggers":
            db.executescript("""
                CREATE TRIGGER document_insert AFTER INSERT ON document BEGIN
                  INSERT INTO search(rowid,text) VALUES(new.id,new.text);
                END;
                CREATE TRIGGER document_delete AFTER DELETE ON document BEGIN
                  INSERT INTO search(search,rowid,text) VALUES('delete',old.id,old.text);
                END;
                CREATE TRIGGER document_update AFTER UPDATE ON document BEGIN
                  INSERT INTO search(search,rowid,text) VALUES('delete',old.id,old.text);
                  INSERT INTO search(rowid,text) VALUES(new.id,new.text);
                END;
            """)
        if method != "frozen" or case["initial_rebuild"]:
            db.execute("INSERT INTO search(search) VALUES('rebuild')")
        db.commit()
        for operation, key, text in case["operations"]:
            if operation == "insert":
                db.execute("INSERT INTO document VALUES(?,?)", (key, text))
            elif operation == "update":
                db.execute("UPDATE document SET text=? WHERE id=?", (text, key))
            elif operation == "delete":
                db.execute("DELETE FROM document WHERE id=?", (key,))
            else:
                raise ValueError("unknown synthetic operation")
        if case["commit"]:
            db.commit()
        else:
            db.rollback()
        if method == "rebuild":
            db.execute("INSERT INTO search(search) VALUES('rebuild')")
            db.commit()


def inspect(path, queries):
    with closing(sqlite3.connect(path)) as db:
        # Do not fetch external text for deleted rowids; postings are the tested object.
        hits = {query: [r[0] for r in db.execute(
            "SELECT rowid FROM search WHERE search MATCH ? ORDER BY rowid",
            ('"' + query.replace('"', '""') + '"',))] for query in queries}
        integrity = [r[0] for r in db.execute("PRAGMA integrity_check")]
        counts = [db.execute("SELECT count(*) FROM " + table).fetchone()[0]
                  for table in ("document", "search")]
        db.execute("INSERT INTO search(search) VALUES('integrity-check')")
        db.rollback()
        external_consistent = True
        error_code = None
        try:
            db.execute("INSERT INTO search(search,rank) VALUES('integrity-check',1)")
        except sqlite3.DatabaseError as error:
            if error.sqlite_errorcode != sqlite3.SQLITE_CORRUPT_VTAB:
                raise
            external_consistent = False
            error_code = error.sqlite_errorname
        finally:
            db.rollback()
    return dict(hits=hits, integrity=integrity, default_fts_integrity=True,
                external_consistent=external_consistent, external_error=error_code,
                content_count=counts[0], unfiltered_fts_count=counts[1])


def _evaluate_case(item):
    index, case = item
    actual = {}
    reopen = reverse = True
    with tempfile.TemporaryDirectory(prefix="fts-consistency-") as temporary:
        root = Path(temporary)
        for method in METHODS:
            path = root / f"{index}-{method}.sqlite"
            create(path, case, method)
            actual[method] = inspect(path, case["expected"])
            reopen &= inspect(path, case["expected"]) == actual[method]
            reversed_case = {**case, "initial": list(reversed(case["initial"]))}
            reversed_path = root / f"{index}-{method}-reverse.sqlite"
            create(reversed_path, reversed_case, method)
            reverse &= inspect(reversed_path, case["expected"]) == actual[method]
    return (dict(id=case["id"], expected=case["expected"], actual=actual,
                 frozen_expected=case["frozen_expected"],
                 frozen_consistent=case["frozen_consistent"]), reopen, reverse)


def evaluate(fixture):
    # Each case owns its connections and files; map preserves fixture order.
    with ThreadPoolExecutor(max_workers=4) as workers:
        results = list(workers.map(_evaluate_case, enumerate(fixture["cases"])))
    cases = [case for case, _, _ in results]
    reopen = all(opened for _, opened, _ in results)
    reverse = all(reversed_ok for _, _, reversed_ok in results)
    checks = dict(
        manual_oracles=all(c["actual"][m]["hits"] == c["expected"]
                           for c in cases for m in ("triggers", "rebuild")),
        frozen_manual_oracles=all(c["actual"]["frozen"]["hits"] == c["frozen_expected"] for c in cases),
        structural_checks=all(c["actual"][m]["integrity"] == ["ok"] and c["actual"][m]["default_fts_integrity"]
                              for c in cases for m in METHODS),
        baseline_content_binding=all(c["actual"][m]["external_consistent"] for c in cases for m in ("triggers", "rebuild")),
        frozen_content_binding=all(c["actual"]["frozen"]["external_consistent"] == c["frozen_consistent"] for c in cases),
        unfiltered_counts_are_not_posting_counts=all(c["actual"][m]["content_count"] == c["actual"][m]["unfiltered_fts_count"]
                                                   for c in cases for m in METHODS),
        independent_reopen=reopen, reversed_initial_order=reverse,
    )
    by_id = {c["id"]: c for c in cases}
    checks["four_stale_signals"] = all(
        by_id[name]["actual"]["frozen"]["hits"] != by_id[name]["expected"]
        and not by_id[name]["actual"]["frozen"]["external_consistent"]
        for name in ("preexisting", "insert", "update", "delete"))
    checks["rollback_is_atomic"] = all(by_id["rollback"]["actual"][m]["hits"] == by_id["rollback"]["expected"] for m in METHODS)
    return dict(synthetic=True, cases=cases, checks=checks, sqlite_version=sqlite3.sqlite_version,
                decision="reject_structure_as_search_freshness" if all(checks.values()) else "no_signal",
                claim_ceiling="Sequential synthetic external-content FTS5 only; no relevance, speed, concurrency, crash, upstream reproduction, demand or breakthrough. Configured SQLite suffices; no new wrapper.")


def falsify():
    raw = FIXTURE.read_bytes()
    result = evaluate(json.loads(raw))
    result["fixture_sha256"] = hashlib.sha256(raw).hexdigest()
    return result
