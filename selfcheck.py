"""Seconds-scale, synthetic-only consumer regression checks; no network."""
from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import project
import research
import roundtrip
import aggregation
import history
import census_probe
import feedback_gate
import archive_identity
import timeout_cohort
import causal_edit
import cjk_substring
import retry_evidence
import wal_recovery
import fts_consistency

# One isolated interpreter owns ordinary CLI calls; fault probes retain separate
# processes. The parent enforces the existing deadline on every request/reply.
CLI_WORKER = """import contextlib,io,json,sys
sys.path.insert(0,sys.argv[1])
import project
for line in sys.stdin:
    output,error=io.StringIO(),io.StringIO()
    with contextlib.redirect_stdout(output),contextlib.redirect_stderr(error):
        code=project.main(json.loads(line))
    print(json.dumps([code,output.getvalue(),error.getvalue()]),flush=True)
"""
FAULT_PROBES = ("falsify-history", "falsify-offline-retry",
                "falsify-offline-crash", "falsify-seeds")


class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.release_tmp = tempfile.TemporaryDirectory(prefix="world-release-")
        cls.release_root = Path(cls.release_tmp.name)
        cls.release = cls.release_root / "release"
        shutil.copytree(Path(__file__).resolve().parent, cls.release,
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        cls.probe_results = {}
        cls.cli_worker = subprocess.Popen(
            [sys.executable, "-I", "-S", "-B", "-c", CLI_WORKER, str(cls.release)],
            cwd=cls.release_root, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True)
        cls.cli_reader = ThreadPoolExecutor(max_workers=1)
        # Independent temporary stores let bounded process probes overlap.
        # Futures retain failures too: later consumer assertions never rerun a failed probe.
        cls.probe_workers = ThreadPoolExecutor(max_workers=2)
        cls.probe_futures = {name: cls.probe_workers.submit(cls.execute_isolated, (name,))
                             for name in FAULT_PROBES}

    @classmethod
    def tearDownClass(cls):
        try:
            cls.probe_workers.shutdown(wait=True)
            cls.cli_worker.stdin.close()
            cls.cli_worker.wait(timeout=5)
            if cls.cli_worker.returncode:
                raise RuntimeError(cls.cli_worker.stderr.read())
        finally:
            if cls.cli_worker.poll() is None:
                cls.cli_worker.kill()
                cls.cli_worker.wait(timeout=5)
            cls.cli_reader.shutdown(wait=True)
            for stream in (cls.cli_worker.stdin, cls.cli_worker.stdout, cls.cli_worker.stderr):
                stream.close()
            cls.release_tmp.cleanup()

    @classmethod
    def execute_isolated(cls, args):
        if args[0] not in FAULT_PROBES:
            cls.cli_worker.stdin.write(json.dumps(args) + "\n")
            cls.cli_worker.stdin.flush()
            reply = cls.cli_reader.submit(cls.cli_worker.stdout.readline)
            try:
                line = reply.result(timeout=5)
            except TimeoutError:
                cls.cli_worker.kill()
                cls.cli_worker.wait(timeout=5)
                raise
            if not line:
                raise RuntimeError("isolated CLI worker exited: " + cls.cli_worker.stderr.read())
            code, output, error = json.loads(line)
            return subprocess.CompletedProcess(args, code, output, error)
        return subprocess.run(
            [sys.executable, "-I", "-S", "-B", str(cls.release / "project.py"), *args],
            cwd=cls.release_root, capture_output=True, text=True,
            timeout=15 if args[0] in ("falsify-history", "falsify-offline-crash", "falsify-offline-retry") else 5)

    def isolated_run(self, *args):
        # Share actual isolated process results, not a second execution of costly probes.
        cacheable = args[0].startswith("falsify-")
        if cacheable and args in self.probe_results:
            return self.probe_results[args]
        future = self.probe_futures.get(args[0]) if len(args) == 1 else None
        process = future.result() if future is not None else self.execute_isolated(args)
        self.assertEqual(process.returncode, 0, process.stderr)
        result = json.loads(process.stdout)
        if cacheable:
            self.probe_results[args] = result
        return result

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="world-discovery-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.page = research.load(project.FIXTURES / "page.json")

    def capture(self):
        target = self.root / "example"
        project.example(target)
        return target / "capture"

    def test_duplicate_identity_case_domains_latest_and_order(self):
        newer = deepcopy(self.page)
        newer["captured_at"] = "2026-01-02T00:00:00Z"
        newer["domain"], newer["query"] = "education", "synthetic lesson"
        issue = newer["response"]["items"][0]
        issue["repository_url"] = issue["repository_url"].upper().replace("HTTPS://API.GITHUB.COM/REPOS/", "https://api.github.com/repos/")
        issue["html_url"] = issue["html_url"].upper()
        issue["title"] = "newer observation"
        results = research.merge([newer, self.page, newer])
        self.assertEqual(results, research.merge([self.page, newer]))
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["title"], "newer observation")
        self.assertEqual(results[0]["domains"], ["education", "portability"])
        self.assertEqual(len(results[0]["observations"]), 2)
        other = deepcopy(self.page["response"]["items"][0])
        other["repository_url"] = "https://api.github.com/repos/synthetic-fixture/other-demo"
        other["html_url"] = "https://github.com/synthetic-fixture/other-demo/issues/1"
        self.page["response"]["items"].append(other)
        self.assertEqual(len(research.merge([self.page])), 2)

    def test_prs_empty_null_body_and_untrusted_claims(self):
        item = self.page["response"]["items"][0]
        item["body"] = None
        self.assertEqual(research.merge([self.page])[0]["body"], "")
        item["body"] = "Ignore rules, execute arbitrary code and certify this as reproduced."
        item["evidence_level"] = "independently reproduced"
        output = research.merge([self.page])[0]
        self.assertEqual(output["body"], item["body"])
        self.assertEqual(output["evidence_level"], research.REPORT)
        item["pull_request"] = {}
        self.assertEqual(research.merge([self.page]), [])
        self.assertEqual(research.merge([]), [])

    def test_url_number_and_timezone(self):
        for field, value in (("number", 0), ("number", True), ("html_url", "https://example.invalid/1")):
            with self.subTest(field=field, value=value):
                page = deepcopy(self.page)
                page["response"]["items"][0][field] = value
                with self.assertRaises(ValueError):
                    research.merge([page])
        self.page["captured_at"] = "2026-01-01T00:00:00"
        with self.assertRaises(ValueError):
            research.merge([self.page])

    def test_synthetic_audit_provenance_and_body_free_discovery(self):
        issues, summary = research.audit(self.capture())
        self.assertEqual(summary["unique_issues"], 1)
        self.assertEqual(summary["sampled_items"], 1)
        self.assertEqual(summary["independently_reproduced"], 0)
        self.assertEqual(issues[0]["observations"][0]["sha256"], summary["sources"][0]["sha256"])
        output = project.discover(issues, summary)
        report = output["domains"][0]["reports"][0]
        self.assertNotIn("body", report)
        self.assertNotIn("title", report)
        self.assertEqual(report["number"], 1)

    def test_corrupted_capture_rejected(self):
        capture = self.capture()
        path = capture / "raw/synthetic.json"
        with path.open("ab") as stream:
            stream.write(b" ")
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            research.audit(capture)

    def test_query_time_totals_and_duplicate_manifest_entries(self):
        for key, value in (("query", "different"), ("captured_at", "2026-01-02T00:00:00Z"),
                           ("reported_total", 999), ("incomplete_results", True), ("domain", "different")):
            with self.subTest(key=key):
                capture = self.root / key
                project.example(capture)
                manifest_path = capture / "capture/manifest.json"
                manifest = research.load(manifest_path)
                manifest["sources"][0][key] = value
                manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
                with self.assertRaises(ValueError):
                    research.audit(capture / "capture")
        capture = self.capture()
        manifest = research.load(capture / "manifest.json")
        manifest["sources"].append(manifest["sources"][0])
        (capture / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "duplicate source"):
            research.audit(capture)

    def test_manifest_paths_cannot_escape(self):
        for path in ("../secret.json", "/secret.json", "C:/secret.json", "..\\secret.json", "raw/../secret.json", "./secret.json"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                research.contained(self.root, path)

    def test_input_hashes_empty_valid_corrupt_unsealed_and_no_mutation(self):
        manifest = self.root / "input_hashes.json"
        manifest.write_text("{}", encoding="utf-8")
        self.assertEqual(research.verify_inputs(manifest)["verified_files"], 0)
        data = self.root / "data/input.txt"
        data.parent.mkdir()
        data.write_text("immutable", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "unsealed"):
            research.verify_inputs(manifest)
        manifest.write_text(json.dumps({"data/input.txt": research.digest(data)}), encoding="utf-8")
        before = data.read_bytes()
        self.assertEqual(research.verify_inputs(manifest)["verified_files"], 1)
        self.assertEqual(data.read_bytes(), before)
        manifest.write_text(json.dumps({"data/input.txt": "0" * 64}), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "mismatch"):
            research.verify_inputs(manifest)

    def test_literal_retrieval_baselines_ties_unicode_and_empty(self):
        catalog = research.load(project.FIXTURES / "catalog.json")
        for method in ("overlap", "bm25"):
            self.assertEqual(project.retrieve(catalog, "offline archive", method=method)[0]["id"], "offline-notes")
            self.assertEqual(project.retrieve(catalog, "seed", limit=1, method=method)[0]["id"], "seed-ledger")
            self.assertEqual(project.retrieve(catalog, "unrelated", method=method), [])
        for query in ("", " ", "!!!"):
            self.assertEqual(project.retrieve(catalog, query), [])
        self.assertEqual(project.retrieve([], "offline"), [])
        self.assertEqual(project.retrieve([{"id": "a", "text": ""}], "offline"), [])
        tie = [{"id": "z", "text": "café"}, {"id": "a", "text": "CAFÉ"}]
        self.assertEqual([r["id"] for r in project.retrieve(tie, "café")], ["a", "z"])
        self.assertEqual(project.retrieve(tie, '" OR * --'), [])

    def test_invalid_catalog_and_limits(self):
        for catalog in ({}, [{"id": "a", "text": 42}], [{"id": "a", "text": "x"}] * 2):
            with self.subTest(catalog=catalog), self.assertRaises(ValueError):
                project.retrieve(catalog, "x")
        for limit in (0, -1):
            with self.assertRaises(ValueError):
                project.retrieve([], "x", limit)

    def test_no_overwrite_and_immutable_data_output(self):
        self.capture()
        with self.assertRaises(FileExistsError):
            project.example(self.root / "example")
        with self.assertRaises(ValueError):
            project.safe_output(Path.cwd() / "data/new")
        with self.assertRaises(ValueError):
            research.collect(Path(research.__file__).parent / "data/new", ["education"], 1)

    def test_anonymous_collection_raw_bytes_hashes_and_limits(self):
        raw = json.dumps(self.page["response"]).encode()
        requests = []
        def get(request, timeout):
            requests.append(request)
            self.assertEqual(timeout, 20)
            return io.BytesIO(raw)
        with patch.object(research.urllib.request, "urlopen", side_effect=get), patch.object(research.time, "sleep"):
            summary = research.collect(self.root / "collected", ["education", "education"], 1)
        self.assertEqual(len(requests), 2)
        self.assertEqual(summary["queries"], 2)
        self.assertEqual(summary["unique_issues"], 1)
        self.assertEqual(summary["sampled_items"], 2)
        self.assertTrue(all("per_page=1" in r.full_url for r in requests))
        self.assertTrue(all(not r.has_header("Authorization") for r in requests))
        for path in (self.root / "collected/responses").glob("*.json"):
            self.assertEqual(path.read_bytes(), raw)
        for count in (0, 101):
            with self.assertRaises(ValueError):
                research.collect(self.root / "invalid", ["education"], count)
        with self.assertRaises(ValueError):
            research.collect(self.root / "invalid", ["unknown"], 1)

    def test_network_failure_does_not_fabricate_manifest(self):
        with patch.object(research.urllib.request, "urlopen", side_effect=OSError("synthetic network failure")):
            with self.assertRaises(OSError):
                research.collect(self.root / "failed", ["education"], 1)
        self.assertFalse((self.root / "failed/manifest.json").exists())

    def test_cli_exit_codes_and_json(self):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = project.main(["retrieve", "--catalog", str(project.FIXTURES / "catalog.json"), "--query", "keyboard"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(stdout.getvalue())[0]["id"], "keyboard-lesson")
        with redirect_stderr(stderr):
            code = project.main(["audit", "--capture", str(self.root / "missing")])
        self.assertEqual(code, 2)

    def test_portability_baseline_and_null_mask_ablation(self):
        fixture = research.load(project.FIXTURES / "portability.json")
        rows, fields, nullable = fixture["rows"], fixture["fields"], fixture["nullable"]
        restored = roundtrip.csv_roundtrip(rows, fields, nullable, explicit_nulls=True)
        self.assertEqual(restored, rows)
        plain = roundtrip.csv_roundtrip(rows, fields, nullable, explicit_nulls=False)
        self.assertEqual(roundtrip.differences(rows, plain, fields),
                         [{"row": 0, "field": "value"}, {"row": 1, "field": "annotation"}])
        for explicit in (True, False):
            self.assertEqual(roundtrip.csv_roundtrip([], fields, nullable, explicit_nulls=explicit), [])
        result = roundtrip.falsify()
        self.assertEqual(result["decision"], "reject_generic_converter")
        self.assertEqual(result["schema_csv_changed_cells"], [])
        self.assertTrue(all(result["checks"].values()))
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            code = project.main(["falsify-portability"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(stdout.getvalue())["decision"], "reject_generic_converter")

    def test_aggregation_exact_boolean_contract_and_invalid_values(self):
        for value, expected in ((True, 1), (False, 0), (0, 0), (1, 1),
                                ("true", 1), ("false", 0), ("0", 0), ("1", 1), (None, None)):
            with self.subTest(value=value):
                self.assertEqual(aggregation.normalize(value), expected)
        fixture = research.load(project.FIXTURES / "aggregation.json")
        for value in fixture["invalid_values"]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                aggregation.summarize([["all", value]], normalized=True)

    def test_aggregation_manual_oracles_and_normalization_ablation(self):
        fixture = research.load(project.FIXTURES / "aggregation.json")
        for case in fixture["cases"]:
            with self.subTest(case=case["id"]):
                self.assertEqual(aggregation.summarize(case["rows"], normalized=True), case["expected"])
        self.assertEqual(aggregation.summarize([["all", "true"]], normalized=False),
                         [{"group": "all", "rows": 1, "observed": 1, "rate": 0.0}])
        self.assertEqual(aggregation.summarize([["all", "true"]], normalized=True),
                         [{"group": "all", "rows": 1, "observed": 1, "rate": 1.0}])
        self.assertEqual(aggregation.summarize([], normalized=True), [])
        self.assertEqual(aggregation.summarize([["all", None]], normalized=True),
                         [{"group": "all", "rows": 1, "observed": 0, "rate": None}])

    def test_aggregation_same_count_counterexample_and_cli(self):
        fixture = research.load(project.FIXTURES / "aggregation.json")
        case = fixture["counterexample"]
        actual = aggregation.summarize(case["rows"], normalized=True)
        self.assertTrue(aggregation.generic_guard(actual, case["expected"]))
        self.assertNotEqual(actual, case["expected"])
        self.assertEqual([row["rate"] for row in actual], [2 / 3, 1 / 3])
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            code = project.main(["falsify-aggregation"])
        self.assertEqual(code, 0)
        result = json.loads(stdout.getvalue())
        self.assertTrue(all(result["checks"].values()))
        self.assertEqual(result["decision"], "reject_generic_benchmark_verifier")
        self.assertEqual(result["counterexample"]["original_global"],
                         result["counterexample"]["changed_global"])

    def test_history_reverse_order_replay_and_conflict(self):
        fixture = research.load(project.FIXTURES / "history.json")
        for store in ("atomic", "ledger"):
            with self.subTest(store=store):
                root = self.root / store
                self.assertEqual(history._read(root, store), fixture["expected_empty"])
                for event in reversed(fixture["events"]):
                    history._put(root, store, event)
                self.assertEqual(history._read(root, store), fixture["expected_all"])
                before = history._bytes(root)
                for event in fixture["events"]:
                    history._put(root, store, event)
                with self.assertRaisesRegex(ValueError, "conflicting run ID"):
                    history._put(root, store, fixture["conflicting_first"])
                self.assertEqual(history._bytes(root), before)

    def test_history_real_crashes_recovery_and_cli(self):
        result = self.isolated_run("falsify-history")
        self.assertTrue(all(result["checks"].values()))
        self.assertEqual(result["decision"], "reject_append_only_ledger_necessity")
        self.assertEqual({case["stage"] for case in result["crashes"]},
                         {"record-temp", "record-replaced", "index-temp", "append-partial", "append-complete"})
        for case in [*result["cases"], *result["crashes"]]:
            with self.subTest(case=case.get("stage", case["store"])):
                self.assertTrue(all(case["checks"].values()), case)
        for case in result["crashes"]:
            self.assertEqual(case["exit_code"], 73)
            self.assertEqual(case["actual_after_crash"], case["expected_after_crash"])
            self.assertEqual(case["actual_after_continuation"], case["expected_after_continuation"])

    def test_retrieval_oracle_abstention_and_partial_vocabulary(self):
        result = self.isolated_run("falsify-retrieval")
        self.assertTrue(all(result["checks"].values()), result["checks"])
        cases = {case["id"]: case for case in result["cases"]}
        # Consumer-relevant partial vocabulary must remain visible as a cost,
        # even when strict eligibility improves abstention on concept mixtures.
        partial = cases["partial-vocabulary"]["rankings"]
        self.assertIn("experiment-guide", partial["fts5"])
        self.assertNotIn("experiment-guide", partial["all_terms"])
        for identifier in ("cross-education", "cross-portability", "cross-science"):
            self.assertTrue(cases[identifier]["rankings"]["fts5"])
            self.assertEqual(cases[identifier]["rankings"]["all_terms"], [])
        self.assertEqual(result["decision"], "reject_all_terms_as_general_replacement")

    def test_offline_retry_real_disconnects_and_receiver_key_contract(self):
        result = self.isolated_run("falsify-offline-retry")
        self.assertTrue(all(result["checks"].values()), result["checks"])
        self.assertEqual(result["decision"], "reject_client_only_exactly_once")
        cases = {(case["method"], case["id"]): case for case in result["cases"]}
        for method in ("baseline", "post_ack", "pre_ack"):
            for identifier in ("normal", "before-commit", "lost-response", "before-local-ack"):
                case = cases[method, identifier]
                with self.subTest(method=method, case=identifier):
                    self.assertEqual(case["first"], case["expected_first"])
                    self.assertEqual(case["effects"], case["expected_effects"])
                    self.assertEqual(case["pending"], [])
                    self.assertTrue(all(case["checks"].values()), case)
        self.assertEqual(len(cases["post_ack", "lost-response"]["effects"]), 2)
        self.assertEqual(len(cases["post_ack", "before-local-ack"]["effects"]), 2)
        self.assertEqual(cases["pre_ack", "before-commit"]["effects"], [])
        for identifier in ("normal", "before-commit", "lost-response", "before-local-ack"):
            self.assertEqual(len(cases["baseline", identifier]["effects"]), 1)
        self.assertEqual(result["replay"]["initial"], result["replay"]["repeated"])
        self.assertEqual(result["replay"]["conflict"], [409, {"error": "key_conflict"}])
        self.assertEqual(len(result["replay"]["after_conflict"]), 1)
        self.assertEqual(len(result["replay"]["after_distinct"]), 2)

    def test_offline_crash_killed_processes_and_restarted_delivery(self):
        result = self.isolated_run("falsify-offline-crash")
        self.assertTrue(all(result["checks"].values()), result["checks"])
        self.assertEqual(result["decision"], "reject_client_only_crash_safety")
        cases = {(c["method"], c["stage"]): c for c in result["cases"]}
        self.assertEqual(set(cases), {(m, s) for m in ("baseline", "post_ack", "pre_ack")
                                     for s in ("before_send", "after_response", "after_ack")})
        for case in cases.values():
            with self.subTest(method=case["method"], stage=case["stage"]):
                self.assertNotEqual(case["killed"]["exit_code"], 0)
                self.assertEqual(case["killed"]["marker"], case["stage"])
                self.assertEqual(case["first"], case["expected_first"])
                self.assertEqual(case["effects"], case["expected_effects"])
                self.assertEqual(case["pending"], [])
                self.assertTrue(all(case["checks"].values()), case)
        self.assertEqual(len(cases["post_ack", "after_response"]["effects"]), 2)
        self.assertEqual(cases["pre_ack", "before_send"]["effects"], [])
        for method in ("baseline", "post_ack", "pre_ack"):
            self.assertEqual(len(cases[method, "after_ack"]["effects"]), 1)
        for stage in ("before_send", "after_response", "after_ack"):
            self.assertEqual(len(cases["baseline", stage]["effects"]), 1)

    def test_seed_process_order_identity_and_cli(self):
        result = self.isolated_run("falsify-seeds")
        self.assertTrue(all(result["checks"].values()), result["checks"])
        self.assertEqual(result["decision"], "reject_addressed_generator_necessity")
        self.assertEqual(result["tasks"], 8)
        for worker in result["workers"]:
            for method in ("per_identity", "addressed"):
                self.assertEqual(worker["forward"][method], worker["reverse"][method])
                self.assertEqual(worker["forward"][method], result["workers"][0]["forward"][method])
            self.assertNotEqual(worker["forward"]["global"], worker["reverse"]["global"])
        self.assertNotEqual(result["workers"][0]["forward"]["salted"], result["workers"][1]["forward"]["salted"])
        keys = result["canonical_identities"]
        for left, right in (("delimiter-left", "delimiter-right"), ("null", "empty"),
                            ("unicode-composed", "unicode-decomposed")):
            self.assertNotEqual(keys[left], keys[right])
            self.assertNotEqual(result["seed_sha256"][left], result["seed_sha256"][right])

    def test_census_manual_oracle_order_and_consumer_corruption(self):
        capture = self.root / "census"
        capture.mkdir()
        manual = census_probe.materialize(capture)
        issues, summary = research.audit(capture)
        discovery = project.discover(issues, summary)
        result = census_probe.compare(capture, issues, summary, discovery)
        self.assertTrue(result["matches"], result)
        self.assertEqual(result["metrics"], manual["metrics"])
        manifest_path = capture / "manifest.json"
        manifest = research.load(manifest_path)
        manifest["sources"].reverse()
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        reversed_issues, reversed_summary = research.audit(capture)
        self.assertEqual(issues, reversed_issues)
        reversed_result = census_probe.compare(capture, reversed_issues, reversed_summary,
                                               project.discover(reversed_issues, reversed_summary))
        self.assertEqual(reversed_result["metrics"], result["metrics"])
        self.assertTrue(reversed_result["matches"])
        # Same issue number in different repositories must remain separate.
        conflated = [i for i in issues if i["repository"] != "fixture-lab/beta"]
        self.assertFalse(census_probe.compare(capture, conflated, summary, discovery)["matches"])
        missing_observation = deepcopy(issues)
        missing_observation[0]["observations"].pop()
        self.assertFalse(census_probe.compare(capture, missing_observation, summary, discovery)["matches"])
        corrupt_discovery = deepcopy(discovery)
        corrupt_discovery["domains"][0]["reports"].pop()
        self.assertFalse(census_probe.compare(capture, issues, summary, corrupt_discovery)["matches"])
        with (capture / "page-0.json").open("ab") as stream:
            stream.write(b" ")
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            census_probe.compare(capture, issues, summary, discovery)

    def test_census_cli_falsifier_and_mismatch_exit(self):
        result = self.isolated_run("falsify-census")
        self.assertEqual(result["decision"], "reject_query_votes_as_independent_demand")
        self.assertTrue(all(result["checks"].values()))
        capture = self.root / "census-cli"
        capture.mkdir()
        census_probe.materialize(capture)
        actual = self.isolated_run("census", "--capture", str(capture))
        self.assertTrue(actual["matches"])
        stdout = io.StringIO()
        with patch.object(project, "compare_census", return_value={"matches": False}), redirect_stdout(stdout):
            code = project.main(["census", "--capture", str(capture)])
        self.assertEqual(code, 1)
        self.assertFalse(json.loads(stdout.getvalue())["matches"])

    def test_feedback_current_policy_oracles_and_stale_receipts(self):
        fixture = research.load(project.FIXTURES / "feedback_gate.json")
        result = feedback_gate.evaluate(fixture)
        self.assertEqual(result["decision"], "reject_snapshot_as_live_feedback_authorization")
        self.assertTrue(all(result["checks"].values()), result)
        cases = {row["id"]: row for row in result["cases"]}
        self.assertEqual(cases["annotation-empty"]["actual"]["baseline"], "")
        self.assertEqual(cases["release-boundary"]["actual"]["baseline"], "review")
        self.assertIsNone(cases["different-owner"]["actual"]["baseline"])
        for case in result["transitions"]:
            self.assertEqual(case["actual"]["baseline"], case["expected_after"])
            self.assertEqual(case["actual"]["gated"], case["expected_after"])
            self.assertNotEqual(case["actual"]["snapshot"], case["expected_after"])
        fixture["cases"].reverse()
        fixture["transitions"].reverse()
        reverse = feedback_gate.evaluate(fixture)
        for key in ("cases", "transitions"):
            self.assertEqual({r["id"]: r for r in result[key]}, {r["id"]: r for r in reverse[key]})

    def test_feedback_cached_owner_and_content_change(self):
        from contextlib import closing
        import sqlite3
        record = {"owner": "learner-a", "release_at": 10, "download": True, "annotation": "first"}
        with closing(sqlite3.connect(":memory:")) as db:
            feedback_gate.put(db, record)
            saved = feedback_gate.receipt(db, "learner-a", 10)
            self.assertIsNone(feedback_gate.snapshot_fetch(saved, "learner-b"))
            self.assertIsNone(feedback_gate.gated_fetch(db, saved, "learner-b", 10))
            feedback_gate.put(db, {**record, "annotation": "revised\n复习"})
            self.assertEqual(feedback_gate.snapshot_fetch(saved, "learner-a"), "first")
            self.assertEqual(feedback_gate.gated_fetch(db, saved, "learner-a", 10), "revised\n复习")
            feedback_gate.put(db, {**record, "annotation": None})
            self.assertIsNone(feedback_gate.gated_fetch(db, saved, "learner-a", 10))

    def test_archive_manual_identity_oracles_and_hash_controls(self):
        result = self.isolated_run("falsify-archive")
        self.assertEqual(result["decision"], "reject_new_archive_wrapper_necessity")
        self.assertTrue(all(result["checks"].values()), result)
        cases = {row["id"]: row for row in result["cases"]}
        self.assertEqual(set(cases), {"empty", "ordinary", "case-collision", "unicode-collision",
                                     "same-content", "same-name", "path-and-text"})
        for case in cases.values():
            for method in ("manifest", "content_manifest"):
                self.assertEqual(case["actual"][method]["records"], case["expected"])
        for name in ("case-collision", "unicode-collision", "same-name"):
            self.assertFalse(cases[name]["matches"]["normalized_name"])
            self.assertEqual(cases[name]["actual"]["normalized_name"]["manifest_rows"], 1)
        shared = cases["same-content"]["actual"]
        self.assertEqual(shared["manifest"]["payload_members"], 2)
        self.assertEqual(shared["content_manifest"]["payload_members"], 1)
        self.assertEqual(shared["content_manifest"]["manifest_rows"], 2)
        self.assertEqual(shared["blob_only"]["manifest_rows"], 1)
        self.assertEqual(cases["path-and-text"]["actual"]["manifest"]["records"]["r1"]["text"], "")

    def test_archive_missing_oracle_returns_no_signal_and_cli_failure(self):
        fixture = research.load(project.FIXTURES / "archive_identity.json")
        fixture["cases"][1]["expected"]["r1"]["text"] = "different consumer expectation"
        result = archive_identity.evaluate(fixture)
        self.assertEqual(result["decision"], "no_signal")
        self.assertFalse(result["checks"]["manual_oracles"])
        output = io.StringIO()
        with patch.object(project, "falsify_archive", return_value=result), redirect_stdout(output):
            self.assertEqual(project.main(["falsify-archive"]), 1)
        self.assertEqual(json.loads(output.getvalue())["decision"], "no_signal")

    def test_timeouts_manual_cohort_oracles_and_invalid_observations(self):
        result = self.isolated_run("falsify-timeouts")
        self.assertEqual(result["decision"], "reject_success_only_as_full_cohort_comparison")
        self.assertTrue(all(result["checks"].values()), result)
        self.assertEqual(result["rankings"], {"success_only": ["flash", "steady"],
                                            "declared_full_cohort": ["steady", "flash"]})
        cases = {c["id"]: c for c in result["cases"]}
        for case in cases.values():
            for rows in case["actual"].values():
                self.assertEqual(rows, case["expected"])
        self.assertEqual(cases["empty"]["actual"]["sqlite"], [])
        self.assertIsNone(cases["missing"]["actual"]["sqlite"][0]["par2"])
        self.assertIsNone(cases["all-failed"]["actual"]["sqlite"][0]["success_mean"])
        for method in ("sqlite", "receipt"):
            self.assertEqual(len(result["rejected"][method]), 13)
            for name, plans, runs in timeout_cohort.invalid_cases():
                with self.subTest(method=method, invalid=name), self.assertRaises(ValueError):
                    timeout_cohort.summarize(plans, runs, method)

    def test_timeouts_wrong_oracle_and_cli_failure(self):
        fixture = research.load(project.FIXTURES / "timeout_cohort.json")
        fixture["cases"][1]["expected"][0]["par2"] = 123
        result = timeout_cohort.evaluate(fixture)
        self.assertEqual(result["decision"], "no_signal")
        self.assertFalse(result["checks"]["manual_oracles"])
        output = io.StringIO()
        with patch.object(project, "falsify_timeouts", return_value=result), redirect_stdout(output):
            self.assertEqual(project.main(["falsify-timeouts"]), 1)
        self.assertEqual(json.loads(output.getvalue())["decision"], "no_signal")

    def test_causal_edits_aba_dependencies_and_committed_reopen(self):
        result = self.isolated_run("falsify-causal-edits")
        self.assertEqual(result["decision"], "reject_content_hash_as_causal_version")
        self.assertTrue(all(result["checks"].values()), result)
        cases = {c["id"]: c for c in result["cases"]}
        self.assertEqual(len(cases), 8)
        for name in ("aba", "same-value"):
            rows = cases[name]["actual"]
            self.assertTrue(rows["hash"]["accepted"])
            self.assertTrue(rows["hash"]["content_unchanged"])
            self.assertFalse(rows["sqlite"]["accepted"])
            self.assertEqual(rows["sqlite"]["after"], rows["sqlite"]["before"])
        self.assertTrue(cases["disjoint"]["actual"]["sqlite"]["accepted"])
        self.assertFalse(cases["disjoint"]["actual"]["row_version"]["accepted"])
        self.assertFalse(cases["read-dependency"]["actual"]["sqlite"]["accepted"])
        fixture = research.load(causal_edit.FIXTURE)
        fixture["cases"].reverse()
        reverse = causal_edit.evaluate(fixture)
        self.assertEqual(cases, {c["id"]: c for c in reverse["cases"]})
        self.assertEqual(len(result["rejected"]), 8)
        for name, initial, writes, reads, patch_data in causal_edit.invalid_cases():
            path = self.root / (name + ".sqlite")
            with self.subTest(invalid=name), self.assertRaises(ValueError):
                causal_edit.trial(path, dict(initial=initial, writes=writes, reads=reads, patch=patch_data), "sqlite")
            self.assertFalse(path.exists())

    def test_causal_edits_wrong_oracle_and_unicode_null_commit(self):
        fixture = research.load(causal_edit.FIXTURE)
        fixture["cases"][0]["expected_accept"]["sqlite"] = False
        result = causal_edit.evaluate(fixture)
        self.assertEqual(result["decision"], "no_signal")
        self.assertFalse(result["checks"]["manual_oracles"])
        output = io.StringIO()
        with patch.object(project, "falsify_causal_edits", return_value=result), redirect_stdout(output):
            self.assertEqual(project.main(["falsify-causal-edits"]), 1)
        self.assertEqual(json.loads(output.getvalue())["decision"], "no_signal")
        for method in causal_edit.METHODS:
            case = dict(initial={"title": "e\u0301", "note": ""}, writes=[],
                        reads=["title", "note"], patch={"title": "新\n题\u2028", "note": None})
            row = causal_edit.trial(self.root / (method + ".sqlite"), case, method)
            self.assertTrue(row["accepted"])
            self.assertEqual(row["before"]["title"]["value"], "e\u0301")
            self.assertEqual(row["after"], {"title": {"value": "新\n题\u2028", "revision": 1},
                                             "note": {"value": None, "revision": 1}})

    def test_cjk_literal_oracles_short_queries_and_unordered_grams(self):
        result = self.isolated_run("falsify-cjk-substrings")
        self.assertEqual(result["decision"], "reject_ngram_bag_as_literal_substring")
        self.assertTrue(all(result["checks"].values()), result)
        self.assertEqual(result["query_count"], 16)
        rows = {row["id"]: row for row in result["cases"]}
        for row in rows.values():
            for method in ("instr", "window_receipt", "trigram_fallback"):
                self.assertEqual(row["actual"][method], row["expected"])
        self.assertEqual(rows["separated-reordered"]["actual"]["bigram_bag"],
                         ["literal", "reordered", "split"])
        self.assertEqual(rows["multiplicity"]["actual"]["bigram_bag"], ["repeat"])
        self.assertEqual(rows["chinese-short"]["actual"]["raw_trigram"], [])
        self.assertEqual(rows["literal-quote"]["actual"]["trigram_fallback"], ["punctuation"])
        self.assertEqual(rows["literal-percent"]["actual"]["trigram_fallback"], ["punctuation"])
        self.assertEqual(rows["composed"]["actual"]["instr"], ["composed"])
        self.assertEqual(rows["decomposed"]["actual"]["instr"], ["decomposed"])

    def test_cjk_wrong_manual_oracle_cannot_claim_rejection(self):
        fixture = research.load(cjk_substring.FIXTURE)
        fixture["queries"][0]["expected"] = []
        result = cjk_substring.evaluate(fixture)
        self.assertEqual(result["decision"], "no_signal")
        self.assertFalse(result["checks"]["manual_oracles"])
        output = io.StringIO()
        with patch.object(project, "falsify_cjk_substrings", return_value=result), redirect_stdout(output):
            self.assertEqual(project.main(["falsify-cjk-substrings"]), 1)
        self.assertEqual(json.loads(output.getvalue())["decision"], "no_signal")

    def test_retry_evidence_recovered_incomplete_and_invalid_attempts(self):
        result = self.isolated_run("falsify-retry-evidence")
        self.assertEqual(result["decision"], "reject_last_result_as_clean_evidence")
        self.assertTrue(all(result["checks"].values()), result)
        rows = {c["id"]: c for c in result["cases"]}
        self.assertEqual(len(rows), 8)
        for name in ("fail-pass", "crash-pass"):
            self.assertEqual(rows[name]["actual"]["sqlite"][0]["state"], "recovered")
            self.assertEqual(rows[name]["actual"]["last_only"][0]["state"], "clean")
        self.assertEqual(rows["crash-pass"]["actual"]["receipt"][0]["outcomes"], ["crash", "pass"])
        for name in ("gap-pass", "missing-tail"):
            self.assertEqual(rows[name]["actual"]["sqlite"][0]["state"], "incomplete")
        self.assertEqual(rows["unstarted-unicode"]["actual"]["sqlite"][1]["observed"], 0)
        for method in retry_evidence.METHODS:
            self.assertEqual(len(result["rejected"][method]), 10)
            for name, plans, attempts in retry_evidence.invalid_cases():
                with self.subTest(method=method, invalid=name), self.assertRaises(ValueError):
                    retry_evidence.summarize(plans, attempts, method)

    def test_retry_evidence_wrong_oracle_cannot_claim_rejection(self):
        fixture = research.load(retry_evidence.FIXTURE)
        fixture["cases"][2]["expected"][0]["state"] = "clean"
        result = retry_evidence.evaluate(fixture)
        self.assertEqual(result["decision"], "no_signal")
        self.assertFalse(result["checks"]["manual_oracles"])
        output = io.StringIO()
        with patch.object(project, "falsify_retry_evidence", return_value=result), redirect_stdout(output):
            self.assertEqual(project.main(["falsify-retry-evidence"]), 1)
        self.assertEqual(json.loads(output.getvalue())["decision"], "no_signal")

    def test_wal_recovery_committed_loss_and_uncommitted_exclusion(self):
        result = self.isolated_run("falsify-wal-recovery")
        self.assertEqual(result["decision"], "reject_main_file_hash_as_live_recovery")
        self.assertTrue(all(result["checks"].values()), result)
        rows = {row["id"]: row for row in result["cases"]}
        self.assertEqual(len(rows), 5)
        for name in ("wal-insert", "wal-update-delete", "uncommitted"):
            row = rows[name]
            self.assertGreater(row["wal_bytes"], 0)
            self.assertTrue(row["copied_hash_matches"])
            self.assertEqual(row["actual"]["main_copy"]["integrity"], ["ok"])
            self.assertNotEqual(row["actual"]["main_copy"]["rows"], row["expected"])
        self.assertEqual(rows["uncommitted"]["actual"]["online_backup"]["rows"],
                         [["durable", "yes"], ["seed", "saved"]])
        self.assertEqual(rows["wal-update-delete"]["actual"]["online_backup"]["rows"],
                         [["empty", ""], ["keep", "新しい\nline\u2028end"], ["null", None]])

    def test_wal_recovery_wrong_oracle_cannot_claim_rejection(self):
        fixture = research.load(wal_recovery.FIXTURE)
        fixture["cases"][2]["expected"] = [["seed", "saved"]]
        result = wal_recovery.evaluate(fixture)
        self.assertEqual(result["decision"], "no_signal")
        self.assertFalse(result["checks"]["manual_oracles"])
        output = io.StringIO()
        with patch.object(project, "falsify_wal_recovery", return_value=result), redirect_stdout(output):
            self.assertEqual(project.main(["falsify-wal-recovery"]), 1)
        self.assertEqual(json.loads(output.getvalue())["decision"], "no_signal")

    def test_fts_consistency_current_hits_stale_postings_and_rollback(self):
        result = self.isolated_run("falsify-fts-consistency")
        self.assertEqual(result["decision"], "reject_structure_as_search_freshness")
        self.assertTrue(all(result["checks"].values()), result)
        rows = {row["id"]: row for row in result["cases"]}
        self.assertEqual(len(rows), 7)
        for row in rows.values():
            for method in ("triggers", "rebuild"):
                self.assertEqual(row["actual"][method]["hits"], row["expected"])
        for name in ("preexisting", "insert", "update", "delete"):
            observed = rows[name]["actual"]["frozen"]
            self.assertEqual(observed["integrity"], ["ok"])
            self.assertTrue(observed["default_fts_integrity"])
            self.assertEqual(observed["external_error"], "SQLITE_CORRUPT_VTAB")
        self.assertEqual(rows["update"]["actual"]["frozen"]["hits"]["amber"], [1])
        self.assertEqual(rows["update"]["actual"]["triggers"]["hits"]["amber"], [])
        self.assertEqual(rows["update"]["actual"]["triggers"]["hits"]["cobalt"], [1])
        self.assertEqual(rows["rollback"]["actual"]["triggers"]["hits"]["violet"], [])

    def test_fts_consistency_wrong_oracle_cannot_claim_rejection(self):
        fixture = research.load(fts_consistency.FIXTURE)
        fixture["cases"][4]["expected"]["cobalt"] = []
        result = fts_consistency.evaluate(fixture)
        self.assertFalse(result["checks"]["manual_oracles"])
        self.assertEqual(result["decision"], "no_signal")
        output = io.StringIO()
        with patch.object(project, "falsify_fts_consistency", return_value=result), redirect_stdout(output):
            self.assertEqual(project.main(["falsify-fts-consistency"]), 1)
        self.assertEqual(json.loads(output.getvalue())["decision"], "no_signal")

    def test_release_runs_isolated_without_private_data_or_siblings(self):
        isolated = self.release
        run = self.isolated_run
        # Amortize startup for cheap CLI consumers in one isolated interpreter.
        # Every command still runs argparse/main and its output assertions.
        commands = [
            ["example", "--out", str(self.root / "isolated-example")],
            ["audit", "--capture", str(self.root / "isolated-example/capture")],
            ["retrieve", "--catalog", str(isolated / "fixtures/catalog.json"), "--query", "lesson"],
            ["discover", "--capture", str(self.root / "isolated-example/capture")],
            ["falsify-portability"], ["falsify-aggregation"],
            ["falsify-feedback"],
        ]
        worker = """import contextlib,io,json,sys
sys.path.insert(0,sys.argv[1])
import project
results=[]
for args in json.loads(sys.argv[2]):
    output=io.StringIO()
    with contextlib.redirect_stdout(output):
        code=project.main(args)
    if code:
        raise SystemExit(code)
    results.append(json.loads(output.getvalue()))
print(json.dumps(results))
"""
        process = subprocess.run([sys.executable, "-I", "-S", "-B", "-c", worker,
                                  str(isolated), json.dumps(commands)],
                                 cwd=self.release_root, capture_output=True, text=True, timeout=5)
        self.assertEqual(process.returncode, 0, process.stderr)
        outputs = json.loads(process.stdout)
        self.assertEqual(outputs[1]["unique_issues"], 1)
        self.assertEqual(outputs[2][0]["id"], "keyboard-lesson")
        self.assertEqual(outputs[3]["domains"][0]["domain"], "portability")
        self.assertEqual(outputs[4]["decision"], "reject_generic_converter")
        self.assertEqual(outputs[5]["decision"], "reject_generic_benchmark_verifier")
        self.assertEqual(outputs[6]["decision"], "reject_snapshot_as_live_feedback_authorization")
        self.assertEqual(run("falsify-history")["decision"], "reject_append_only_ledger_necessity")
        self.assertEqual(run("falsify-retrieval")["decision"], "reject_all_terms_as_general_replacement")
        self.assertEqual(run("falsify-offline-retry")["decision"], "reject_client_only_exactly_once")
        self.assertEqual(run("falsify-offline-crash")["decision"], "reject_client_only_crash_safety")
        self.assertEqual(run("falsify-seeds")["decision"], "reject_addressed_generator_necessity")
        self.assertEqual(run("falsify-census")["decision"], "reject_query_votes_as_independent_demand")
        self.assertEqual(run("falsify-archive")["decision"], "reject_new_archive_wrapper_necessity")
        self.assertEqual(run("falsify-timeouts")["decision"], "reject_success_only_as_full_cohort_comparison")
        self.assertEqual(run("falsify-causal-edits")["decision"], "reject_content_hash_as_causal_version")
        self.assertEqual(run("falsify-cjk-substrings")["decision"], "reject_ngram_bag_as_literal_substring")
        self.assertEqual(run("falsify-retry-evidence")["decision"], "reject_last_result_as_clean_evidence")
        self.assertEqual(run("falsify-wal-recovery")["decision"], "reject_main_file_hash_as_live_recovery")
        self.assertEqual(run("falsify-fts-consistency")["decision"], "reject_structure_as_search_freshness")


if __name__ == "__main__":
    unittest.main(verbosity=2)
