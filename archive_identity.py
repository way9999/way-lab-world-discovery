"""Bounded synthetic ZIP experiment: payload integrity is not record recovery.

Only self-generated archives are read. This is not an arbitrary archive importer.
"""
from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
import unicodedata
import zipfile

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "archive_identity.json"
METHODS = ("manifest", "normalized_name", "content_manifest", "blob_only")


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def write_archive(target: io.BytesIO, records: list[dict], method: str) -> None:
    if method not in METHODS:
        raise ValueError("unknown mechanism")
    rows, payloads, identities = {}, {}, set()
    for index, record in enumerate(records):
        identity = record["id"]
        if identity in identities:
            raise ValueError("duplicate logical ID")
        identities.add(identity)
        raw = record["text"].encode("utf-8")
        digest = sha(raw)
        member = "payload/" + (digest if method in ("content_manifest", "blob_only") else str(index))
        payloads[member] = raw
        if method == "normalized_name":
            key = unicodedata.normalize("NFC", record["name"]).casefold()
        elif method == "blob_only":
            key = digest
        else:
            key = identity
        # Lossy branches intentionally change identity, not payload verification.
        rows[key] = {"id": key if method == "blob_only" else identity,
                     "name": digest if method == "blob_only" else record["name"],
                     "member": member, "sha256": digest}
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_STORED) as archive:
        archive.writestr("manifest.json", json.dumps(list(rows.values()), ensure_ascii=True))
        for member, raw in payloads.items():
            archive.writestr(member, raw)


def read_archive(source: io.BytesIO) -> dict:
    with zipfile.ZipFile(source) as archive:
        rows = json.loads(archive.read("manifest.json"))
        # Read referenced bytes only; orphan counts must not imply completeness.
        payloads = {row["member"]: archive.read(row["member"]) for row in rows}
        expected = {row["member"]: row["sha256"] for row in rows}
        for member, digest in expected.items():
            if sha(payloads[member]) != digest:
                raise ValueError("payload hash mismatch")
        recovered = {row["id"]: {"name": row["name"], "text": payloads[row["member"]].decode("utf-8")}
                     for row in rows}
        return {"records": recovered, "referenced_hashes_valid": True,
                "payload_members": sum(name.startswith("payload/") for name in archive.namelist()), "manifest_rows": len(rows)}


def rewrite(source: io.BytesIO, target: io.BytesIO, *, tamper_payload: bool = False, drop_row: bool = False) -> None:
    """Self-authored negative controls, never an input-supplied transformation."""
    with zipfile.ZipFile(source) as old, zipfile.ZipFile(target, "w") as new:
        for name in old.namelist():
            raw = old.read(name)
            if drop_row and name == "manifest.json":
                raw = json.dumps(json.loads(raw)[1:]).encode("utf-8")
            if tamper_payload and name.startswith("payload/"):
                raw += b"changed"
            new.writestr(name, raw)


def evaluate(fixture: dict) -> dict:
    cases = []
    for case in fixture["cases"]:
        actual = {}
        for method in METHODS:
            with io.BytesIO() as buffer:
                write_archive(buffer, case["records"], method)
                actual[method] = read_archive(buffer)
        cases.append({"id": case["id"], "expected": case["expected"], "actual": actual,
                      "matches": {method: result["records"] == case["expected"]
                                  for method, result in actual.items()}})
    checks = {"manual_oracles": all(row["matches"][m] for row in cases for m in ("manifest", "content_manifest")),
              "all_referenced_hashes_valid": all(v["referenced_hashes_valid"] for row in cases for v in row["actual"].values()),
              "normalized_name_loses_identity": any(not row["matches"]["normalized_name"] for row in cases),
              "blob_only_loses_identity": any(not row["matches"]["blob_only"] for row in cases)}
    reverse_ok = True
    collision_survivor_changes = True
    for index, case in enumerate(fixture["cases"]):
        for method in ("manifest", "content_manifest"):
            with io.BytesIO() as buffer:
                write_archive(buffer, list(reversed(case["records"])), method)
                reverse_ok &= read_archive(buffer)["records"] == case["expected"]
        if not cases[index]["matches"]["normalized_name"]:
            with io.BytesIO() as buffer:
                write_archive(buffer, list(reversed(case["records"])), "normalized_name")
                original = cases[index]["actual"]["normalized_name"]["records"]
                collision_survivor_changes &= read_archive(buffer)["records"] != original
    checks["reverse_arrival"] = reverse_ok
    checks["reversal_changes_collision_survivor"] = collision_survivor_changes
    # Independent mutation controls use a fixed two-record task, not candidate output.
    records = [{"id": "left", "name": "one.txt", "text": "shared"},
               {"id": "right", "name": "two.txt", "text": "shared"}]
    expected = {"left": {"name": "one.txt", "text": "shared"},
                "right": {"name": "two.txt", "text": "shared"}}
    with io.BytesIO() as source:
        write_archive(source, records, "content_manifest")
        control = read_archive(source)
        checks["content_sharing_preserves_two_ids"] = control["records"] == expected and control["payload_members"] == 1
        with io.BytesIO() as corrupt:
            rewrite(source, corrupt, tamper_payload=True)
            try:
                read_archive(corrupt)
            except ValueError as error:
                checks["changed_payload_rejected"] = str(error) == "payload hash mismatch"
            else:
                checks["changed_payload_rejected"] = False
        with io.BytesIO() as missing:
            rewrite(source, missing, drop_row=True)
            missing_result = read_archive(missing)
            checks["missing_mapping_detected_by_oracle"] = (missing_result["referenced_hashes_valid"] and
                                                            missing_result["records"] != expected and
                                                            missing_result["manifest_rows"] == 1)
    checks["duplicate_ids_rejected_before_write"] = True
    for method in METHODS:
        with io.BytesIO() as buffer:
            try:
                write_archive(buffer, [records[0], {**records[1], "id": "left"}], method)
            except ValueError as error:
                checks["duplicate_ids_rejected_before_write"] &= str(error) == "duplicate logical ID" and buffer.tell() == 0
            else:
                checks["duplicate_ids_rejected_before_write"] = False
    return {"probe": "PROBE-ARCHIVE-IDENTITY-21", "synthetic": True, "cases": cases, "checks": checks,
            "decision": "reject_new_archive_wrapper_necessity" if all(checks.values()) else "no_signal",
            "claim_ceiling": "Synthetic UTF-8 in-memory ZIP record recovery only; no filesystem durability, upstream reproduction, arbitrary importer, demand or breakthrough."}


def falsify() -> dict:
    raw = FIXTURE.read_bytes()
    result = evaluate(json.loads(raw))
    result["fixture_sha256"] = sha(raw)
    return result
