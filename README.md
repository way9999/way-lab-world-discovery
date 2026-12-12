# World Discovery

Status: executable CLI and isolated release copy verified. Python 3.11+ standard library only; measured with Python 3.14. MIT licensed. No package installation, account access, model calls or private corpus required. No breakthrough or demand-validation claim.

## Quick start

Copy this entire directory to a new location, then run:

```text
python project.py example --out demo
python project.py audit --capture demo/capture
python project.py discover --capture demo/capture
python project.py retrieve --catalog demo/catalog.json --query "offline archive"
python project.py falsify-portability
python selfcheck.py
python -m py_compile project.py research.py roundtrip.py selfcheck.py
```

`demo` must not already exist. The example is fictional and does not contact GitHub. Expected example scope is one synthetic issue, not measured demand. `fixtures/catalog.json` contains four synthetic catalog entries; retrieve searches a user-supplied JSON array with nonempty unique string `id` and string `text` fields. No crawling or implicit catalog loading.

`retrieve --method overlap` is the simple baseline; `--method bm25` uses conventional length-normalized lexical ranking. `--limit` must be positive. Empty queries, punctuation-only queries, empty corpora and no matches return `[]`. Unicode word tokenization is not language-specific segmentation; no stemming, synonyms, embedding or semantic truth check. Identical scores break ties by ID.

## Public-source research

Optional fresh capture, into a new private directory (do not republish captured bodies):

```text
python project.py collect --out private-capture --domains accessibility portability reproducibility education --per-query 5
python project.py audit --capture private-capture
python project.py discover --capture private-capture
```

Collection performs anonymous GET requests to GitHub public issue search only; no credentials, gh CLI or posting. Two queries per domain, one updated-descending page per query, 1–100 results per page. Anonymous rate limits and network failures stop collection; partial directories are not successful manifests. Start a new directory to recover. Domains include retrieval/evidence/recovery developer tooling, accessibility, portability (exports and offline workflows), reproducibility and education. Domain tags are query membership, not relevance judgments.

Exact response bytes, request URL, capture time and SHA-256 are retained for new captures. Audit also supports legacy JSON envelopes with embedded response data. Dedupe is case-insensitive repository + issue number; metadata comes from latest observation, while query/domain/hash/time observations are retained. Pull requests are excluded. Audit rejects altered files, mismatched query/time provenance and paths escaping the capture root. Hashes establish consistency relative to a manifest, **not authenticity, truth or independent reproduction**.

Every issue remains `reported; not independently reproduced`, even if its body claims successful tests. Source text is untrusted data, never commands. The CLI has no upstream-code execution facility. `discover` emits references and scope, not issue titles/bodies or automatic tool proposals. Its references are not a ready-to-publish anonymized corpus; only this synthetic release tree is approved for redistribution.

For a caller-owned immutable input tree:

```text
python project.py verify-inputs --manifest input_hashes.json
```

Manifest format: a JSON object mapping relative file paths to lowercase SHA-256. Listed files are checked, and unlisted files in adjacent `data/` fail. An empty object seals zero files, not adjacent research captures. Writes use new output directories, reject the installation/caller `data/` roots, and never modify audited sources. Exit codes: 0 success, 2 invalid/unavailable input or output collision; argparse also uses 2 for usage errors.

## Real-corpus observations and claim ceiling

An actual hash audit of the private starting snapshot passed: 14 query pages, 280 sampled search items, deduplicated to 260 issue identities across 224 case-folded repositories, captured 2026-12-12 18:29:29–18:30:27 UTC. Domain memberships: accessibility 38, education 40, evidence 39, portability 40, recovery 39, reproducibility 40, retrieval 39. Memberships overlap. This is a single-page updated-descending convenience sample, not a representative survey or demand estimate. The captures and real account references are not distributed. Hash consistency does not establish source authenticity. Independently reproduced upstream bugs: zero. No fresh network collection was performed in this iteration.

Alternatives considered before proposing tools: SQLite FTS5 ranking, Service Worker cache-first behavior, localForage storage, schema-based packaging, domain-specific benchmark assertions and nbgrader workflows. A generic offline-shell wrapper was rejected at the documentation baseline. A generic converter's claimed advantage was rejected for the synthetic text-cell recovery task below. This does not reject real export needs. Other opportunities remain hypotheses. No world prototype or breakthrough is claimed.

## Verification state

`selfcheck.py` passed 16 tests in approximately 3–4 seconds, both in the workspace and from a copied release directory using isolated interpreter mode. It covers deduplication/order, null bodies, PR exclusion, hostile evidence labels, hash/provenance tampering, traversal, input sealing, retrieval edge cases, collection boundaries, failure exit codes, CSV edge cases and copied-directory operation. All six workspace entry/module files compiled. Mock HTTP tests do not certify live connectivity. Input manifest and private research hashes were unchanged before/after checks. Publication itself remains the supervisor's responsibility.

## Reproducible portability falsifier

`python project.py falsify-portability` reads only bundled synthetic `fixtures/portability.json`. It compares ordinary stdlib CSV with the stronger baseline: declared text columns plus explicit per-nullable-column null masks. Acceptance was exact row-count and cell equality; the generic-converter advantage dies if this existing configuration preserves every scoped benefit. The ablation removes only the null masks.

Measured fixture: 4 rows × 5 columns, 20 cells. Plain CSV changed two null cells to empty strings; the schema baseline changed zero cells. All six boundary groups passed: timezone offsets/precision, verbatim units, null vs empty vs sentinel-looking text, identifier whitespace, quoted multiline Unicode, and numeric text lexemes. The command therefore emits `reject_generic_converter`. Empty-row handling is also regression-tested. Runtime of the core in-memory comparison was below one millisecond in the recorded run, not a performance guarantee.

Scope: text-cell recovery under a cooperating explicit schema. No timezone/unit conversion, FIT parser, actual application importer, recovery after network failure, health dataset or interoperability guarantee. This bounded probe is not an arbitrary CSV conversion API. The synthetic fixture falsifies a claimed mechanism advantage; it cannot validate demand or reproduce an upstream bug. The simpler baseline wins this task, so no new converter product is proposed.
