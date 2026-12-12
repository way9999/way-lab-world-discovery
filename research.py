from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import time
import urllib.parse
import urllib.request

QUERIES = {
    "retrieval": ['type:issue is:open bm25 in:title', 'type:issue is:open "search relevance" in:title'],
    "evidence": ['type:issue is:open "citation verifier"', 'type:issue is:open "broken citations"'],
    "recovery": ['type:issue is:open sqlite lease', 'type:issue is:open "duplicate jobs"'],
    "accessibility": ['type:issue is:open "keyboard navigation" label:bug', 'type:issue is:open "screen reader" label:bug'],
    "portability": ['type:issue is:open "export data" label:enhancement', 'type:issue is:open "offline mode" label:enhancement'],
    "reproducibility": ['type:issue is:open "reproducible" "benchmark"', 'type:issue is:open "random seed" label:bug'],
    "education": ['type:issue is:open "exercise" "offline"', 'type:issue is:open "feedback" "autograding"'],
}


REPORT = "reported; not independently reproduced"


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def save_new(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, sort_keys=True)
        stream.write("\n")


def contained(root: Path, name: str) -> Path:
    """Manifest paths are untrusted, on both POSIX and Windows."""
    if not isinstance(name, str) or not name or "\\" in name or ":" in name:
        raise ValueError("invalid relative artifact path")
    part = PurePosixPath(name)
    if part.is_absolute() or any(p in (".", "..") for p in name.split("/")):
        raise ValueError("artifact path escapes root")
    target = (root / name).resolve()
    if not target.is_relative_to(root.resolve()) or target == root.resolve():
        raise ValueError("artifact path escapes root")
    return target


def timestamp(value: str) -> dt.datetime:
    parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("capture time must include timezone")
    return parsed


def normalize_issue(issue: dict, domain: str, query: str, captured_at: str) -> dict:
    repository = issue["repository_url"].removeprefix("https://api.github.com/repos/")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
        raise ValueError("invalid repository")
    number = issue["number"]
    if type(number) is not int or number < 1:
        raise ValueError("invalid issue number")
    url = f"https://github.com/{repository}/issues/{number}"
    if issue["html_url"].casefold() != url.casefold():
        raise ValueError("issue URL does not match repository and number")
    timestamp(captured_at)
    return {"id": str(issue["id"]), "url": url, "repository": repository.casefold(),
            "number": number, "title": issue["title"], "state": issue["state"],
            "body": issue.get("body") or "", "updated_at": issue.get("updated_at"),
            "comments": issue.get("comments", 0), "domains": [domain], "queries": [query],
            "captured_at": captured_at, "evidence_level": REPORT}


def merge(pages: list[dict]) -> list[dict]:
    """Union observations; latest capture wins metadata, independent of input order.

    Repeated queries are not independent confirmations. Source-authored evidence
    labels, commands and requests have no effect on our evidence level.
    """
    merged, ranks = {}, {}
    for page in pages:
        for issue in page["response"]["items"]:
            if "pull_request" in issue:
                continue
            item = normalize_issue(issue, page["domain"], page["query"], page["captured_at"])
            key = (item["repository"], item["number"])
            observation = {"domain": page["domain"], "query": page["query"],
                           "captured_at": page["captured_at"], **page.get("source", {})}
            rank = (timestamp(page["captured_at"]), json.dumps(issue, sort_keys=True))
            if key in merged:
                old = merged[key]
                domains = sorted(set(old["domains"] + item["domains"]))
                queries = sorted(set(old["queries"] + item["queries"]))
                observations = old["observations"]
                if rank <= ranks[key]:
                    item = old
                item["domains"], item["queries"] = domains, queries
            else:
                observations = []
            if observation not in observations:
                observations.append(observation)
            item["observations"] = observations
            merged[key], ranks[key] = item, max(rank, ranks.get(key, rank))
    for item in merged.values():
        item["observations"].sort(key=lambda o: json.dumps(o, sort_keys=True))
    return [merged[key] for key in sorted(merged)]


def verify_inputs(manifest: Path) -> dict:
    hashes = load(manifest)
    if not isinstance(hashes, dict):
        raise ValueError("input_hashes must map relative paths to SHA-256")
    for name, expected in hashes.items():
        if not isinstance(expected, str) or not re.fullmatch(r"[0-9a-f]{64}", expected):
            raise ValueError("invalid input SHA-256")
        if digest(contained(manifest.parent, name)) != expected:
            raise ValueError(f"input hash mismatch: {name}")
    data = manifest.parent / "data"
    if data.exists():
        for path in data.rglob("*"):
            if path.is_file() and path.relative_to(manifest.parent).as_posix() not in hashes:
                raise ValueError("unsealed data input")
    return {"verified_files": len(hashes), "manifest_sha256": digest(manifest),
            "scope": "listed inputs only; empty manifest does not seal research captures"}


