"""Bounded loopback response-loss experiment; not a general delivery API."""
from __future__ import annotations

from contextlib import closing, contextmanager
import hashlib
import http.client
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import sqlite3
import tempfile
import threading

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "offline_retry.json"


def _encode(value) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":"))


def _receiver(path: Path, operation: dict, deduplicate: bool) -> tuple[int, dict]:
    key, payload = operation["key"], _encode(operation["payload"])
    with closing(sqlite3.connect(path)) as db, db:
        # Receipt and effect share one transaction; no external side effect here.
        db.execute("BEGIN IMMEDIATE")
        if deduplicate:
            prior = db.execute("SELECT payload, effect FROM receipts WHERE key=?", (key,)).fetchone()
            if prior:
                return (200, {"effect": prior[1]}) if prior[0] == payload else (409, {"error": "key_conflict"})
        effect = db.execute("INSERT INTO effects(payload) VALUES (?)", (payload,)).lastrowid
        if deduplicate:
            db.execute("INSERT INTO receipts VALUES (?,?,?)", (key, payload, effect))
        return 200, {"effect": effect}


def _effects(path: Path) -> list:
    with closing(sqlite3.connect(path)) as db:
        return [json.loads(row[0]) for row in db.execute("SELECT payload FROM effects ORDER BY rowid")]


@contextmanager
def _server(path: Path, deduplicate: bool):
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("CREATE TABLE effects(payload TEXT NOT NULL)")
        db.execute("CREATE TABLE receipts(key TEXT PRIMARY KEY, payload TEXT NOT NULL, effect INTEGER NOT NULL)")

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            operation = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            self.server.requests += 1
            cut, self.server.cut = self.server.cut, "none"
            if cut == "before_commit":
                self.close_connection = True
                return
            status, receipt = _receiver(path, operation, deduplicate)
            if cut == "after_commit":
                self.close_connection = True
                return
            raw = _encode(receipt).encode("ascii")
            self.send_response(status)
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    class Server(HTTPServer):
        def handle_error(self, request, client_address):
            self.errors.append("handler_failed")

    server = Server(("127.0.0.1", 0), Handler)
    server.cut, server.requests, server.errors = "none", 0, []
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        thread.join(timeout=2)
        server.server_close()
        if thread.is_alive():
            raise RuntimeError("loopback server failed to stop")
        if server.errors:
            raise RuntimeError("loopback handler failed")


def _send(server, operation: dict) -> tuple[int, dict]:
    # Direct loopback connection: no proxy discovery, redirects or external URLs.
    with closing(http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=2)) as connection:
        connection.request("POST", "/effect", _encode(operation).encode("ascii"),
                           {"Content-Type": "application/json"})
        response = connection.getresponse()
        return response.status, json.loads(response.read())


def _enqueue(path: Path, operation: dict) -> None:
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("CREATE TABLE pending(key TEXT PRIMARY KEY, payload TEXT NOT NULL)")
        db.execute("INSERT INTO pending VALUES (?,?)", (operation["key"], _encode(operation["payload"])))


def _pending(path: Path) -> list[dict]:
    with closing(sqlite3.connect(path)) as db:
        return [{"key": key, "payload": json.loads(payload)}
                for key, payload in db.execute("SELECT key,payload FROM pending ORDER BY key")]


def _ack(path: Path, key: str) -> None:
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("DELETE FROM pending WHERE key=?", (key,))


def _drain(path: Path, server, method: str, skip_ack: bool = False, *, on_stage=None) -> str:
    # Every call reopens SQLite; no in-memory delivered-ID cache survives it.
    outcome = "empty"
    for operation in _pending(path):
        if method == "pre_ack":
            _ack(path, operation["key"])
        if on_stage is not None:
            on_stage("before_send")
        try:
            status, _ = _send(server, operation)
        except http.client.RemoteDisconnected:
            return "disconnected"
        if status != 200:
            raise ValueError("unexpected receiver response")
        if on_stage is not None:
            on_stage("after_response")
        if skip_ack:
            return "ack_skipped"
        if method != "pre_ack":
            _ack(path, operation["key"])
        if on_stage is not None:
            on_stage("after_ack")
        outcome = "ok"
    return outcome


