# World Discovery

Status: executable CLI with 43 synthetic consumer checks. Latest private challenge independently checks a copied auditor's claim/source incidence graphs with a relational oracle; this release retains its original offline fixtures and commands. Python 3.11+ standard library only; measured with Python 3.14. MIT licensed. No package installation, account access, model calls or private corpus required. No breakthrough or demand-validation claim.

## Quick start

Copy this entire directory to a new location, then run:

```text
python project.py example --out demo
python project.py audit --capture demo/capture
python project.py discover --capture demo/capture
python project.py retrieve --catalog demo/catalog.json --query "offline archive"
python project.py falsify-portability
python project.py falsify-aggregation
python project.py falsify-history
python project.py falsify-retrieval
python project.py falsify-offline-retry
python project.py falsify-offline-crash
python project.py falsify-seeds
python project.py falsify-census
python project.py falsify-feedback
python project.py falsify-archive
python project.py falsify-timeouts
python project.py falsify-causal-edits
python project.py falsify-cjk-substrings
python project.py falsify-retry-evidence
python project.py falsify-wal-recovery
python project.py falsify-fts-consistency
python selfcheck.py
python -m py_compile project.py research.py roundtrip.py aggregation.py history.py retrieval_probe.py offline_retry.py offline_crash.py seed_probe.py census_probe.py feedback_gate.py archive_identity.py timeout_cohort.py causal_edit.py selfcheck.py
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

Alternatives considered before proposing tools: SQLite FTS5 ranking, Service Worker cache-first behavior, localForage storage, schema-based packaging, domain-specific benchmark assertions and nbgrader workflows. A generic offline-shell wrapper was rejected at the documentation baseline. A generic converter's claimed advantage was rejected for the synthetic text-cell recovery task below. The synthetic aggregation probe also rejects a scoped generic-verifier proposal when ordinary normalization and domain assertions suffice. This does not reject real export or reproducibility needs. Other opportunities remain hypotheses. No world prototype or breakthrough is claimed.

## Verification state

`selfcheck.py` has 43 offline tests, retaining historical consumer assertions and adding FTS5 synchronization and failed-oracle/CLI regressions. Process-heavy probes run once in an exact isolated release copy, with their actual results shared by detailed and release assertions. History, response-loss, nine actual client kills, process/order seed checks and all historical consumer assertions remain. Mock collection does not certify live connectivity. Historical measurements below apply only to their recorded executions; current acceptance is recorded with the current iteration artifacts.

The current default entry overlaps four independent process-heavy probes using two worker threads. Each still runs once in its own subprocess with independent temporary stores; failed futures are retained rather than retried by later consumer assertions. All 39 tests, nine client kills, five history exits, response-loss scenarios, seed configurations, output assertions and original per-process deadlines remain. A previously reported supervisor timeout passed on exact local replay; this scheduling change reduces serial waiting but does not establish that timeout's cause or guarantee latency on other machines.

## Reproducible portability falsifier

`python project.py falsify-portability` reads only bundled synthetic `fixtures/portability.json`. It compares ordinary stdlib CSV with the stronger baseline: declared text columns plus explicit per-nullable-column null masks. Acceptance was exact row-count and cell equality; the generic-converter advantage dies if this existing configuration preserves every scoped benefit. The ablation removes only the null masks.

Measured fixture: 4 rows × 5 columns, 20 cells. Plain CSV changed two null cells to empty strings; the schema baseline changed zero cells. All six boundary groups passed: timezone offsets/precision, verbatim units, null vs empty vs sentinel-looking text, identifier whitespace, quoted multiline Unicode, and numeric text lexemes. The command therefore emits `reject_generic_converter`. Empty-row handling is also regression-tested. Runtime of the core in-memory comparison was below one millisecond in the recorded run, not a performance guarantee.

Scope: text-cell recovery under a cooperating explicit schema. No timezone/unit conversion, FIT parser, actual application importer, recovery after network failure, health dataset or interoperability guarantee. This bounded probe is not an arbitrary CSV conversion API. The synthetic fixture falsifies a claimed mechanism advantage; it cannot validate demand or reproduce an upstream bug. The simpler baseline wins this task, so no new converter product is proposed.

## Reproducible scientific-aggregation falsifier

`python project.py falsify-aggregation` uses only self-authored `fixtures/aggregation.json` and in-memory SQLite; it never executes issue-supplied code. Six cases have hand-counted expected summaries, independent of the implementation: integer booleans, textual booleans, mixed supported forms, missing/all-null groups, empty input and distinct per-group rates. Seven unsupported values must raise rather than silently become false. Exact supported forms are integer/Python boolean 0/1 and text `true`, `false`, `0`, `1`; null is missing and excluded from the denominator. This is an illustrative declared contract, not a universal lexical policy.

Strongest baseline: explicit import normalization plus ordinary domain-authored group assertions. Ablation: run exactly the same SQLite AVG without normalization. SQLite converts nonnumeric boolean text to zero during AVG; a successful query is not evidence of a correct scientific result. The baseline is compared to fixture expectations, not to another call of its own normalizer.

Designed adversarial case: reverse six binary labels, preserving group sizes, nonmissing counts, range checks and global rate 1/2. Expected group rates 1/3 and 2/3 become 2/3 and 1/3. A domain-blind count/range guard accepts; a per-group oracle rejects. This shows the tested generic guard lacks domain meaning, not that all generic validation is impossible. This counterexample is not held-out demand evidence.

Pre-registered decision: emit `reject_generic_benchmark_verifier` only if all six baseline cases match the manual oracle, removing normalization changes an answer, all seven unsupported values fail, and the counterexample preserves the global rate while evading the generic guard and failing the domain oracle. Otherwise emit `no_signal`. The CLI includes each actual/expected summary, checks and SQLite version. Consumer ownership of an oracle provides no measured advantage over ordinary domain tests in this scope, so no new verifier product is proposed.

Limits: synthetic data only; no upstream bug reproduction, scientific dataset, elapsed-time/memory-limit verification, universal semantic verifier, blind validation, cross-domain transfer or demand claim. The public corpus measurements above remain scoped research observations, not conclusions from these synthetic fixtures.

## Independent challenge boundary

A separate private-workspace challenge exercised a copied evidence auditor, not this release CLI: 86 self-authored synthetic cases (38 valid, 48 corrupt; including 32 fixed-seed quote pairs). It observed two valid-JSONL false positives, one unbound-metadata substitution accepted as complete, and two malformed-input crashes. Those measurements concern only that copied implementation and exercised inputs, not this CLI's accuracy, real-corpus correctness or demand. Reproduction artifacts and target code are deliberately not included in this release. The current synthetic selfcheck and isolated-copy commands above remain the release acceptance checks; no breakthrough is claimed.

## Reproducible education-history falsifier

`python project.py falsify-history` compares two single-writer mechanisms against manually enumerated synthetic histories in `fixtures/history.json`: authoritative atomic JSON per run plus a rebuildable index, versus an LF-committed append ledger that repairs incomplete tails. SQLite transactions are another existing alternative, not benchmarked here. This module is a bounded experiment, not a general persistence API or account-integrated grading tool.

Measured scope: three synthetic runs including null/empty feedback, multiline Unicode and Unicode line separators. Both mechanisms pass empty history, reversed arrival, byte-preserving exact replay and conflicting-ID rejection without mutation. Five actual subprocesses call `os._exit(73)` after fsynced writes: partial temporary record, replaced authoritative record, partial temporary index, partial ledger append and complete ledger append. Each returns the exact predeclared one/two-run history and then all three runs after replay and continuation, without duplicates. The ordinary baseline reconstructs missing/stale indexes. Removing ledger tail repair produces a corrupt complete record when another event is appended.

The pre-registered decision is `reject_append_only_ledger_necessity` only when every baseline and candidate check passes; otherwise the output investigates a baseline limitation or returns `no_signal`. The strongest configured baseline already meets this task, so no new ledger product is justified. Output includes each actual/expected history, crash exit code and checks. The synthetic probe does not validate demand or independently reproduce a classroom issue.

Limits: real process termination, not hardware power failure, directory-fsync durability, concurrent writers, arbitrary disk corruption, performance at scale or universal store correctness. No issue-supplied code, accounts, network or external services are involved.

### Updated copied-auditor challenge

A later private challenge loaded an updated copied auditor, using 119 independent synthetic cases: 54 valid and 65 corrupt, including 40 fixed-seed exact/absent-quote pairs. Observed false positives: 44/54 (six deterministic Unicode framing cases and 38 random valid quotations); missed corruptions: 2/65 (unbound metadata and an invalid URL port); crashes: zero. All 40 random corruptions were detected. All cases exercised the API; ten representative cases also exercised the actual CLI. JSONL record framing and quoted-file line framing were independently checked against LF-delimited bytes, not the target's Unicode splitlines behavior.

Four observed categories: valid JSON strings split at Unicode separators; exact quotations split at Unicode/control separators; substituted unbound metadata marked complete; nonnumeric HTTP(S) port accepted. Previously reported NUL/oversized-locator/blob-alias cases were rejected correctly in this copy; a deeply nested valid unused JSON field passed. One initial CLI-heavy harness execution timed out; the completed run retained full API coverage with representative CLI checks. The target tree and its 175 manifest entries remained unchanged. These are copied-target results, not defects or accuracy measurements of this release, demand evidence, truth certification or a breakthrough. Target code, real captures and private reproduction data remain excluded from this bundle.

## Synthetic retrieval oracle and falsifier

`python project.py falsify-retrieval` compares overlap, conventional BM25, SQLite FTS5 and an all-query-terms eligibility candidate. `fixtures/retrieval.json` supplies eight fictional documents and twelve manually specified judgments: eight answerable queries (nine relevant document judgments) and four no-answer queries. IDs are the oracle, not scores. This designed set is not held-out data, independent user relevance or demand validation. No ranker weights were tuned on it.

The strongest executable baseline is ordinary FTS5, literal quoted tokens joined with OR, unicode61 with diacritic removal disabled, BM25 and ID tie-break. FTS5 must be available in Python's SQLite; absence fails explicitly, with no fallback. The candidate changes eligibility, requiring every distinct query token in one document before BM25 ordering. Prediction: better abstention for unrelated concept mixtures but potential loss of relevant partial-vocabulary documents. Reject as a general replacement if any relevant document is lost relative to FTS5 or abstention does not improve. Otherwise retain only a scoped hypothesis, never a product or breakthrough claim.

Observed: overlap, BM25 and FTS5 each recovered 9/9 relevant judgments and correctly abstained on 1/4 no-answer cases. Strict eligibility recovered 8/9 and correctly abstained on 4/4. `experiment-guide` is relevant to `repeatable experiment` but lacks one literal word. All implemented invariants passed and the command emitted `reject_all_terms_as_general_replacement`. Output includes per-case rankings/hits, denominators, fixture SHA-256 and SQLite version; it exercises empty/punctuation/no-match queries, catalog reversal (including FTS insertion order), result bounds and a literal positive control. No issue bodies, real accounts, private catalog or third-party source code are bundled.

The 22-test selfcheck passed both in the workspace and from an exact isolated copy; all nine workspace entry/module files compiled. These checks establish the exercised behavior only, not universal ranking quality or demand. Next evidence should be caller-supplied judgments withheld from mechanism design, not more rules tailored to this synthetic set.

## Copied-auditor line protocol challenge (iteration 10)

A subsequent private challenge exercised a newer read-only copied target with 71 synthetic cases: 25 valid, 45 corrupt and one expected-incomplete metadata case. An independent LF-byte line oracle observed 16/25 false positives and 16/45 missed corruptions, with zero crashes; the incomplete case passed. These include eight fixed-seed random triples. Unicode/control separators U+2028/U+2029/NEL/VT/FF/FS/GS/RS caused both exact quotes to be rejected and displaced LF locators to be accepted as complete. Five actual CLI calls agreed with API output; all 175 target manifest entries and the complete target tree remained unchanged.

Prior JSONL Unicode, unbound metadata and invalid-port regressions passed in that target version. The initial larger random attempt timed out before complete measurements and is excluded. Results concern the exercised copied target under the explicit LF/CRLF line protocol, not this release CLI, real-corpus accuracy, truth, demand or novelty. No copied target code, captures or private challenge corpus is shipped here. The existing 22-test synthetic release suite remains intact; publication is performed only by the external supervisor.

## Local-first response-loss falsifier (iteration 11)

`python project.py falsify-offline-retry` uses only `fixtures/offline_retry.json`, temporary SQLite files and a real HTTP server bound to IPv4 loopback on an ephemeral port. No external service, proxy discovery, redirects or issue code. This is a bounded experiment, not a reusable delivery API. Permission to bind a local socket is required; failure is explicit.

Strong baseline: ordinary durable SQLite outbox and receiver-side operation-key/payload/effect binding in one transaction. Compare client-only acknowledgement after success (receiver unchanged) and acknowledgement before sending. Existing alternatives: [SQLite transactions](https://www.sqlite.org/lang_transaction.html) and [HTTP idempotency, RFC 9110 section 9.2.2](https://www.rfc-editor.org/rfc/rfc9110#section-9.2.2). POST here has an explicit receiver contract; POST is not inherently idempotent.

Four deterministic scenarios per mechanism: normal delivery; connection closes before receiver commit; receiver commits then closes without a response; success arrives but local acknowledgement is skipped. Reopening the disk outbox and retrying tests effect multiplicities and exact payloads including null, multiline text and a Unicode separator. The manual oracle also checks first-cut effect/pending counts and transport outcome. Controls: same key reuses its receipt, changed payload under that key returns 409 without mutation, distinct keys with identical payload cause two effects, empty queues send no requests.

Only if every oracle passes, the baseline delivers exactly one effect, and client-only approaches duplicate or lose an effect, emit `reject_client_only_exactly_once`; otherwise `no_signal`. This falsifies the scoped candidate advantage, not proposes another retry wrapper. The updated selfcheck has 23 tests, including real disconnect cases; the isolated-release consumer also invokes the command. Final acceptance measurements are recorded by the iteration runner; historical 22-test figures above apply to their named iterations.

Limits: sequential single-writer requests, synthetic cooperative receiver, transaction-local effects and controlled connection closes. Skipped acknowledgement models a cut, not an actual process kill or power failure. No arbitrary external side-effect transaction, concurrency, real application integration, blind evaluation, demand or breakthrough claim. Real-corpus measurements above remain unchanged and scoped; no fresh public collection this iteration. No private input or sibling module required.

Observed: all twelve mechanism/scenario oracles and extra controls passed. The cooperating baseline produced exactly one effect in all four scenarios. Post-response local acknowledgement produced two effects after response loss and after skipped local acknowledgement; pre-send acknowledgement lost the effect on pre-commit disconnect. Decision: `reject_client_only_exactly_once`. Workspace and exact isolated release selfchecks each passed 23/23 (10.059 and 9.772 seconds in the recorded execution); ten entry/module files compiled. The seventeen-file isolated bundle stayed unchanged and produced identical probe JSON. An existing SQLite ResourceWarning appeared in the isolated suite without test failure; no claim of repairing that unrelated warning or the historical supervisor failure.

## Copied-auditor control-character challenge (iteration 12)

A read-only private challenge exercised the current copied auditor, not this release CLI: 79 independent synthetic cases (25 valid, 52 corrupt, two expected-incomplete), including eight fixed-seed randomized exact/absent/displaced-quote triples. An independent LF-byte oracle observed 16/25 false positives and 20/52 missed corruptions, zero crashes; both incomplete cases passed. Six actual CLI invocations agreed with API JSON and exits. These are designed mechanism tests, not real-corpus accuracy estimates.

The line-framing mismatch persisted in both directions: exact LF-line quotations were rejected, while displaced LF locators were accepted as complete after embedded Unicode/control separators shifted host-language line numbering. Four additional malformed canonical URLs containing raw ASCII controls (leading NUL, hostname NUL/DEL, path SOH) were accepted as complete. URL parsing and valid ports do not establish full raw-character syntax; no URL was fetched. Missing files, altered quotations, newline changes, duplicate IDs, source substitution, capture/blob hashes, evidence-type checks, JSONL Unicode, metadata incomplete states and invalid-port regressions passed within the exercised cases.

All 175 target manifest entries and the complete target tree remained unchanged, including no runtime files. Mutable synthetic cases lived in temporary directories; private replay artifacts retain their archive and hashes. This public bundle includes neither copied target code nor captures nor private challenge artifacts. Ordinary explicit framing and URI grammar checks remain the baseline; consumer-owned byte-range evidence is only a candidate whose necessity dies if that baseline meets the same task. No new world, truth certification, demand validation or breakthrough claim follows from finding these bugs.

## Actual client-process termination falsifier (iteration 13)

`python project.py falsify-offline-crash` reads only synthetic `fixtures/offline_crash.json`. It retains the ordinary SQLite outbox and transaction-local receiver baseline, comparing client acknowledgement after response and before sending. Nine cases cover all three mechanisms at before-send, after-response/before-local-ack, and after-ack boundaries. The parent waits for an explicit flushed stage marker, kills the blocked client, waits for exit, reads durable effect/pending rows independently, then starts a fresh interpreter to retry. No timing sleeps, external services, proxy discovery or fetched code.

The fixture enumerates expected first effect/pending counts and final exact payload multiplicities independently of the implementation. The candidate predictions are duplicate effects for post-response acknowledgement killed before local commit, and a lost effect for pre-send acknowledgement killed before transmission. After-ack is the durable-success control: all mechanisms must preserve one effect and send nothing on retry. Baseline must produce exactly one effect at every boundary. Checks also require nonzero killed exits, matching stage markers, no worker diagnostics, empty final queues, exact request counts and no requests from empty queues. Only when all checks and both predicted candidate failures occur does the command return `reject_client_only_crash_safety`; otherwise `no_signal`. JSON contains every actual/expected result, exit code, fixture SHA-256 and decision, not just a success flag.

This advances the earlier skipped-ack model to real client termination/restart, not hardware power loss, receiver failure, concurrency, arbitrary external side effects, upstream reproduction, held-out data, user demand or breakthrough evidence. Receiver cooperation remains explicit; ordinary configured baseline success kills the scoped need for a new tool. No world product is proposed. The selfcheck preserves all prior tests and adds this process-kill regression; the isolated-release consumer invokes it too. The entire directory is self-contained, with only own code and synthetic fixtures. Private delivery indexes enumerate files rather than directories; no private report or copied auditor source is shipped.

Recovery uses one fresh interpreter for all nine independent databases, opening each from disk without inheriting killed-client memory or connections. This reduces interpreter startup cost without removing any kill boundary or oracle. Full selfcheck coverage can also be run as named unittest groups; no assertion is removed for timing.

The isolated consumer allows 15 seconds per real-loopback or process-crash probe, including interpreter startup; other individual commands keep a five-second deadline. Observed five-second response-loss and history timeouts were test-harness limits, not observed delivery/storage failures. All scenario assertions remain unchanged.

## Copied-auditor raw-URI challenge (iteration 14)

A read-only private challenge tested a later copied evidence auditor, not this release CLI: 84 self-authored synthetic cases, including eight fixed-seed random exact/absent/displaced-quote triples. Observed false positives: 0/31 valid controls; missed corruptions: 6/50 corrupt inputs; crashes: zero; diagnostic-code mismatches: zero. One expected-incomplete metadata case and two 1600-level unused-JSON-field controls passed. Six actual CLI invocations agreed with API JSON and exits. These are designed cases, not real-corpus error rates or demand evidence.

The copied target now honors physical LF lines, preserves bare CR and Unicode separators, and rejects displaced quotations in the exercised cases. The remaining observed mechanism accepts literal NUL, SOH, BS, SO, ESC and DEL in URI paths as structurally complete. U+001F was correctly rejected; all seven percent-encoded controls passed as distinct syntax. Invalid-port and IPv6 controls behaved as expected. Parsing acceptance is not full raw URI grammar validation; no link was fetched. The control-character mechanism overlaps an earlier private finding and is not a novelty claim. Deep JSON controls did not crash; no unobserved depth failure is claimed.

All 175 target manifest entries and the entire target tree stayed unchanged, including no bytecode or runtime databases. Portable replay scripts, synthetic mutation archives and detailed observations stay outside this public bundle. Ordinary explicit framing, character validation and hash binding remain the strongest baseline; consumer-owned byte ranges or parse budgets have no established product advantage here. No new world, upstream reproduction, truth certification, breakthrough or demand validation follows. This release still contains only own code and synthetic fixtures and requires neither the copied auditor nor private data.

## Synthetic task-identity seed falsifier

`python project.py falsify-seeds` uses eight self-authored identities and hand-specified canonical JSON encodings in `fixtures/seeds.json`. Two real Python workers set process hash seeds to 1 and 2; both evaluate forward and reversed scheduling. The strongest baseline is ordinary canonical JSON plus full SHA-256 integer seeds and one stdlib Random per task. A mechanism-distinct candidate directly hashes identity and draw index, removing a mutable cursor. Fixed process hash configuration and persisting complete generated data are existing alternatives; only the former's two configurations are exercised, not a data-store implementation.

Acceptance checks process configuration, finite-fixture identity/seed separation, exact manually specified encodings and per-task output equality across four process/order combinations. Unicode composed/decomposed strings stay distinct; null differs from empty, delimiter-containing fields remain unambiguous, and multiline/whitespace data is preserved. Ablations use process-salted hash seeds, one shared global PRNG, and underscore-concatenated fields. The decision is `reject_addressed_generator_necessity` only if every check passes: the ordinary per-identity baseline already supplies scoped process/order stability. Otherwise it is `no_signal`. Full actual outputs, checks, Python version, process IDs and fixture hash are emitted; no equality between different algorithms is required.

The new selfcheck retains per-case comparisons rather than asserting only exit success. This is a synthetic mechanism falsifier, not an upstream reproduction or evidence of customer demand. Four bounded draws per identity do not establish randomness quality, cryptographic security, seed collision impossibility, cross-runtime/version replay, concurrency performance or a breakthrough. No new world is justified by this comparison. An independent caller's experiment identity and generator-version contract is required before proposing another reproducibility tool.

Existing baseline documentation: [independent Random instances and reproducibility limits](https://docs.python.org/3/library/random.html#notes-on-reproducibility), [process hash configuration](https://docs.python.org/3/using/cmdline.html#envvar-PYTHONHASHSEED). Documentation was read during this iteration; it is not executable evidence and its current online version is not the measured interpreter version.

All bundled experiment workers and the isolated CLI consumer skip Python site initialization (`-S`); they require only the standard library and bundled modules. Hash-setting workers additionally use safe-path mode (`-P`), not `-I` which would ignore the configuration being tested. Existing process timeouts and crash/oracle assertions are unchanged. This removes unnecessary startup work, not a new recovery guarantee.

The default 25-test selfcheck executes each process-heavy falsifier once from an exact isolated copy and shares that actual process result between its detailed scenario assertions and release assertions. It still kills all nine clients, exercises all disconnect/history cases and starts both hash-configured workers; no oracle or timeout was removed. This avoids rerunning the same expensive experiment twice inside one selfcheck. Results are cached only for the current test class, never persisted or reused across executions.

## Copied-auditor strict-JSON challenge (iteration 16)

A separate read-only private challenge ran 75 independently generated synthetic cases against a copied evidence auditor: 18 valid, 57 corrupt, including eight fixed-seed quote triples. Observed false positives: 0/18; missed corruptions: 16/57; crashes: zero; diagnostic mismatches: one. Six actual CLI calls agreed with API results. Strict JSON constants and independently encoded Decimal comparisons were the oracle, not the target's float decoder. These figures describe only the exercised copy, not this release CLI or real-corpus accuracy.

Nine records containing non-JSON NaN/Infinity constants, two nonfinite metadata projections, three unequal numeric projections collapsed by binary-float rounding/overflow, and two literal URI-control cases were accepted as complete. A NaN projection was rejected with a mismatch diagnostic instead of a syntax diagnostic. Unicode/LF quotation and duplicate-member controls passed in these cases. The target and its snapshot stayed unchanged; no links were visited or truth certified. Reproduction scripts, target code and private corpus remain outside this release. Strict parsing and exact comparison are ordinary baselines, not a new tool or breakthrough. Synthetic bugs do not validate demand. The default workspace selfcheck completed all 25 tests in 27.102 seconds in one observed run after removing duplicate process-probe executions; timing is not a guarantee.

## Independent identity/provenance census

```text
python project.py census --capture private-capture
python project.py falsify-census
```

The census reads a caller-supplied capture; no private corpus is bundled or implicitly loaded. An independent SQLite relation parses repository URL paths without importing the merge/normalization helpers, case-folds repository identities, groups by repository plus issue number, and retains domain/query/time/source/hash observations. It checks the actual audit results and body-free discover output, not just total counts. Output contains aggregate counts, multiplicities, manifest hash and boolean checks, not issue titles, bodies or account references. Exit status is 0 for agreement, 1 for a structured comparison mismatch, and 2 for invalid inputs. This extra independent pass is correctness verification, not a faster audit implementation.

The tiny synthetic fixture has three pages, six raw hits including one PR, five non-PR observations, three issue identities and two repositories. One issue has three observations across two domains; two different repositories both have issue 1. Hand-authored counts and identities are checked independently of SQL and merge. Regressions exercise case folding, reversed pages, dropped observations, conflated repositories, missing discovery reports and capture tampering. Only full agreement plus observed repetition emits `reject_query_votes_as_independent_demand`; this rejects counting query matches as independent demand, not any real need.

The existing private corpus remains the scoped 14-page / 280-hit / 260-identity convenience sample described above; the current census command checks its full identity and provenance relation rather than deriving expected answers from published totals. No new network capture or upstream reproduction. Issue identities are not distinct people, prevalence, authenticity or demand. Standard SQL grouping already provides this integrity mechanism; no new census product or breakthrough is claimed. Obtain independent caller-owned education/accessibility tasks before proposing another workflow tool.

The process-kill probe now overlaps startup/termination of three independent clients at a time, each with its own SQLite files and loopback receiver. All nine exact-boundary kills and fresh-process recovery oracles remain; this reduces sequential interpreter overhead without claiming multiwriter delivery correctness or relaxing timeouts. An initial local default-check timeout is retained separately from final acceptance logs.

Seven cheap release-consumer commands share one fresh isolated interpreter, each still calling the CLI parser/main and retaining its output assertions; process-fault probes remain separate actual executions. This amortizes interpreter startup without increasing any deadline or using cross-run cached results.

## Synthetic feedback eligibility falsifier

```text
python project.py falsify-feedback
```

Eight hand-authored static oracles cover before/exactly at/after release, another owner, download disabled, missing annotation, empty annotation and multiline Unicode. Three transitions independently specify outcomes after release revocation, download revocation and release activation. Ordinary parameterized SQLite checks current owner, release time, download flag and annotation presence. A build-time per-owner snapshot freezes that decision; a gated receipt checks current policy and refreshes changed content at each subsequent request. Tests also exercise reordered fixtures, a different requester against an already permitted receipt, updated content and removed content.

The command emits `reject_snapshot_as_live_feedback_authorization` only if all baseline/gated outcomes meet the manual oracle, static snapshots agree initially, both revoked snapshots still disclose, activation remains missing from the old snapshot, and the stale disclosed bytes retain a correct SHA-256. Otherwise it emits `no_signal`. These intentional candidate counterexamples are not production defects. Correct bytes do not confer current authorization. Ordinary SQL already supplies the scoped behavior, so no new receipt product is proposed.

This is synthetic current-policy comparison, not an upstream reproduction, demand validation, real grading integration, PDF delivery, browser test or breakthrough. It cannot erase a learner's previously downloaded bytes and does not promise offline revocation. The existing real-corpus scope remains 14 pages / 280 hits / 260 issue identities; no new network issue collection. The [nbgrader exchange documentation](https://nbgrader.readthedocs.io/en/stable/user_guide/managing_assignment_files.html) explicitly warns that unreleasing assignments cannot remove already downloaded copies; that is documentation evidence, not an executed nbgrader test. No issue bodies or real account references are included here.

Observed in this iteration: all eight static oracles and all three baseline/gated transition outcomes passed. Both revoked snapshots still returned `review` with intact content hashes; the activation snapshot remained null. The CLI emitted `reject_snapshot_as_live_feedback_authorization`. Default workspace and exact isolated release selfchecks each passed 29/29; the copied 25-file release stayed unchanged. These are synthetic mechanism results, not measured user demand or an upstream vulnerability finding.

## Independent copied-target challenge (iteration 20)

A separate private challenge exercises a copied evidence auditor, not this release CLI. It retains historical LF/Unicode, strict JSON, Decimal, URL, deletion, quotation, locator, duplicate-ID and source-substitution controls. New synthetic attacks test non-JSON whitespace-only records, recursively distinct JSON scalar categories, and root-relative aliases of a registered metadata file. Fixed-seed generated cases use independent byte and recursively typed-value oracles; representative cases also invoke the real target CLI.

Current observations and false-positive/missed-corruption denominators are recorded in private iteration artifacts, not inferred from historical target bugs. Nested metadata values are adversarial schema inputs, not realistic repository identifiers. Hash agreement cannot establish grammar validity, recursively exact values or resource identity. No target code, real captures, account references or private challenge inputs are distributed. The existing 29-test selfcheck and isolated synthetic quick start remain this bundle's checks; no new demand, upstream reproduction or breakthrough is claimed.


## Synthetic ZIP record-identity falsifier

```text
python project.py falsify-archive
```

Seven hand-authored synthetic oracles cover empty/ordinary exports, case-colliding display names, composed/decomposed Unicode names, identical content with different logical IDs, repeated display names, and path-shaped names with empty/multiline Unicode text. Every mechanism writes, closes and reopens an actual ZIP. No extraction occurs; display names are data, never filesystem paths. The strongest baseline is ordinary ZIP with an explicit ID/name/opaque-member/SHA-256 manifest. Content-addressed blobs retain that mapping; normalized-name identity and blob-only identity intentionally remove distinct information.

The falsifier checks full recovered ID/name/text maps, reversed arrival, duplicate IDs rejected before writing, tampered payload hashes, and deleted manifest rows whose remaining hashes still pass but whose recovery oracle fails. `reject_new_archive_wrapper_necessity` requires every baseline/content-manifest oracle and negative control to pass, with identity loss demonstrated in both lossy branches; otherwise `no_signal` and exit 1. The simpler manifest baseline supplies the scoped recovery behavior already, so this does not justify a new product. Sharing one payload for two logical records is not permission to merge the records.

Scope: self-generated small UTF-8 archives only, not a general archive import API, security review, safe extraction, ZIP-bomb protection, binary export, FIT compatibility, host-filesystem normalization, durability, held-out evaluation, upstream reproduction, demand or breakthrough. Existing public reports establish export requests, not these collision mechanisms. No fresh network collection; the private real-corpus scope remains the explicitly bounded convenience sample above. Only self-authored code and synthetic fixtures are distributed.

Measured synthetic outcome: exact recovery was 7/7 for the ordinary manifest and content-manifest, 4/7 for normalized-name identity, and 1/7 for blob-only identity (only the empty case). All referenced payload hashes passed even in lossy branches. All ten controls passed; the CLI emitted `reject_new_archive_wrapper_necessity`. Default and exact isolated-release selfchecks each passed 31/31; the 27-file release remained unchanged after execution. These results concern only the bundled designed fixtures, not demand or an upstream defect.

The final probe serializes actual ZIP format into a BytesIO buffer, closes its ZipFile writer and opens a new ZipFile reader over those bytes; it does not extract or require temporary archive files. A local file-backed CLI attempt exceeded its unchanged five-second check budget; its cause was not established. Removing unrelated temporary-file creation keeps the identity experiment bounded without removing any case, oracle or hash check. No filesystem durability result is claimed.

## Independent copied-target challenge (iteration 22)

A separate private challenge attacks the current copied evidence auditor, not this release CLI. Its independently authored synthetic cases compare recursively tagged JSON values, exact Decimal numbers, LF-byte quotation positions and safe aliases of registered files. Cases include deep boolean/integer and integer/decimal differences, signed zero, equal decimal spellings, object ordering, absent/null members, deletion, altered quotes, newline changes, invalid locators, duplicate IDs and source substitution. Nested metadata values are adversarial schema inputs, not realistic repository identifiers.

Observed false-positive, missed-corruption, diagnostic-mismatch and crash counts are kept separately in private iteration artifacts; historical target findings are not assumed to recur. Actual API and representative subprocess CLI results, immutable target hashes and portable replay artifacts remain private. The copied implementation, raw captures and private mutation corpus are not shipped. Ordinary strict parsing, recursive type-preserving comparison and contained path identity are the baseline; these synthetic challenges justify neither a new world product nor truth, demand or breakthrough claims. That iteration's 31-test default selfcheck and isolated synthetic commands were its acceptance surface; current test coverage is listed above.

## Planned-cohort timeout falsifier

```text
python project.py falsify-timeouts
```

Self-authored `fixtures/timeout_cohort.json` contains seven manually computed oracles: empty input, zero/exact-budget successes, ranking reversal, all failures, a missing observation, varying budgets and a changed failed-run budget. No real issue data or upstream code is required. Ordinary SQLite LEFT JOIN/CASE/AVG over a declared task/budget roster is the strongest baseline; a consumer-owned complete outcome receipt uses separate Python arithmetic. Success-only averages remain useful conditional statistics, but do not answer the declared full-cohort question. SQLite documents that AVG excludes NULL; that primitive is not a bug.

Declared PAR2-style convention: successful elapsed time, twice the configured per-run budget for an observed timeout/crash, and unknown full-cohort score if any observation is missing. This is a chosen synthetic scoring policy, not inferred completion time or a universally correct ranking. Manual expectations: flash has successful mean 1 and full score 10.5, steady has both 6; changing only the failed-run budget leaves successful mean 4 but changes full score 5 to 22. The CLI emits all actual/expected summaries, separate missing/failure counts, rankings, fixture SHA-256 and SQLite version. It checks reversed arrival and thirteen invalid-input controls, including duplicate/unplanned coordinates, nonfinite/negative times, status and budget boundaries, and booleans masquerading as numbers. The failed-oracle regression must emit no_signal with exit 1 rather than claiming rejection.

Only after both ordinary SQL and the complete receipt satisfy every manual oracle and control, and success filtering reverses the declared ranking, the command emits `reject_success_only_as_full_cohort_comparison` (exit 0); otherwise no_signal (exit 1). A full receipt has no demonstrated advantage over ordinary SQL here, so no new wrapper or world is warranted. The real source report concerned stored booleans and configured limits, not this ranking example. No upstream reproduction, real runtime benchmarking, independent demand, held-out judgments, global ranking theorem or breakthrough claim. The real-corpus scope above is unchanged; synthetic fixtures do not validate demand.

## Causal freshness versus content equality

`python project.py falsify-causal-edits` runs eight independent synthetic oracles through four SQLite-backed mechanisms. Explicit policy: all declared read fields must be unwritten since capture; writing an equal value counts as an event, while unrelated unread fields may change. Ordinary field revisions checked under BEGIN IMMEDIATE are the strongest baseline; an independent consumer receipt uses the same declared read-set contract. A canonical SHA-256 content receipt and conservative whole-row version are comparators. Every case commits receiver writes, closes/reopens the database before editing, commits, and reopens to inspect exact values and revisions.

Cases cover unchanged, overwritten, A→B→A, same-value writes, disjoint writes, changed read dependencies, null/empty text and Unicode multi-field edits. Regressions also exercise accepted Unicode/null commits, reverse order, eight malformed inputs rejected before database creation, and a deliberately wrong oracle producing no_signal / CLI exit 1. The command emits `reject_content_hash_as_causal_version` only when every oracle and control passes, the hash admits both stale-history cases, and the whole-row comparator rejects a policy-valid disjoint edit; otherwise no_signal / exit 1. Detailed actual/expected states are emitted as JSON, not inferred from a matching hash.

This falsifies substitution under the stated causal policy, not value-based merging in general. Ordinary SQL and read-set receipts having the same ability kills new-wrapper necessity. Only sequential receiver commits and reopen are tested: no concurrent writers, crash/power durability, deletion/recreation, distributed clocks, real application integration, upstream reproduction, demand or breakthrough. The offline-shell public report anchors a transfer hypothesis only; synthetic fixtures do not establish that users need this policy. The real-corpus scope above remains unchanged. No new world is proposed; obtain an independent caller's read dependencies and conflict policy before further opportunity work.

## Independent required-field challenge (iteration 26)

A private challenge exercises a copied evidence auditor, not this release CLI. It pairs an explicitly null required metadata line field with deletion of that field, using independent membership checks rather than default-valued lookups. Fixed-seed cases retain quotation, newline, locator, duplicate-ID, source-substitution, strict JSON, recursive numeric/category, safe alias and IP-literal regressions. API outcomes, representative actual CLI output and immutable-target manifests are recorded separately in private artifacts. Passing cases support only the exercised snapshot; designed mutations do not estimate real error rates or validate demand.

Ordinary required-field schema validation is the strongest baseline. Presence-tagged evidence objects and independent consumer verification have no demonstrated product advantage when that baseline suffices. This bundle retains all 35 tests and the scoped real-corpus measurements above. It contains no copied target code, captures, private mutation archive, account references or transcripts; no new world, truth certification or breakthrough claim follows from the challenge.


## Accessibility opportunity rejected at the documentation baseline

The latest private research iteration compared one existing accessibility report against three official axe-core 4.10 rule pages: [landmark-one-main](https://dequeuniversity.com/rules/axe/4.10/landmark-one-main), [page-has-heading-one](https://dequeuniversity.com/rules/axe/4.10/page-has-heading-one), and [region](https://dequeuniversity.com/rules/axe/4.10/region). All three requested static checks are directly documented existing best-practice rules. The source itself named these rules. The scoped decision is `reject_duplicate_static_landmark_scanner`: another scanner for these same predicates has no demonstrated missing capability. Configure the existing best-practice rules before comparing alternatives.

This is documentation overlap, not an axe execution, upstream reproduction, version-parity result, WCAG compliance judgment or demand validation. Executed axe/browser/screen-reader runs in this comparison: zero. Static landmark coverage does not imply correct keyboard focus across transitions; that different task remains unvalidated without caller-owned fixtures and runtime traces. No new tool or world was created. Private raw documentation, provenance and real report references are not distributed. The 35 existing synthetic consumer checks, useful offline CLI, MIT license and real-corpus scope above remain unchanged; synthetic fixtures do not validate demand.

## Copied-auditor contract recheck (iteration 28)

The current private challenge rechecks required-field presence against explicit null and adds independent byte-enumerated LF/CRLF range cases: inline excerpts, exact multiline quotations, offset multiline quotations and insufficient locator ranges. Designed cases use a fixed seed; outcomes, false positives, missed corruptions, diagnostics and crashes are recorded separately. The target is read-only and is not distributed here. Ordinary schema membership checks and an explicit physical-line protocol remain the strongest baseline; no new auditor product, real-world accuracy, demand or breakthrough follows. All 35 existing consumer checks and the scoped real-corpus measurements above remain; synthetic fixtures do not validate demand.

## Literal CJK substring falsifier

`python project.py falsify-cjk-substrings` compares 16 manually authored synthetic query oracles on ten fictional texts. This is literal, case-sensitive contiguous substring eligibility, **not natural-language relevance or CJK linguistic segmentation**. Empty queries return no IDs. No existing retrieve behavior changes. Ordinary parameterized SQLite instr is the strongest small-catalog baseline; an independent character-window receipt checks exact codepoints. Existing FTS5 trigram(case_sensitive=1), with instr for queries shorter than three characters, is the configured indexed alternative. FTS5 support is required for this probe; unavailable capability fails rather than returning fabricated results.

The unordered-bigram candidate discards adjacency and multiplicity. Separated/reordered grams and repeated-character negatives test that loss, with genuine Chinese/Japanese/Korean matches as controls. Raw trigram MATCH is also measured: the [SQLite documentation](https://www.sqlite.org/fts5.html#the_trigram_tokenizer) explicitly excludes queries shorter than three Unicode characters. Other cases cover quotes, literal percent/underscore, composed/decomposed Unicode, case, empty and absent queries. Reverse input order must preserve results. A deliberately wrong manual oracle must produce no_signal and CLI exit 1.

Only complete baseline/receipt/configured-trigram agreement plus the specified bag false positives and short-query index misses emits `reject_ngram_bag_as_literal_substring` (exit 0); otherwise no_signal (exit 1). Output includes all actual/expected IDs, exact-query counts and denominators, SQLite version and fixture SHA-256. Baseline-equivalent existing mechanisms kill a new wrapper opportunity, not the need for natural-query retrieval. No language understanding, performance, external judgments, upstream reproduction, demand or breakthrough claim. The scoped private real-corpus measurements above remain unchanged; synthetic fixtures do not validate demand. The default selfcheck retains its previous 35 tests and adds two consumer edge-case regressions. No real issue bodies or account references are bundled.

## Copied encoding-boundary challenge (iteration 30)

A private read-only challenge independently checks captured base64 syntax, separately from capture SHA-256, decoded Git blob hashes and exact quotations. Its strict alphabet oracle permits declared ASCII LF/CRLF transport wrapping but not non-ASCII whitespace; paired invalid punctuation and valid wrapping prevent treating arbitrary normalization as verification. Fixed-seed physical-LF byte quotation controls retain deletion, altered quote, locator, duplicate-ID, missing-reference and source-substitution coverage. Actual API/CLI observations and separate false-positive/missed-corruption denominators are private artifacts, not distributed target code or captures.

Ordinary standard-library encoding checks are the strongest baseline; an implementation defect is not demand for a new auditor product. The release CLI and all 37 consumer tests remain unchanged. This self-contained MIT directory contains only project code and small synthetic fixtures. Historical real-corpus measurements retain their explicit scope above; synthetic cases certify neither demand, authenticity, accessible links nor factual truth. No new world or breakthrough claim follows.

## Education opportunity: reusable text is not rubric evaluation

The latest private research comparison uses the official GitHub [creating saved replies](https://docs.github.com/en/get-started/writing-on-github/working-with-saved-replies/creating-a-saved-reply) and [using saved replies](https://docs.github.com/en/get-started/writing-on-github/working-with-saved-replies/using-saved-replies) documentation. The pages explicitly describe Markdown content, reusable entire comments on issues/PRs and editing inserted replies. Human-authored rubric text plus native saved replies is the strongest simple alternative to a generic rubric-comment insertion wrapper. The scoped opportunity veto is `reject_duplicate_rubric_comment_wrapper`, not a claim that native replies grade reasoning or eliminate teacher work.

Private provenance retains exact response bytes, requested/final URLs, UTC, status, hashes and five quotation byte intervals. Eight tiny synthetic controls exercise complete/missing documentation, modified captures and substituted source URLs; these test the audit gate only. Documentation coverage is not UI execution, private-repository authorization validation, semantic grading, real teacher time saving or demand. Actual GitHub UI/account/posting runs: zero. A separate consumer-judged semantic-feedback branch remains unsupported without teacher-owned submissions, rubric, independent expected evidence and correction-time measurements. Notebook-oriented manual grading/generated feedback is a different alternative, not PR integration parity. No new world, automatic grader or breakthrough is justified.

The working release CLI and all 37 existing checks remain unchanged. No real report references, account names, captured documentation, private audit code or issue bodies are included. The real-corpus scope above is unchanged; synthetic fixtures do not validate demand. Publication is delegated to the supervisor, not performed by this CLI.


## Copied encoding-grammar challenge (iteration 32)

A private read-only challenge pairs explicit RFC 4648 quartet/padding grammar with decoded-content integrity. Cases include all three payload length remainders, excess/leading padding, trailing encoded data, ordinary LF/CRLF wrapping, non-ASCII whitespace, fixed-seed encoding and physical-LF quotation controls, deletion, altered quotations, duplicate identifiers and source substitution. Separate false-positive, missed-corruption, diagnostic and crash counts describe only exercised synthetic cases; target code, private mutation archives and raw captures are not distributed here.

The strongest baseline is an explicit transport alphabet/padding policy plus ordinary standard-library decoding, not successful decoding alone. Consumer-owned encoding receipts have no demonstrated advantage over that baseline, so no new auditor product or world follows. This bundle retains its working CLI, all 37 consumer regressions, full MIT license and small synthetic fixtures. Historical real-corpus measurements above retain their original scope; synthetic fixtures do not validate demand, authenticity, accessible links, factual truth or breakthrough claims. No new issue collection or account interaction occurred.

Observed private challenge: 100 synthetic cases, false positives 0/25, missed corruptions 8/75, diagnostic mismatches 0, crashes 0. All eight misses involved non-ASCII whitespace erased before decoding; the added padding/trailing-data cases agreed with their independent expectations and are not findings. Eight representative actual CLI calls agreed with API output; a relocated replay confirmed the whitespace case. Root and exact isolated release each passed 37/37 selfchecks. These are bounded designed-case results, not real-corpus accuracy or demand measurements; the read-only target and all private inputs remained unchanged.


## Vault portability: native recovery options before another wrapper

A private comparison examines official [encrypted exports](https://bitwarden.com/help/encrypted-export/) and [export data](https://bitwarden.com/help/export-your-data/) documentation. The strongest baseline is native password-protected encrypted JSON with separately retained recovery password, explicit inventory and disposable-data restore. Account-restricted exports are weaker for cross-account recovery: documentation binds them to the original account and warns about key rotation. Password-protected exports are documented as importable into any Bitwarden account. This can veto a missing-native-portability wrapper pitch, not establish compatibility with another server implementation.

The documentation also distinguishes ZIP attachments, JSON passkeys, omitted shared-vault data and omitted trash/Sends. A recoverable encrypted file is not necessarily a complete backup. Eight fixed quotation gates, raw-response provenance and eleven synthetic complete/missing/hash/URL controls constrain the private decision `reject_missing_portable_encrypted_export_wrapper`. Controls validate evidence gating, not recovery or demand. Consumer-owned recovery tasks remain on hold without caller-sealed disposable inputs and independent destination oracle.

Vault, cryptography, account and import executions: zero. No real credentials, security certification, alternate-server compatibility, upstream reproduction, demand or breakthrough claim. No new world or duplicate encryption implementation. This bundle retains the working CLI, all 37 consumer regressions, full MIT license and tiny synthetic fixtures; no real report/account references, copied documentation, private captures or audit scripts. Real-corpus measurements keep their scope above; synthetic fixtures do not validate demand.

## Capture syntax is independent of consumer references (iteration 34)

A private read-only challenge crosses malformed captured base64 with three consumers: derived text citations, direct envelope citations and unreferenced source records. Eight non-ASCII whitespace characters are paired with allowed ASCII LF/CRLF wrapping and rejected punctuation. Unsupported encodings must remain incomplete, not complete; array content must be a structured error. Fixed-seed encoding and physical-LF byte quotation oracles retain deletion, altered quote, invalid locator, duplicate identifiers, missing references and source substitution controls. False positives, missed corruptions, warning mismatches, diagnostic mismatches and crashes are reported separately in private results; no copied target implementation or mutation archive is distributed here.

The strongest baseline is source-level explicit ASCII transport grammar, ordinary decoding and per-source hashes, irrespective of whether evidence consumes the source. Consumer-owned encoding receipts demonstrate no new product advantage when ordinary validation suffices. This bundle retains the working CLI, all 37 consumer checks, full MIT license and tiny synthetic fixtures. Scoped real-corpus measurements above remain unchanged; designed cases do not establish real accuracy, accessible links, factual truth, authenticity, demand or breakthrough. No new world, issue collection, account access or publication was performed.

## Retry evidence: eventual success is not a clean attempt history

`python project.py falsify-retry-evidence` runs eight manually specified synthetic oracles using in-memory SQLite. The strongest baseline stores every attempt with test ID, ordinal and pass/fail/crash outcome, plus a consumer-declared roster and maximum attempts. A separate Python receipt compares the same evidence; a last-result-only ablation deliberately discards earlier outcome meaning. Classification distinguishes clean first pass, recovered eventual pass, exhausted failure and incomplete evidence (gaps, missing tail, unstarted tests). Outcomes stay ordered and visible; missing evidence is not silently classified as failure or success.

Checks cover fail/pass, crash/pass, ordinal gaps, exhausted attempts, empty input, Unicode IDs, reverse arrival, ten invalid-input categories and a wrong oracle that must yield no_signal and CLI exit 1. Only all declared checks permit `reject_last_result_as_clean_evidence`. Ordinary SQL matching the consumer receipt kills new-wrapper necessity; no new world. Existing runners can retain flaky/failure records; this is not a missing native capability claim.

Scope: designed attempt summaries, not a runner, real crash, scheduler, probability estimate, upstream reproduction, root-cause repair, demand or breakthrough. Synthetic cases do not validate real workflows. Real-corpus scope above is unchanged; no new issue collection. The release contains original code, MIT and tiny synthetic fixtures, not real reports, accounts or private logs. Actual results are recorded by private iteration checks, not inferred from fixture expectations.


## Metadata presence versus projected nulls (iteration 36)

A private read-only copied-auditor challenge pairs explicit null with deleted repository projection fields, tests a README envelope cited as metadata, and preserves the documented missing-license-to-null default. An independent membership oracle precedes value equality; physical-LF byte quotation, source substitution, deletion, duplicate identifiers, hashes and repaired encoding boundaries remain controls. Fixed-seed pairs, representative actual CLI calls and relocated replay measure only exercised synthetic behavior. False positives, missed corruptions, diagnostics and crashes have separate counts in private results.

The strongest baseline is ordinary field presence and source-shape checks followed by exact comparison. Presence-tagged receipts and consumer-owned eligibility alter mechanism coordinates, but add no demonstrated product value when that baseline suffices. No new world, upstream reproduction, demand, authenticity or truth claim. The working release retains all 39 consumer checks, full MIT license and tiny synthetic fixtures. Real-corpus scope above is unchanged; no new collection, accounts or publishing. Copied targets, private mutation archives and real issue bodies are not distributed.

## Education grading: test integrity does not establish result authority

A private documentation falsifier compares an official-test-copy integration with teacher-owned grade acceptance. Correct reference-test bytes and a well-formed score file do not, by themselves, identify a trustworthy result producer. The strongest baseline combines teacher-controlled reference tests and submission/version binding with manual review or a separately administered disposable grading boundary. No such execution boundary was implemented or security-certified here.

Official [Actions security guidance](https://docs.github.com/en/actions/reference/security/secure-use) warns that workflow jobs can compromise one another and that artifacts from other workflows need caution. Its hosted ephemeral-environment description does not authenticate grades within the same job. The current [Classroom documentation](https://docs.github.com/en/education/manage-coursework-with-github-classroom) states the service closed on August 28, 2026; this is a documentation observation, not a service-availability test. Do not treat historical grading instructions as a verified live alternative.

The private veto requires six fixed documentation spans plus a hash-checked source limitation; eleven synthetic gates cover missing excerpts and invalid provenance. `reject_official_tests_as_grade_authentication` only rejects an unsupported sufficiency claim. These controls are not exploit, sandbox, grading, demand or breakthrough evidence. Student-code, account, live-runner and grade executions are zero. Independent teacher-owned grading remains on hold without sealed tasks, outcome oracles and an authorized safe execution boundary; no new world or runner is proposed.

The release still contains the working commands above, all 39 consumer checks, original code, full MIT license and tiny synthetic fixtures. Real-corpus measurements retain their stated scope; no new issue collection. Real reports, account names, source captures and the private documentation gate are not included. Actual gate and release check results are recorded in the private iteration artifacts, not inferred from synthetic fixtures.


## Independent projection and quotation-range challenge (iteration 38)

A private read-only challenge pairs required-field deletion with explicit null and an unrelated document envelope, preserving the documented optional license default. Independent byte enumeration checks LF/CRLF multiline exact quotations against offset-start and insufficient-range negatives. Fixed-seed pairs retain deletion, duplicate identifiers, missing references, source substitution, capture/blob hashes and repaired encoding controls. API observations, representative actual CLI results and separate false-positive/missed-corruption/diagnostic/crash denominators are private artifacts; copied code and mutations are not distributed.

The strongest baseline is ordinary field membership followed by exact values and explicit physical-LF boundaries. Presence receipts or consumer-owned spans justify no new product if that baseline suffices. This release retains its working CLI, all 39 consumer checks, full MIT license and tiny synthetic fixtures. Real-corpus measurements retain their stated scope; synthetic fixtures establish neither demand, authenticity, link accessibility nor factual truth. No new issue collection, account interaction, upstream reproduction, world or breakthrough claim; publishing remains delegated to the supervisor.

## SQLite WAL recovery: a hash-correct file can be an incomplete backup

Run `python project.py falsify-wal-recovery`. Five tiny synthetic cases independently list expected ID/text rows: empty table, checkpointed state, committed WAL insert, update/delete with null/empty/multiline Unicode, and pending uncommitted writes. These are real file-backed SQLite operations, not a mocked WAL or a reproduction of an upstream report.

The strongest baseline is existing `sqlite3.Connection.backup` from a separate reader. Another existing alternative rolls back pending changes, obtains a successful quiescent TRUNCATE checkpoint, then copies the main file. The candidate copies only the live main file and checks SHA-256; it is intentionally not the strongest backup configuration. Each closed recovered image is read independently, then reopened after the generated source database and sidecars are removed. Exact manual rows, structural integrity, copied-byte hashes, checkpoint status, source main/WAL stability, reverse initial order and standalone-image stability are checked. A deliberately incorrect expected answer must produce `no_signal` and CLI exit 1 rather than a rejection claim.

`reject_main_file_hash_as_live_recovery` is emitted only if all controls pass and both committed-insert and update/delete cases distinguish main-file copying from the declared recovery oracle. Otherwise the command emits `no_signal` and exits 1; input errors exit 2. The JSON includes each actual/expected result, WAL size, SQLite version and fixture SHA-256. This is ordinary SQLite backup behavior, not a new backup algorithm. Existing backup meeting the task rejects new-wrapper necessity; no world product is proposed.

Scope: tiny sequential synthetic databases with autocheckpoint disabled, not concurrent writer races, process termination, power-loss durability, filesystem persistence, performance, arbitrary application compatibility, real recovery demand or breakthrough. Source removal is not a crash. The private source report concerns an offline shell, not observed WAL loss. Real-corpus measurements above are unchanged; no new issue collection or upstream reproduction. The self-contained release has 41 consumer checks, original code, MIT and synthetic fixtures only; no real reports, accounts or raw captures.

Observed with SQLite 3.50.4: online backup and quiescent checkpoint copy each recovered **5/5** exact manual cases; main-file-only copying recovered **2/5** despite matching file hashes and `integrity_check=ok` in all cases. All eleven mechanism controls passed, as did the wrong-oracle/CLI regression; decision `reject_main_file_hash_as_live_recovery`. Workspace and exact isolated release selfchecks each passed **41/41**. These are bounded synthetic execution results, not user demand, upstream loss or durability measurements.


## Independent capture-topology challenge (iteration 40)

A separate private read-only challenge crosses independent base64 quartet/padding grammar with derived, raw, safe-alias and unreferenced-source consumption. Payload-length and wrapping controls distinguish invalid transport from changed decoded content. Required metadata membership repairs are rechecked with explicit-null/deletion pairs; independent physical-LF byte enumeration checks randomized multiline ranges. Overlong missing-file declarations test structured API/CLI rejection, without creating long filenames. Actual false positives, missed corruptions, diagnostic mismatches and crashes are recorded separately in private results, not inferred from earlier target versions.

Ordinary grammar validation, field membership and filesystem error handling are the strongest baseline; satisfying the same contract kills new-wrapper necessity. Passing cases concern only exercised synthetic inputs and the copied snapshot, not this release CLI's accuracy, truth, accessibility, demand or a breakthrough. Target code, mutation archives, raw captures, real accounts and private logs are not distributed. This self-contained release retains 41 consumer checks, MIT and synthetic fixtures; no new collection, upstream reproduction or publishing.


## FTS5: structural health is not current-content search eligibility

Run `python project.py falsify-fts-consistency`. Seven tiny independent synthetic query/rowid oracles cover empty, unchanged, preexisting rows without rebuild, committed insert/update/delete and rolled-back mutations. Real file-backed external-content indexes are closed/reopened, then repeated with reversed initial insertion order. This is a consistency experiment, not relevance evaluation or reproduction of a reported upstream problem.

The strongest baseline uses ordinary initial rebuild plus same-transaction insert/update/delete triggers. A second baseline rebuilds after mutations. The frozen-postings ablation omits synchronization. The [official FTS5 contract](https://www.sqlite.org/fts5.html) explicitly states triggers do not backfill old rows and external-content comparison requires `INSERT INTO search(search,rank) VALUES('integrity-check',1)`. Neither `PRAGMA integrity_check`, the default FTS integrity command nor an unfiltered external-content row count alone establishes current search hits. Queries return rowids only, avoiding fetches of deleted external text.

The command emits `reject_structure_as_search_freshness` only when configured baselines match all manual oracles, four stale cases differ despite passing structural checks, rank=1 distinguishes exactly those cases, and rollback/reopen/reversed-order controls pass. Otherwise `no_signal` exits 1; input errors exit 2. A deliberately wrong oracle is regression-tested. JSON contains per-case actual/expected hits, structural/external checks, SQLite version and fixture SHA-256; current execution logs remain private iteration artifacts.

Ordinary configured SQLite meeting the task kills new-wrapper necessity. No new world, relevance-quality gain, performance, concurrency, crash/power-loss durability, application compatibility, upstream repair, demand or breakthrough claim. Existing real-corpus measurements retain their explicit convenience-sample scope; synthetic fixtures do not validate demand. No new issue collection. This independent release contains original code, 43 consumer checks, full MIT and small synthetic fixtures only, not real reports, raw captures, accounts or private logs.

## Independent shared-capture challenge (iteration 42)

A private read-only challenge crosses source order, safe capture aliases and evidence-reference topology with per-source SHA-256 and Git blob failures. An independent oracle names the failing source rows rather than deriving correctness from global rejection. Shared malformed captures are also consumed as derived text, raw envelopes and unreferenced sources; unsupported encoding must remain incomplete. Fixed-seed LF/CRLF byte-position triples and deletion, altered quotation, newline, locator, duplicate-ID and source-substitution controls remain. Actual observations, separate false-positive/missed-corruption/diagnostic/warning/crash counts and portable replay artifacts stay private; historical findings are not assumed to recur.

Ordinary per-record hashes, explicit LF framing and source-scoped diagnostics are the strongest baseline. Cacheable decoded bytes do not replace each source record's integrity obligations; baseline success kills a new receipt-wrapper proposal. Passing synthetic cases do not establish truth, authenticity, accessible links, real accuracy, demand or a breakthrough. This standalone release retains its working CLI, 43 consumer checks, full MIT license and small synthetic fixtures only. No target source, raw captures, private mutation archive, account identifiers or workstation paths are distributed. Existing real-corpus measurements retain their stated scope; no new collection or upstream reproduction, and no publishing is performed here.


## Independent archive recovery oracle (iteration 43)

A private bounded falsifier reuses the seven existing synthetic ZIP fixtures with an independent ZIP reader and SQLite relation comparison, not a second call of the production reader. It checks exact logical ID/display-name/text triples and duplicate multiplicity in both input orders. Six self-authored manifest mutations preserve referenced payload hashes while changing logical mappings; an externally frozen whole-archive digest covers mapping bytes too. A semantically valid reverse-order repack distinguishes semantic recovery from serialization identity. Actual gate outcomes and complete logs remain private iteration artifacts; fixtures are not held out and do not validate demand.

The strongest baseline remains ordinary ZIP plus an explicit manifest and independent consumer inventory. A separately trusted full-archive SHA-256 checks byte continuity, not source authenticity or correctness. Matching the complete contract retires a new wrapper proposal; `reject_payload_hash_as_record_binding` is scoped to payload-only sufficiency, not a production defect or a new algorithm. No arbitrary importer, upstream reproduction, account interaction, performance, demand or breakthrough claim. This standalone release retains working code, 43 consumer checks, full MIT and small synthetic fixtures; private oracle scripts, real reports, captures and logs are not distributed. Real-corpus measurements above retain their stated scope; no new issue collection or publishing.

## Independent unreferenced-manifest challenge (iteration 44)

A private read-only challenge independently enumerates trusted SHA-256 obligations for files absent from every source/evidence/claim reference. Safe path spellings, manifest order, equal-length changes, deletions, two simultaneous defects and two aliases declaring different digests are crossed. Both audit and explicit trusted-manifest verification are compared against exact error paths and successful declared-key reads; global rejection alone does not establish complete enumeration. Fixed-seed physical-LF quotation triples and basic mutation controls remain. Actual observations, separate false-positive/missed-corruption/diagnostic/crash counts, complete logs and portable reconstruction scripts stay private.

Ordinary complete trusted-manifest iteration is the strongest baseline. Inventory completeness and consumer-owned diagnostic ledgers justify no new receipt wrapper if that baseline meets the same contract. Passing synthetic cases do not establish source authenticity, factual truth, accessible links, real accuracy, demand or a breakthrough. This standalone release retains working CLI code, 43 consumer checks, full MIT and small synthetic fixtures; target code, mutations, real issue bodies, accounts and workstation paths are excluded. Real-corpus measurements above retain their explicit convenience-sample scope; no new collection, upstream reproduction or publishing occurs here.

## Independent rational cohort oracle (iteration 45)

A private bounded falsifier compares the existing `falsify-timeouts` summary implementations against independent per-coordinate counting and stdlib Fraction arithmetic, not the production validator, SQL or receipt calculations. Seven existing manual examples and 250 designed finite-grid cases cover three tasks, two budget schedules, missing outcomes, zero/budget-boundary successes, timeouts and crashes. A second algorithm checks group separation; forward/reverse inputs and two mechanisms produce 1028 summary comparisons. Exact rational means are converted to float only at the comparison boundary. This tiny integer experiment is not a claim of general numerical accuracy or held-out evidence.

Six corrupted output summaries test missing-as-observed, missing-as-zero, successful latency substituted for full-cohort score, crash elapsed substituted for configured budget penalty, exchanged group scores and zero mean for all failures. Independent task replication, unchanged crash observations with changed budgets, missing-outcome completion and a deliberately incorrect manual oracle provide falsifier controls. Actual outcomes and complete logs remain private iteration artifacts. Run the original release consumer with `python project.py falsify-timeouts`; no private files are needed.

The strongest baseline remains an ordinary predeclared task/budget roster plus configured SQLite LEFT JOIN/CASE/AVG. Matching every independent oracle retires a new receipt-wrapper necessity; the scoring rule is a consumer policy, not optimal scientific utility or measured failure duration. Synthetic output mutations are not observed production defects. No new world, upstream reproduction, demand, performance, general floating-point precision or breakthrough claim. Real-corpus measurements above retain their stated convenience-sample scope; no new issue collection. This standalone release retains 43 consumer checks, original code, MIT and synthetic fixtures only; private scripts, real reports, accounts, captures and workstation paths are excluded. Publishing is delegated, not performed here.

## Independent claim-graph challenge (iteration 46)

A private read-only challenge tests a copied evidence auditor, not this release CLI. Independent SQLite relations count missing foreign keys and duplicate references and compare declared versus evidence-reached sources by symmetric set difference. Four hand-calculated expectations guard the oracle. Deterministic many-to-one, omitted/extra source, malformed/unknown reference and dangling-source cases are paired with fixed-seed small graphs and reversed table order. Basic deletion, altered quotation, newline, locator, duplicate-identifier and source-substitution controls remain. Actual observations, separate false-positive/missed-corruption/diagnostic/crash counts, representative subprocess CLI results and relocatable scripts stay private.

Ordinary foreign keys, duplicate-edge checks and set comparison are the strongest baseline. Consumer-owned complete diagnostic obligations justify no new receipt wrapper when ordinary validation meets the same task. Passing cases do not establish semantic entailment, truth, source authenticity, accessible links, demand or a breakthrough. Real-corpus measurements above retain their stated convenience-sample scope; no new collection or upstream reproduction. This standalone bundle retains original working code, 43 consumer checks, full MIT and small synthetic fixtures only; target code, mutations, real issue bodies, accounts and workstation paths are excluded. Publication is left to the external supervisor.


## Independent causal-history oracle (iteration 47)

A private bounded falsifier compares the existing causal-edit consumer with an independently projected ordered-assignment history, not its validator, SQL predicate, receipt comparison or content-token function. Each field's last assigned value and assignment count define full before/after states; history/read-set intersection defines causal eligibility. Eight existing manual cases and 26 designed finite histories cover same-value, unrelated and atomic two-field writes, null/empty and multiline Unicode. Four mechanisms and reversed field enumeration produce 272 commit/reopen trials, plus 16 metamorphic trials. Six deliberately corrupt output states and an incorrect manual expectation guard the oracle. Actual results and logs remain private; these reused synthetic fixtures are not held-out or demand evidence.

Run the bundled original consumer with `python project.py falsify-causal-edits`; no private files are needed. Ordinary transactional SQLite field revisions remain the strongest baseline. If they meet every independent state oracle, no new sync wrapper is justified. Same-value writes revoking eligibility are a declared policy; content equality is not evidence that no intervening write occurred. No concurrent-write, distributed-merge, crash/power-loss, application compatibility, upstream reproduction, speed, demand or breakthrough claim. Real-corpus measurements above retain their convenience-sample scope; no new issue collection. This standalone bundle retains original working code, 43 consumer checks, full MIT and synthetic fixtures only, excluding private scripts, raw captures, real issue bodies, accounts and workstation paths. Publishing is left to the supervisor.

