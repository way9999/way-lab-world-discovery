"""Real SQLite WAL recovery falsifier using tiny synthetic, manually expected rows."""
from __future__ import annotations

from contextlib import closing
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import tempfile

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "wal_recovery.json"
METHODS = ("main_copy", "online_backup", "checkpoint_copy")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inspect(path):
    # These are closed standalone images, not live databases: never read sibling WAL.
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        integrity = [row[0] for row in db.execute("PRAGMA integrity_check")]
        rows = [list(row) for row in db.execute("SELECT id,text FROM note ORDER BY id")]
    return dict(rows=rows, integrity=integrity)


def apply(db, operations):
    for kind, key, text in operations:
        if kind == "insert":
            db.execute("INSERT INTO note VALUES (?,?)", (key, text))
        elif kind == "update":
            db.execute("UPDATE note SET text=? WHERE id=?", (text, key))
        elif kind == "delete":
            db.execute("DELETE FROM note WHERE id=?", (key,))
        else:
            raise ValueError("unknown synthetic operation")


def recover_case(case, root):
    source_dir = root / "source"
    source_dir.mkdir()
    source = source_dir / "live.sqlite"
    images = {method: root / (method + ".sqlite") for method in METHODS}
    with closing(sqlite3.connect(source)) as writer:
        mode = writer.execute("PRAGMA journal_mode=WAL").fetchone()[0]
        writer.execute("PRAGMA wal_autocheckpoint=0")
        writer.execute("CREATE TABLE note(id TEXT PRIMARY KEY,text TEXT)")
        writer.executemany("INSERT INTO note VALUES (?,?)", case["initial"])
        writer.commit()
        initial_checkpoint = list(writer.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone())
        apply(writer, case["committed"])
        writer.commit()
        apply(writer, case["pending"])
        wal = Path(str(source) + "-wal")
        live_files = [source, wal]
        before = {p.name: digest(p) for p in live_files}
        wal_bytes = wal.stat().st_size
        shutil.copyfile(source, images["main_copy"])
        copied_hash_matches = digest(source) == digest(images["main_copy"])
        # A distinct connection sees committed state without blocking on our pending writer.
        with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as reader:
            with closing(sqlite3.connect(images["online_backup"])) as destination:
                reader.backup(destination)
        live_unchanged = before == {p.name: digest(p) for p in live_files}
        writer.rollback()
        final_checkpoint = list(writer.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone())
        shutil.copyfile(source, images["checkpoint_copy"])
        observed = {method: inspect(path) for method, path in images.items()}
    # No source or WAL can silently repair a copied image on subsequent reopen.
    shutil.rmtree(source_dir)
    image_hashes = {method: digest(path) for method, path in images.items()}
    reopened = {method: inspect(path) for method, path in images.items()}
    stable = image_hashes == {method: digest(path) for method, path in images.items()}
    return dict(id=case["id"], expected=case["expected"], main_expected=case["main_expected"],
                actual=observed, journal_mode=mode, wal_bytes=wal_bytes,
                copied_hash_matches=copied_hash_matches, source_unchanged_during_backup=live_unchanged,
                initial_checkpoint=initial_checkpoint, final_checkpoint=final_checkpoint,
                independent_reopen=reopened == observed, images_unchanged_on_read=stable)


def evaluate(fixture):
    with tempfile.TemporaryDirectory(prefix="wal-recovery-") as temporary:
        root = Path(temporary)
        cases = []
        reverse_equal = True
        for ordinal, case in enumerate(fixture["cases"]):
            directory = root / str(ordinal)
            directory.mkdir()
            result = recover_case(case, directory)
            cases.append(result)
            reverse_dir = root / (str(ordinal) + "-reverse")
            reverse_dir.mkdir()
            reversed_case = {**case, "initial": list(reversed(case["initial"]))}
            reverse_equal &= recover_case(reversed_case, reverse_dir)["actual"] == result["actual"]
    checks = dict(
        manual_oracles=all(row["actual"][method]["rows"] == row["expected"]
                           for row in cases for method in ("online_backup", "checkpoint_copy")),
        main_copy_oracles=all(row["actual"]["main_copy"]["rows"] == row["main_expected"] for row in cases),
        structural_integrity=all(row["actual"][method]["integrity"] == ["ok"] for row in cases for method in METHODS),
        copy_hashes_match=all(row["copied_hash_matches"] for row in cases),
        source_unchanged=all(row["source_unchanged_during_backup"] for row in cases),
        checkpoint_success=all(row[key] == [0, 0, 0] for row in cases for key in ("initial_checkpoint", "final_checkpoint")),
        wal_exercised=all(row["journal_mode"] == "wal" and row["wal_bytes"] > 0
                          for row, case in zip(cases, fixture["cases"]) if case["committed"]),
        standalone_reopen=all(row["independent_reopen"] and row["images_unchanged_on_read"] for row in cases),
        reverse_initial_order=reverse_equal,
        committed_loss_signal=all(any(row["id"] == name and row["actual"]["main_copy"]["rows"] != row["expected"]
                                     for row in cases) for name in ("wal-insert", "wal-update-delete")),
        uncommitted_excluded=any(row["id"] == "uncommitted" and row["actual"]["online_backup"]["rows"] == row["expected"]
                                 and all(key != "ghost" for key, _ in row["actual"]["online_backup"]["rows"]) for row in cases),
    )
    return dict(synthetic=True, cases=cases, checks=checks, sqlite_version=sqlite3.sqlite_version,
                decision="reject_main_file_hash_as_live_recovery" if all(checks.values()) else "no_signal",
                claim_ceiling="Tiny sequential WAL files only; no upstream reproduction, concurrent race, kill, power-loss durability, speed, demand or breakthrough. Standard backup suffices; no new wrapper.")


def falsify():
    raw = FIXTURE.read_bytes()
    result = evaluate(json.loads(raw))
    result["fixture_sha256"] = hashlib.sha256(raw).hexdigest()
    return result