def falsify() -> dict:
    raw = FIXTURE.read_bytes()
    fixture = json.loads(raw)
    operation = fixture["operation"]
    cases, checks = [], {}
    with tempfile.TemporaryDirectory(prefix="offline-retry-") as temporary:
        root = Path(temporary)
        for method in ("baseline", "post_ack", "pre_ack"):
            for case in fixture["cases"]:
                name = method + "-" + case["id"]
                client, receiver = root / (name + "-client.db"), root / (name + "-receiver.db")
                _enqueue(client, operation)
                with _server(receiver, method == "baseline") as server:
                    server.cut = case["cut"] if case["cut"] != "after_response" else "none"
                    outcome = _drain(client, server, method, case["cut"] == "after_response")
                    first = [len(_effects(receiver)), len(_pending(client)), outcome]
                    _drain(client, server, method)
                    final_effects, final_pending = _effects(receiver), _pending(client)
                    requests = server.requests
                    empty_outcome = _drain(client, server, method)
                    empty_no_requests = empty_outcome == "empty" and server.requests == requests
                expected_effects = [operation["payload"]] * case["final"][method]
                expected_first = case["first"][method]
                case_checks = {"cut_matches_oracle": first == expected_first,
                               "effect_payloads_match_oracle": final_effects == expected_effects,
                               "pending_matches_oracle": len(final_pending) == fixture["final_pending"],
                               "empty_queue_sends_nothing": empty_no_requests}
                checks[name] = all(case_checks.values())
                cases.append({"id": case["id"], "method": method, "cut": case["cut"],
                              "first": first, "expected_first": expected_first,
                              "effects": final_effects, "expected_effects": expected_effects,
                              "pending": final_pending, "requests": requests, "checks": case_checks})

        receiver = root / "replay-receiver.db"
        with _server(receiver, True) as server:
            initial = _send(server, operation)
            replay = _send(server, operation)
            before = _effects(receiver)
            conflict = _send(server, {**operation, "payload": {"text": "conflicting edit"}})
            after_conflict = _effects(receiver)
            distinct = _send(server, {**operation, "key": "synthetic-edit-2"})
            after_distinct = _effects(receiver)
        checks["same_key_same_receipt"] = initial == replay and initial[0] == 200 and before == [operation["payload"]]
        checks["conflict_no_mutation"] = conflict[0] == fixture["conflict_status"] and after_conflict == before
        checks["distinct_keys_not_content_deduped"] = distinct[0] == 200 and after_distinct == [operation["payload"]] * fixture["distinct_keys_effects"]

    baseline_passes = all(len(case["effects"]) == fixture["intended_effects"] for case in cases if case["method"] == "baseline")
    failures = [{"method": case["method"], "case": case["id"], "effects": len(case["effects"]),
                 "intended_effects": fixture["intended_effects"]}
                for case in cases if len(case["effects"]) != fixture["intended_effects"]]
    checks["baseline_meets_intended_effects"] = baseline_passes
    return {"probe": "PROBE-OFFLINE-RETRY-11", "synthetic": True, "oracle": fixture["oracle"],
            "fixture_sha256": hashlib.sha256(raw).hexdigest(), "sqlite_version": sqlite3.sqlite_version,
            "transport": "real loopback HTTP; deterministic disconnect before/after receiver commit",
            "cases": cases, "replay": {"initial": initial, "repeated": replay, "conflict": conflict,
                                       "after_conflict": after_conflict, "after_distinct": after_distinct},
            "client_only_failures": failures, "checks": checks,
            "decision": "reject_client_only_exactly_once" if all(checks.values()) and failures else "no_signal",
            "claim_ceiling": "Sequential synthetic local faults; not upstream reproduction, hardware crash, general delivery guarantee, demand or breakthrough."}
