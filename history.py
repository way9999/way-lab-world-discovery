"""Bounded synthetic history falsifier: single writer, real process exits, no service API."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "history.json"
CRASH_EXIT = 73


def _encode(value) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8") + b"\n"


def _ordered(events: list[dict]) -> list[dict]:
    return sorted(events, key=lambda event: (event["ordinal"], event["run_id"]))


def _atomic(path: Path, value, *, crash: bool = False) -> None:
    payload = _encode(value)
    temporary = path.with_suffix(".tmp")
    with temporary.open("wb") as stream:
        stream.write(payload[:len(payload) // 2] if crash else payload)
        stream.flush()
        os.fsync(stream.fileno())
        if crash:
            os._exit(CRASH_EXIT)
    os.replace(temporary, path)


def _read(root: Path, store: str) -> list[dict]:
    if store == "atomic":
        events = _ordered([json.loads(path.read_bytes()) for path in (root / "runs").glob("*.json")])
        index = root / "index.json"
        # Only authoritative run files decide history; missing/stale index is repaired.
        if root.exists() and (not index.exists() or index.read_bytes() != _encode(events)):
            _atomic(index, events)
        return events
    ledger = root / "events.jsonl"
    if not ledger.exists():
        return []
    # Byte LF is the only framing delimiter; U+2028/U+2029 inside JSON are ordinary data.
    complete = ledger.read_bytes().split(b"\n")[:-1]
    return _ordered([json.loads(record) for record in complete])


def _put(root: Path, store: str, event: dict, *, crash: str | None = None) -> None:
    events = _read(root, store)
    previous = next((old for old in events if old["run_id"] == event["run_id"]), None)
    if previous is not None:
        if previous != event:
            raise ValueError("conflicting run ID")
        return
    root.mkdir(parents=True, exist_ok=True)
    if store == "atomic":
        runs = root / "runs"
        runs.mkdir(exist_ok=True)
        name = hashlib.sha256(event["run_id"].encode("utf-8")).hexdigest() + ".json"
        _atomic(runs / name, event, crash=crash == "record-temp")
        if crash == "record-replaced":
            os._exit(CRASH_EXIT)
        _atomic(root / "index.json", _ordered([*events, event]), crash=crash == "index-temp")
    else:
        ledger = root / "events.jsonl"
        mode = "r+b" if ledger.exists() else "w+b"
        with ledger.open(mode) as stream:
            raw = stream.read()
            # A killed append may have left a prefix. Never concatenate a new record to it.
            boundary = raw.rfind(b"\n") + 1
            stream.seek(boundary)
            stream.truncate()
            payload = _encode(event)
            stream.write(payload[:len(payload) // 2] if crash == "append-partial" else payload)
            stream.flush()
            os.fsync(stream.fileno())
            if crash in ("append-partial", "append-complete"):
                os._exit(CRASH_EXIT)


def _bytes(root: Path) -> dict[str, bytes]:
    return {path.relative_to(root).as_posix(): path.read_bytes()
            for path in root.rglob("*") if path.is_file()}


def falsify() -> dict:
    fixture = json.loads(FIXTURE.read_bytes())
    events = fixture["events"]
    cases, crashes = [], []
    with tempfile.TemporaryDirectory(prefix="history-probe-") as temporary:
        base = Path(temporary)
        for store in ("atomic", "ledger"):
            root = base / store
            empty = _read(root, store)
            for event in reversed(events):
                _put(root, store, event)
            actual = _read(root, store)
            before = _bytes(root)
            for event in events:
                _put(root, store, event)
            replay_unchanged = before == _bytes(root)
            conflict_rejected = False
            try:
                _put(root, store, fixture["conflicting_first"])
            except ValueError:
                conflict_rejected = True
            checks = {"empty": empty == fixture["expected_empty"],
                      "reverse_arrival": actual == fixture["expected_all"],
                      "replay_unchanged": replay_unchanged,
                      "conflict_rejected_without_mutation": conflict_rejected and before == _bytes(root)}
            cases.append({"store": store, "actual": actual, "expected": fixture["expected_all"], "checks": checks})

        for scenario in fixture["crashes"]:
            store, stage = scenario["store"], scenario["stage"]
            root = base / stage
            _put(root, store, events[0])
            command = [sys.executable, "-I", "-S", "-B", str(Path(__file__).resolve()),
                       "--crash-worker", store, str(root), stage]
            process = subprocess.run(command, capture_output=True, text=True, timeout=5)
            after = _bytes(root)
            expected = fixture[scenario["expected"]]
            recovered = _read(root, store)
            partial_ablation = None
            if stage == "append-partial":
                # Without truncation, completing a later append corrupts a committed line.
                naive = after["events.jsonl"] + _encode(events[2])
                try:
                    [json.loads(record) for record in naive.split(b"\n")[:-1]]
                except ValueError:
                    partial_ablation = True
                else:
                    partial_ablation = False
            index_rebuilt = (store != "atomic" or
                             json.loads((root / "index.json").read_bytes()) == expected)
            _put(root, store, events[1])
            _put(root, store, events[2])
            continued = _read(root, store)
            checks = {"crash_reached": process.returncode == CRASH_EXIT,
                      "no_worker_traceback": not process.stderr and not process.stdout,
                      "history_after_crash": recovered == expected,
                      "index_rebuilt": index_rebuilt,
                      "continuation": continued == fixture["expected_all"],
                      "unique_ids": len({event["run_id"] for event in continued}) == len(continued)}
            if partial_ablation is not None:
                checks["naive_append_ablation_corrupts_record"] = partial_ablation
            crashes.append({"store": store, "stage": stage, "exit_code": process.returncode,
                            "stdout": process.stdout, "stderr": process.stderr,
                            "expected_after_crash": expected, "actual_after_crash": recovered,
                            "expected_after_continuation": fixture["expected_all"],
                            "actual_after_continuation": continued, "checks": checks})
    baseline_pass = all(all(case["checks"].values()) for case in [*cases, *crashes] if case["store"] == "atomic")
    candidate_pass = all(all(case["checks"].values()) for case in [*cases, *crashes] if case["store"] == "ledger")
    decision = ("reject_append_only_ledger_necessity" if baseline_pass and candidate_pass else
                "investigate_baseline_limitation" if candidate_pass else "no_signal")
    return {"probe": "PROBE-EDUCATION-HISTORY", "synthetic": True,
            "baseline": "authoritative atomic JSON per run + reconstructible derived index; single writer",
            "candidate": "LF-committed append ledger + incomplete-tail repair; single writer",
            "oracle": fixture["oracle"], "cases": cases, "crashes": crashes,
            "checks": {"baseline_pass": baseline_pass, "candidate_pass": candidate_pass},
            "decision": decision,
            "claim_ceiling": "Synthetic process termination only; not power-loss durability, multiwriter safety, upstream reproduction, demand or breakthrough."}


def _main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--crash-worker", nargs=3, metavar=("STORE", "ROOT", "STAGE"))
    args = parser.parse_args()
    if args.crash_worker:
        store, root, stage = args.crash_worker
        valid = {("atomic", "record-temp"), ("atomic", "record-replaced"),
                 ("atomic", "index-temp"), ("ledger", "append-partial"), ("ledger", "append-complete")}
        if (store, stage) not in valid:
            parser.error("unknown synthetic crash stage")
        fixture = json.loads(FIXTURE.read_bytes())
        _put(Path(root), store, fixture["events"][1], crash=stage)
        return 1  # Unreached crash hook is a failed experiment, never success.
    print(json.dumps(falsify(), ensure_ascii=True, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
