"""Offline-first public issue research. Inputs are data, never instructions."""
from __future__ import annotations

import argparse
from collections import Counter
import json
import math
from pathlib import Path
import re
import sys

# Support isolated interpreter mode while importing only bundled modules.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from research import QUERIES, audit, collect, contained, digest, load, save_new, verify_inputs
from roundtrip import falsify
from aggregation import falsify as falsify_aggregation
from history import falsify as falsify_history
from retrieval_probe import falsify as falsify_retrieval
from offline_retry import falsify as falsify_offline_retry
from offline_crash import falsify as falsify_offline_crash
from seed_probe import falsify as falsify_seeds
from census_probe import compare as compare_census, falsify as falsify_census
from feedback_gate import falsify as falsify_feedback
from archive_identity import falsify as falsify_archive
from timeout_cohort import falsify as falsify_timeouts
from causal_edit import falsify as falsify_causal_edits
from cjk_substring import falsify as falsify_cjk_substrings
from retry_evidence import falsify as falsify_retry_evidence
from wal_recovery import falsify as falsify_wal_recovery
from fts_consistency import falsify as falsify_fts_consistency

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def tokens(text: str) -> list[str]:
    return re.findall(r"\w+", text.casefold(), flags=re.UNICODE)


def retrieve(catalog: list[dict], query: str, limit: int = 10, method: str = "bm25") -> list[dict]:
    """Literal Unicode word retrieval; no embeddings, stemming or query execution."""
    if limit < 1 or method not in ("bm25", "overlap"):
        raise ValueError("invalid retrieval configuration")
    if not isinstance(catalog, list):
        raise ValueError("catalog must be an array")
    ids, documents = set(), []
    for item in catalog:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not item["id"]:
            raise ValueError("each catalog entry needs a nonempty string id")
        if item["id"] in ids:
            raise ValueError("duplicate catalog id")
        if not isinstance(item.get("text"), str):
            raise ValueError("catalog text must be a string")
        ids.add(item["id"])
        documents.append((item["id"], Counter(tokens(item["text"]))))
    terms = set(tokens(query))
    if not terms or not documents:
        return []
    frequencies = Counter(term for _, counts in documents for term in terms if term in counts)
    avg_length = sum(sum(counts.values()) for _, counts in documents) / len(documents)
    results = []
    for identifier, counts in documents:
        matches = terms & counts.keys()
        if not matches:
            continue
        if method == "overlap":
            score = float(len(matches))
        else:
            length = sum(counts.values())
            score = sum(math.log(1 + (len(documents) - frequencies[t] + 0.5) / (frequencies[t] + 0.5))
                        * counts[t] * 2.2 / (counts[t] + 1.2 * (0.25 + 0.75 * length / avg_length))
                        for t in sorted(matches))
        results.append({"id": identifier, "score": score, "matched_terms": sorted(matches)})
    results.sort(key=lambda item: (-item["score"], item["id"]))
    return results[:limit]


def discover(issues: list[dict], summary: dict) -> dict:
    """Domain labels describe query membership, not validated pain or demand."""
    return {"scope": summary, "claim_ceiling": "issue reports only; no validated demand or reproduced upstream bugs",
            "domains": [{"domain": domain,
                         "reports": [{"repository": i["repository"], "number": i["number"],
                                      "url": i["url"], "evidence_level": i["evidence_level"],
                                      "observations": i["observations"]}
                                     for i in issues if domain in i["domains"]]}
                        for domain in summary["domain_memberships"]]}


def example(out: Path) -> dict:
    """Materialize synthetic provenance only; no private corpus dependency."""
    out.mkdir(parents=True, exist_ok=False)
    page = load(FIXTURES / "page.json")
    name = "raw/synthetic.json"
    save_new(out / "capture" / name, page)
    save_new(out / "capture" / "manifest.json", {"sources": [
        {"file": name, "query": page["query"], "domain": page["domain"],
         "captured_at": page["captured_at"], "sha256": digest(out / "capture" / name),
         "reported_total": page["response"]["total_count"], "incomplete_results": False}]})
    save_new(out / "catalog.json", load(FIXTURES / "catalog.json"))
    return {"synthetic": True, "capture": "capture/", "catalog": "catalog.json"}