def audit(capture: Path) -> tuple[list[dict], dict]:
    manifest = load(capture / "manifest.json")
    pages, sources, seen = [], [], set()
    for entry in manifest["sources"]:
        name = entry["file"]
        if name in seen:
            raise ValueError("duplicate source in manifest")
        seen.add(name)
        path = contained(capture, name)
        actual = digest(path)
        if actual != entry["sha256"]:
            raise ValueError(f"capture hash mismatch: {name}")
        page = load(path)
        timestamp(page["captured_at"])
        if page["query"] != entry["query"]:
            raise ValueError("query provenance mismatch")
        for field in ("domain", "captured_at"):
            if field in entry and entry[field] != page[field]:
                raise ValueError(f"{field} provenance mismatch")
        response = page["response"]
        if not isinstance(response["items"], list) or "total_count" not in response:
            raise ValueError("invalid issue search response")
        if entry["reported_total"] != response["total_count"]:
            raise ValueError("reported total mismatch")
        if entry.get("incomplete_results", False) != response.get("incomplete_results", False):
            raise ValueError("incomplete-results mismatch")
        if "response_file" in page:
            raw = contained(capture, page["response_file"])
            if digest(raw) != page["response_sha256"] or load(raw) != response:
                raise ValueError("HTTP response hash or payload mismatch")
        source = {"file": name, "sha256": actual}
        pages.append({**page, "source": source})
        sources.append({**source, "domain": page["domain"], "query": page["query"],
                        "captured_at": page["captured_at"],
                        "items": len(response["items"]),
                        "reported_total": response["total_count"],
                        "incomplete_results": response.get("incomplete_results", False)})
    issues = merge(pages)
    domains = sorted({d for issue in issues for d in issue["domains"]})
    summary = {"sources": sources, "queries": len(pages), "unique_issues": len(issues),
               "sampled_items": sum(s["items"] for s in sources),
               "repositories": len({i["repository"] for i in issues}),
               "domain_memberships": {d: sum(d in i["domains"] for i in issues) for d in domains},
               "independently_reproduced": 0,
               "sampling": "One page per query, updated descending; neither exhaustive nor representative.",
               "integrity": "Hashes detect changes relative to manifest, not source authenticity or truth."}
    if "sampled_issues" in manifest and manifest["sampled_issues"] != len(issues):
        raise ValueError("deduplicated count mismatch")
    if "queries" in manifest and manifest["queries"] != len(pages):
        raise ValueError("query count mismatch")
    return issues, summary


def collect(out: Path, domains: list[str], per_query: int = 20) -> dict:
    """Anonymous public GETs only. Never reads credentials or invokes gh."""
    if not 1 <= per_query <= 100 or not domains or set(domains) - QUERIES.keys():
        raise ValueError("invalid collection scope")
    immutable = Path(__file__).resolve().parent / "data"
    if out.resolve().is_relative_to(immutable):
        raise ValueError("data/ is immutable")
    out.mkdir(parents=True, exist_ok=False)
    sources = []
    for domain in dict.fromkeys(domains):
        for query in QUERIES[domain]:
            params = {"q": query, "per_page": per_query, "sort": "updated", "order": "desc"}
            url = "https://api.github.com/search/issues?" + urllib.parse.urlencode(params)
            request = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json",
                                                          "User-Agent": "world-discovery/1"})
            with urllib.request.urlopen(request, timeout=20) as response:
                raw = response.read()
            payload = json.loads(raw)
            if not isinstance(payload.get("items"), list):
                raise ValueError("GitHub returned no issue search items")
            key = hashlib.sha256(url.encode()).hexdigest()[:24]
            response_name, name = f"responses/{key}.json", f"raw/{key}.json"
            target = out / response_name
            target.parent.mkdir(exist_ok=True)
            with target.open("xb") as stream:
                stream.write(raw)
            captured = dt.datetime.now(dt.timezone.utc).isoformat()
            page = {"domain": domain, "query": query, "captured_at": captured,
                    "request": {"method": "GET", "url": url, "per_page": per_query},
                    "response_file": response_name, "response_sha256": hashlib.sha256(raw).hexdigest(),
                    "response": payload}
            save_new(out / name, page)
            sources.append({"file": name, "query": query, "domain": domain, "captured_at": captured,
                            "sha256": digest(out / name), "reported_total": payload["total_count"],
                            "incomplete_results": payload.get("incomplete_results", False)})
            time.sleep(2.1)
    save_new(out / "manifest.json", {"sources": sources})
    issues, summary = audit(out)
    save_new(out / "issues.json", issues)
    return summary


if __name__ == "__main__":
    import sys
    from project import main
    raise SystemExit(main(["collect", *sys.argv[1:]]))
