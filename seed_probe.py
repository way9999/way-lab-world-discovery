"""Bounded synthetic process/order seed falsifier, not a simulation RNG API."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import random
import subprocess
import sys

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "seeds.json"
METHODS = ("salted", "global", "per_identity", "addressed")
DRAWS = 4
BOUND = 1_000_000


def _canonical(identity: list) -> str:
    return json.dumps(identity, ensure_ascii=True, separators=(",", ":"))


def _evaluate(cases: list[dict]) -> dict:
    shared = random.Random(73)
    results = {method: {} for method in METHODS}
    for case in cases:
        key = _canonical(case["identity"])
        seed = int.from_bytes(hashlib.sha256(key.encode("ascii")).digest(), "big")
        salted, baseline = random.Random(hash(key)), random.Random(seed)
        identifier = case["id"]
        results["salted"][identifier] = [salted.randrange(BOUND) for _ in range(DRAWS)]
        results["global"][identifier] = [shared.randrange(BOUND) for _ in range(DRAWS)]
        results["per_identity"][identifier] = [baseline.randrange(BOUND) for _ in range(DRAWS)]
        # Length-delimited JSON encodes the domain, complete identity and draw index.
        # This candidate is only an experimental deterministic mapping, not a CSPRNG.
        results["addressed"][identifier] = [int.from_bytes(hashlib.sha256(
            _canonical(["seed-probe-v1", case["identity"], index]).encode("ascii")
        ).digest(), "big") % BOUND for index in range(DRAWS)]
    return results


def _worker() -> dict:
    cases = json.loads(FIXTURE.read_bytes())["cases"]
    return {"pid": os.getpid(), "hash_seed": os.environ.get("PYTHONHASHSEED"),
            "hash_randomization": sys.flags.hash_randomization,
            "forward": _evaluate(cases), "reverse": _evaluate(list(reversed(cases)))}


def falsify() -> dict:
    raw = FIXTURE.read_bytes()
    fixture = json.loads(raw)
    cases = fixture["cases"]
    encodings = {case["id"]: _canonical(case["identity"]) for case in cases}
    seeds = {key: hashlib.sha256(value.encode("ascii")).hexdigest() for key, value in encodings.items()}
    workers = []
    for setting in ("1", "2"):
        # Do not use -I/-E here: these ignore the hash-seed environment being tested.
        # Script is our own absolute file; workers load only stdlib and bundled fixtures.
        process = subprocess.run([sys.executable, "-S", "-P", "-B", str(Path(__file__).resolve()), "--worker"],
                                 capture_output=True, text=True, timeout=5,
                                 env={**os.environ, "PYTHONHASHSEED": setting,
                                      "PYTHONDONTWRITEBYTECODE": "1"})
        if process.returncode or process.stderr:
            raise RuntimeError("seed worker failed")
        workers.append(json.loads(process.stdout))
    reference = workers[0]["forward"]
    checks = {
        "manual_canonical_oracle": all(encodings[c["id"]] == c["canonical"] for c in cases),
        "fixture_identity_separation": len(set(encodings.values())) == len(cases),
        "fixture_seed_separation": len(set(seeds.values())) == len(cases),
        "actual_hash_configurations": [w["hash_seed"] for w in workers] == ["1", "2"]
            and all(w["hash_randomization"] == 1 for w in workers),
        "separate_processes": len({w["pid"] for w in workers}) == 2
            and all(w["pid"] != os.getpid() for w in workers),
        "salted_process_ablation": workers[0]["forward"]["salted"] != workers[1]["forward"]["salted"],
        "global_order_ablation": all(w["forward"]["global"] != w["reverse"]["global"] for w in workers),
    }
    for method in ("per_identity", "addressed"):
        checks[method + "_stable"] = all(w[order][method] == reference[method]
            for w in workers for order in ("forward", "reverse"))
    left, right = (next(c for c in cases if c["id"] == key) for key in fixture["delimiter_alias_pair"])
    checks["delimiter_alias_ablation"] = ("_".join(left["identity"]) == "_".join(right["identity"])
        and encodings[left["id"]] != encodings[right["id"]]
        and seeds[left["id"]] != seeds[right["id"]])
    checks["bounded_complete_draws"] = all(
        set(outputs) == set(encodings) and all(len(draws) == DRAWS
            and all(type(value) is int and 0 <= value < BOUND for value in draws)
            for draws in outputs.values())
        for w in workers for order in ("forward", "reverse") for outputs in w[order].values())
    return {"probe": "PROBE-SEED-IDENTITY-15", "synthetic": True, "held_out": False,
            "fixture_sha256": hashlib.sha256(raw).hexdigest(), "oracle": fixture["oracle"],
            "python_version": sys.version.split()[0], "tasks": len(cases), "draws_per_task": DRAWS,
            "canonical_identities": encodings, "seed_sha256": seeds, "workers": workers,
            "checks": checks,
            "decision": "reject_addressed_generator_necessity" if all(checks.values()) else "no_signal",
            "claim_ceiling": "Same-interpreter synthetic scheduling/hash-setting stability only; not statistical quality, cross-version replay, upstream reproduction, demand or breakthrough."}


if __name__ == "__main__":
    if sys.argv[1:] != ["--worker"]:
        raise SystemExit("Use project.py falsify-seeds")
    print(json.dumps(_worker(), ensure_ascii=True, sort_keys=True))