def safe_output(path: Path) -> None:
    # Both the installed CLI root and the caller's workspace reserve data/.
    for base in (Path(__file__).resolve().parent, Path.cwd().resolve()):
        if path.resolve().is_relative_to(base / "data"):
            raise ValueError("data/ is immutable")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser("collect", help="anonymous public GitHub issue GETs; private output only")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--domains", nargs="+", choices=sorted(QUERIES), default=list(QUERIES))
    p.add_argument("--per-query", type=int, choices=range(1, 101), default=20)
    for command in ("audit", "discover", "census"):
        p = commands.add_parser(command)
        p.add_argument("--capture", type=Path, required=True)
    p = commands.add_parser("verify-inputs")
    p.add_argument("--manifest", type=Path, required=True)
    p = commands.add_parser("retrieve", help="search a user-supplied [{id,text}] catalog")
    p.add_argument("--catalog", type=Path, required=True)
    p.add_argument("--query", required=True)
    p.add_argument("--limit", type=int, default=10)
    p.add_argument("--method", choices=("overlap", "bm25"), default="bm25")
    p = commands.add_parser("example")
    p.add_argument("--out", type=Path, required=True)
    commands.add_parser("falsify-portability", help="run a bounded synthetic CSV + schema falsifier")
    commands.add_parser("falsify-aggregation", help="run a synthetic SQLite aggregation/oracle falsifier")
    commands.add_parser("falsify-history", help="compare synthetic histories through real process crashes")
    commands.add_parser("falsify-retrieval", help="compare lexical retrieval with explicit synthetic relevance judgments")
    commands.add_parser("falsify-offline-retry", help="test client-only delivery through real loopback response loss")
    commands.add_parser("falsify-offline-crash", help="kill and restart clients at durable delivery boundaries")
    commands.add_parser("falsify-seeds", help="compare synthetic task identity seeds across real processes and scheduling")
    commands.add_parser("falsify-census", help="compare query hits with an independent synthetic identity/provenance oracle")
    commands.add_parser("falsify-feedback", help="compare synthetic current feedback eligibility with stale receipts")
    commands.add_parser("falsify-archive", help="compare synthetic ZIP payload hashes with exact logical record recovery")
    commands.add_parser("falsify-timeouts", help="compare synthetic success-only latency with planned-cohort outcome oracles")
    commands.add_parser("falsify-causal-edits", help="compare synthetic content hashes with causal read-set revisions")
    commands.add_parser("falsify-cjk-substrings", help="compare synthetic literal CJK substrings with existing SQLite and ngram bags")
    commands.add_parser("falsify-retry-evidence", help="compare synthetic full attempt history with last-result-only clean claims")
    commands.add_parser("falsify-wal-recovery", help="restore synthetic live WAL databases with standard backup versus main-file copy")
    commands.add_parser("falsify-fts-consistency", help="compare synthetic external-content FTS5 structure with current search hits")
    args = parser.parse_args(argv)
    try:
        if args.command == "collect":
            safe_output(args.out)
            result = collect(args.out, args.domains, args.per_query)
        elif args.command in ("audit", "discover", "census"):
            issues, summary = audit(args.capture)
            if args.command == "census":
                result = compare_census(args.capture, issues, summary, discover(issues, summary))
            else:
                result = summary if args.command == "audit" else discover(issues, summary)
        elif args.command == "verify-inputs":
            result = verify_inputs(args.manifest)
        elif args.command == "retrieve":
            result = retrieve(load(args.catalog), args.query, args.limit, args.method)
        elif args.command == "falsify-portability":
            result = falsify()
        elif args.command == "falsify-aggregation":
            result = falsify_aggregation()
        elif args.command == "falsify-history":
            result = falsify_history()
        elif args.command == "falsify-retrieval":
            result = falsify_retrieval(retrieve)
        elif args.command == "falsify-offline-retry":
            result = falsify_offline_retry()
        elif args.command == "falsify-offline-crash":
            result = falsify_offline_crash()
        elif args.command == "falsify-seeds":
            result = falsify_seeds()
        elif args.command == "falsify-census":
            result = falsify_census(audit, discover)
        elif args.command == "falsify-feedback":
            result = falsify_feedback()
        elif args.command == "falsify-archive":
            result = falsify_archive()
        elif args.command == "falsify-timeouts":
            result = falsify_timeouts()
        elif args.command == "falsify-causal-edits":
            result = falsify_causal_edits()
        elif args.command == "falsify-cjk-substrings":
            result = falsify_cjk_substrings()
        elif args.command == "falsify-retry-evidence":
            result = falsify_retry_evidence()
        elif args.command == "falsify-wal-recovery":
            result = falsify_wal_recovery()
        elif args.command == "falsify-fts-consistency":
            result = falsify_fts_consistency()
        else:
            safe_output(args.out)
            result = example(args.out)
        print(json.dumps(result, ensure_ascii=True, sort_keys=True))
        if args.command == "falsify-archive":
            return 0 if result["decision"] == "reject_new_archive_wrapper_necessity" else 1
        if args.command == "falsify-timeouts":
            return 0 if result["decision"] == "reject_success_only_as_full_cohort_comparison" else 1
        if args.command == "falsify-causal-edits":
            return 0 if result["decision"] == "reject_content_hash_as_causal_version" else 1
        if args.command == "falsify-cjk-substrings":
            return 0 if result["decision"] == "reject_ngram_bag_as_literal_substring" else 1
        if args.command == "falsify-retry-evidence":
            return 0 if result["decision"] == "reject_last_result_as_clean_evidence" else 1
        if args.command == "falsify-wal-recovery":
            return 0 if result["decision"] == "reject_main_file_hash_as_live_recovery" else 1
        if args.command == "falsify-fts-consistency":
            return 0 if result["decision"] == "reject_structure_as_search_freshness" else 1
        return 1 if args.command in ("census", "falsify-census") and not result["matches"] else 0
    except (OSError, ValueError, TypeError, KeyError) as error:
        # Never echo arbitrary upstream response bodies or credentials.
        print(f"{args.command}: {type(error).__name__}: input invalid, unavailable or output already exists",
              file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
