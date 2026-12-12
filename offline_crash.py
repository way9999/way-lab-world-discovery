"""Bounded client-process kill probe, not a general delivery API."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
from types import SimpleNamespace
# -I omits the script directory; import only this bundle's modules.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from offline_retry import _drain, _effects, _enqueue, _pending, _server

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "offline_crash.json"


def _command(client: Path, port: int, method: str, stage: str) -> list[str]:
    return [sys.executable, "-I", "-S", "-B", str(Path(__file__).resolve()),
            "--client", str(client), "--port", str(port), "--method", method, "--stage", stage]


def _kill_at(client: Path, port: int, method: str, stage: str) -> dict:
    with subprocess.Popen(_command(client, port, method, stage), stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as child:
        marker = []
        reader = threading.Thread(target=lambda: marker.append(child.stdout.readline()))
        reader.start()
        try:
            reader.join(timeout=5)
            if reader.is_alive() or marker != [stage + "\n"] or child.poll() is not None:
                raise RuntimeError("worker did not reach blocked kill boundary")
            child.kill()
            child.wait(timeout=5)
            reader.join(timeout=1)
            stdout, stderr = child.communicate(timeout=5)
            return {"stage": stage, "marker": marker[0].rstrip("\n"),
                    "exit_code": child.returncode, "stdout_after_marker": stdout, "stderr": stderr}
        finally:
            if child.poll() is None:
                child.kill()
            child.wait(timeout=5)
            reader.join(timeout=1)


def falsify() -> dict:
    raw = FIXTURE.read_bytes()
    fixture = json.loads(raw)
    operation = fixture["operation"]
    cases, checks = [], {}
    with tempfile.TemporaryDirectory(prefix="offline-crash-") as temporary, ExitStack() as servers:
        root = Path(temporary)
        staged, jobs, prepared = [], [], []
        # Independent databases/servers let startup overlap without weakening cuts.
        # Wait for every kill task before ExitStack can close its receiver.
        with ThreadPoolExecutor(max_workers=3) as workers:
            for method in ("baseline", "post_ack", "pre_ack"):
                for oracle in fixture["cases"]:
                    stage = oracle["stage"]
                    name = method + "-" + stage
                    client, receiver = root / (name + "-client.db"), root / (name + "-receiver.db")
                    _enqueue(client, operation)
                    server = servers.enter_context(_server(receiver, method == "baseline"))
                    future = workers.submit(_kill_at, client, server.server_port, method, stage)
                    prepared.append((method, oracle, client, receiver, server, future))
            for method, oracle, client, receiver, server, future in prepared:
                killed = future.result()
                first = [len(_effects(receiver)), len(_pending(client))]
                staged.append((method, oracle, client, receiver, server, killed, first, server.requests))
                jobs.append({"client": str(client), "port": server.server_port, "method": method})
        # One fresh recovery process opens each independent database from disk.
        # It inherits no memory or connections from any killed client.
        restarted = subprocess.run([sys.executable, "-I", "-S", "-B", str(Path(__file__).resolve()), "--recover"],
                                   input=json.dumps(jobs), capture_output=True, text=True, timeout=5)
        if restarted.returncode:
            raise RuntimeError("restarted worker failed: " + restarted.stderr)
        retries = json.loads(restarted.stdout)
        if len(retries) != len(staged):
            raise RuntimeError("recovery results missing")
        for (method, oracle, client, receiver, server, killed, first, before_retry), retry in zip(staged, retries):
            stage = oracle["stage"]
            effects, pending = _effects(receiver), _pending(client)
            requests = server.requests
            empty = _drain(client, server, method)
            expected_effects = [operation["payload"]] * oracle["final"][method]
            expected_requests = oracle["first"][method][0] + oracle["first"][method][1]
            case_checks = {
                "marker_and_killed_exit": killed["marker"] == stage and killed["exit_code"] != 0,
                "no_worker_diagnostics": killed["stdout_after_marker"] == killed["stderr"] == restarted.stderr == "",
                "first_matches_oracle": first == oracle["first"][method],
                "effects_match_oracle": effects == expected_effects,
                "pending_empty": pending == [],
                "retry_outcome": retry == ("ok" if oracle["first"][method][1] else "empty"),
                "requests_match_oracle": before_retry == oracle["first"][method][0] and requests == expected_requests,
                "empty_sends_nothing": empty == "empty" and server.requests == requests,
            }
            checks[method + "-" + stage] = all(case_checks.values())
            cases.append({"method": method, "stage": stage, "killed": killed,
                          "first": first, "expected_first": oracle["first"][method],
                          "effects": effects, "expected_effects": expected_effects,
                          "pending": pending, "retry": retry, "requests": requests,
                          "checks": case_checks})
    checks["baseline_one_effect"] = all(len(c["effects"]) == 1 for c in cases if c["method"] == "baseline")
    failures = [{"method": c["method"], "stage": c["stage"], "effects": len(c["effects"])}
                for c in cases if len(c["effects"]) != 1]
    checks["predicted_distinct_failures"] = failures == [
        {"method": "post_ack", "stage": "after_response", "effects": 2},
        {"method": "pre_ack", "stage": "before_send", "effects": 0}]
    return {"probe": "PROBE-OFFLINE-PROCESS-KILL-13", "synthetic": True,
            "fixture_sha256": hashlib.sha256(raw).hexdigest(), "oracle": fixture["oracle"],
            "fault": "parent kills blocked client after explicit pipe marker; fresh process retries",
            "cases": cases, "client_only_failures": failures, "checks": checks,
            "decision": "reject_client_only_crash_safety" if all(checks.values()) else "no_signal",
            "claim_ceiling": "Client process termination only; not power loss, receiver crash, concurrency, upstream reproduction, demand or breakthrough."}


def _main() -> int:
    if sys.argv[1:] == ["--recover"]:
        jobs = json.load(sys.stdin)
        print(json.dumps([_drain(Path(job["client"]), SimpleNamespace(server_port=job["port"]), job["method"])
                          for job in jobs]))
        return 0
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--client", type=Path, required=True)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--method", choices=("baseline", "post_ack", "pre_ack"), required=True)
    parser.add_argument("--stage", choices=("none", "before_send", "after_response", "after_ack"), required=True)
    args = parser.parse_args()

    def boundary(stage):
        if stage == args.stage:
            print(stage, flush=True)
            sys.stdin.buffer.read(1)  # Parent owns termination; no timing sleeps.
            raise RuntimeError("kill boundary unexpectedly released")

    print(json.dumps(_drain(args.client, SimpleNamespace(server_port=args.port), args.method,
                            on_stage=boundary)))
    return 0


if __name__ == "__main__":
    # -I omits the script directory; explicitly import only bundled local code.
    raise SystemExit(_main())
