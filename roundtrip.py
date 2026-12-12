"""Bounded synthetic falsifier, not a general converter or demand study."""
from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from time import perf_counter

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "portability.json"


def csv_roundtrip(rows: list[dict], fields: list[str], nullable: list[str], *, explicit_nulls: bool) -> list[dict]:
    """Preserve text verbatim; schema null masks distinguish null from empty text."""
    flags = {name: f"{name}__is_null" for name in nullable} if explicit_nulls else {}
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fields + list(flags.values()))
    writer.writeheader()
    for row in rows:
        writer.writerow({**row, **{flag: "1" if row[name] is None else "0" for name, flag in flags.items()}})
    stream.seek(0)
    result = []
    for row in csv.DictReader(stream):
        result.append({name: None if name in flags and row[flags[name]] == "1" else row[name]
                       for name in fields})
    return result


def differences(before: list[dict], after: list[dict], fields: list[str]) -> list[dict]:
    return [{"row": index, "field": name} for index, (left, right) in enumerate(zip(before, after))
            for name in fields if left[name] != right[name]]


def falsify() -> dict:
    """Ablate only the schema null mask; exact cell equality is the acceptance rule."""
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    rows, fields, nullable = fixture["rows"], fixture["fields"], fixture["nullable"]
    started = perf_counter()
    plain = csv_roundtrip(rows, fields, nullable, explicit_nulls=False)
    baseline = csv_roundtrip(rows, fields, nullable, explicit_nulls=True)
    plain_loss, baseline_loss = differences(rows, plain, fields), differences(rows, baseline, fields)
    complete = len(baseline) == len(rows)
    checks = {case["id"]: complete and all(baseline[i][field] == rows[i][field]
              for i, field in case["cells"]) for case in fixture["cases"]}
    rejected = complete and not baseline_loss and all(checks.values()) and bool(plain_loss)
    return {"probe": "PROBE-ROUNDTRIP", "synthetic": True,
            "claim_ceiling": "Text-cell recovery only; no FIT interoperability, upstream reproduction or demand validation.",
            "rows": len(rows), "columns": len(fields), "cells": len(rows) * len(fields),
            "baseline": "stdlib CSV + declared text columns + explicit per-column null mask",
            "plain_csv_changed_cells": plain_loss, "schema_csv_changed_cells": baseline_loss,
            "checks": checks, "row_count_preserved": complete,
            "elapsed_seconds": perf_counter() - started,
            "decision": "reject_generic_converter" if rejected else "no_signal",
            "reason": "Existing schema configuration preserves all scoped benefits; no distinct converter advantage measured."
                      if rejected else "Pre-registered rejection conditions were not all met."}
