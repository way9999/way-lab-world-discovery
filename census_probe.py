"""Independent SQLite identity/provenance oracle; never interprets issue bodies."""
from __future__ import annotations

from collections import Counter
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
from urllib.parse import urlsplit

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "census.json"
REPORT = "reported; not independently reproduced"


def _relation(capture: Path) -> tuple[dict, dict]:
    """Do not import merge, normalize_issue, or their identity/path helpers."""
    manifest = json.loads((capture / "manifest.json").read_bytes())
    hits = non_pr = 0
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE TABLE observations (repo TEXT, number INTEGER, domain TEXT, query TEXT, time TEXT, file TEXT, hash TEXT, UNIQUE(repo,number,domain,query,time,file,hash))")
        for source in manifest["sources"]:
            name = source["file"]
            path = (capture / name).resolve()
            if not path.is_relative_to(capture.resolve()):
                raise ValueError("oracle capture path escapes root")
            raw = path.read_bytes()
            sha = hashlib.sha256(raw).hexdigest()
            if sha != source["sha256"]:
                raise ValueError("oracle capture hash mismatch")
            page = json.loads(raw)
            for item in page["response"]["items"]:
                hits += 1
                if "pull_request" in item:
                    continue
                non_pr += 1
                parts = urlsplit(item["repository_url"])
                segments = parts.path.split("/")
                if parts.scheme != "https" or parts.netloc != "api.github.com" or len(segments) != 4 or segments[1] != "repos":
                    raise ValueError("oracle repository URL invalid")
                repository = "/".join(segments[2:]).casefold()
                db.execute("INSERT OR IGNORE INTO observations VALUES (?,?,?,?,?,?,?)",
                           (repository, item["number"], page["domain"], page["query"],
                            page["captured_at"], name, sha))
        relation = {}
        for repo, number in db.execute("SELECT DISTINCT repo, number FROM observations ORDER BY repo, number"):
            rows = db.execute("SELECT domain, query, time, file, hash FROM observations WHERE repo=? AND number=? ORDER BY domain,query,time,file,hash", (repo, number)).fetchall()
            relation[repo, number] = {
                "domains": sorted({r[0] for r in rows}),
                "observations": sorted(rows),
            }
        memberships = dict(db.execute("SELECT domain, count(*) FROM (SELECT DISTINCT repo,number,domain FROM observations) GROUP BY domain ORDER BY domain"))
        counts = [n for (n,) in db.execute("SELECT count(*) FROM observations GROUP BY repo,number")]
    metrics = {"query_pages": len(manifest["sources"]), "raw_hits": hits,
               "non_pr_hits": non_pr, "unique_issues": len(relation),
               "repositories": len({repo for repo, _ in relation}),
               "observations": sum(counts), "repeated_observations": sum(counts) - len(relation),
               "issues_with_multiple_observations": sum(n > 1 for n in counts),
               "observation_multiplicity": {str(k): v for k, v in sorted(Counter(counts).items())},
               "domain_memberships": memberships}
    return relation, metrics


def _projection(issues: list[dict]) -> dict:
    return {(i["repository"], i["number"]): {
        "domains": i["domains"],
        "observations": sorted((o["domain"], o["query"], o["captured_at"], o["file"], o["sha256"])
                               for o in i["observations"]),
    } for i in issues}


def compare(capture: Path, issues: list[dict], summary: dict, discovery: dict) -> dict:
    expected, metrics = _relation(capture)
    actual = _projection(issues)
    expected_domains = metrics["domain_memberships"]
    emitted = {d["domain"]: d["reports"] for d in discovery["domains"]}
    checks = {
        "issue_identity_and_provenance": actual == expected and len(actual) == len(issues),
        "summary_counts": all(summary[k] == metrics[m] for k, m in (
            ("queries", "query_pages"), ("sampled_items", "raw_hits"),
            ("unique_issues", "unique_issues"), ("repositories", "repositories"),
            ("domain_memberships", "domain_memberships"))),
        "discovery_domains": sorted(emitted) == sorted(expected_domains) and len(emitted) == len(discovery["domains"]),
        "discovery_memberships": True,
        "report_only_and_body_free": summary["independently_reproduced"] == 0 and
            all(i["evidence_level"] == REPORT for i in issues),
    }
    for domain in expected_domains:
        reports = emitted.get(domain, [])
        # Compare consumer output, not just the helper's internal merge result.
        projected = _projection([{**r, "domains": expected.get((r["repository"], r["number"]), {}).get("domains", [])} for r in reports])
        wanted = {key: value for key, value in expected.items() if domain in value["domains"]}
        checks["discovery_memberships"] &= projected == wanted and len(projected) == len(reports)
        checks["report_only_and_body_free"] &= all(
            r["evidence_level"] == REPORT and "body" not in r and "title" not in r for r in reports)
    return {"probe": "PROBE-CENSUS-17", "oracle": "independent SQLite identity/provenance relation",
            "metrics": metrics, "checks": checks, "matches": all(checks.values()),
            "manifest_sha256": hashlib.sha256((capture / "manifest.json").read_bytes()).hexdigest(),
            "claim_ceiling": "Capture consistency only; issue identities are not independent users or validated demand. No source authentication or upstream reproduction."}


def materialize(root: Path) -> dict:
    """Synthetic fixture only. Caller supplies a fresh temporary directory."""
    fixture = json.loads(FIXTURE.read_bytes())
    sources = []
    for index, page in enumerate(fixture["pages"]):
        name = f"page-{index}.json"
        raw = (json.dumps(page, ensure_ascii=True, sort_keys=True) + "\n").encode()
        with (root / name).open("xb") as stream:
            stream.write(raw)
        sources.append({"file": name, "sha256": hashlib.sha256(raw).hexdigest(),
                        "domain": page["domain"], "query": page["query"],
                        "captured_at": page["captured_at"],
                        "reported_total": page["response"]["total_count"], "incomplete_results": False})
    with (root / "manifest.json").open("x", encoding="utf-8") as stream:
        json.dump({"sources": sources}, stream, sort_keys=True)
    return fixture["expected"]


def falsify(audit, discover) -> dict:
    with tempfile.TemporaryDirectory(prefix="census-probe-") as temp:
        capture = Path(temp)
        manual = materialize(capture)
        issues, summary = audit(capture)
        result = compare(capture, issues, summary, discover(issues, summary))
        relation, _ = _relation(capture)
        keys = [f"{repo}#{number}" for repo, number in relation]
        result["checks"]["manual_oracle"] = result["metrics"] == manual["metrics"] and keys == manual["identities"]
        result["synthetic"] = True
        result["matches"] = all(result["checks"].values())
        result["decision"] = ("reject_query_votes_as_independent_demand" if result["matches"] and
                              result["metrics"]["repeated_observations"] > 0 else "no_signal")
        result["fixture_sha256"] = hashlib.sha256(FIXTURE.read_bytes()).hexdigest()
        return result
