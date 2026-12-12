"""Seconds-scale, synthetic-only consumer regression checks; no network."""
from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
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


class Checks(unittest.TestCase):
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
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            code = project.main(["falsify-history"])
        self.assertEqual(code, 0)
        result = json.loads(stdout.getvalue())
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
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            code = project.main(["falsify-retrieval"])
        self.assertEqual(code, 0)
        result = json.loads(stdout.getvalue())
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
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            code = project.main(["falsify-offline-retry"])
        self.assertEqual(code, 0)
        result = json.loads(stdout.getvalue())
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
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            code = project.main(["falsify-offline-crash"])
        self.assertEqual(code, 0)
        result = json.loads(stdout.getvalue())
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

    def test_release_runs_isolated_without_private_data_or_siblings(self):
        isolated = self.root / "release"
        isolated.mkdir()
        source = Path(__file__).resolve().parent
        for name in ("project.py", "research.py", "roundtrip.py", "aggregation.py", "history.py", "retrieval_probe.py", "offline_retry.py", "offline_crash.py"):
            shutil.copyfile(source / name, isolated / name)
        shutil.copytree(source / "fixtures", isolated / "fixtures")
        def run(*args):
            process = subprocess.run([sys.executable, "-I", str(isolated / "project.py"), *args],
                                     cwd=self.root, capture_output=True, text=True,
                                     timeout=15 if args[0] in ("falsify-history", "falsify-offline-crash", "falsify-offline-retry") else 5)
            self.assertEqual(process.returncode, 0, process.stderr)
            return json.loads(process.stdout)
        run("example", "--out", str(self.root / "isolated-example"))
        self.assertEqual(run("audit", "--capture", str(self.root / "isolated-example/capture"))["unique_issues"], 1)
        self.assertEqual(run("retrieve", "--catalog", str(isolated / "fixtures/catalog.json"), "--query", "lesson")[0]["id"], "keyboard-lesson")
        self.assertEqual(run("discover", "--capture", str(self.root / "isolated-example/capture"))["domains"][0]["domain"], "portability")
        self.assertEqual(run("falsify-portability")["decision"], "reject_generic_converter")
        self.assertEqual(run("falsify-aggregation")["decision"], "reject_generic_benchmark_verifier")
        self.assertEqual(run("falsify-history")["decision"], "reject_append_only_ledger_necessity")
        self.assertEqual(run("falsify-retrieval")["decision"], "reject_all_terms_as_general_replacement")
        self.assertEqual(run("falsify-offline-retry")["decision"], "reject_client_only_exactly_once")
        self.assertEqual(run("falsify-offline-crash")["decision"], "reject_client_only_crash_safety")


if __name__ == "__main__":
    unittest.main(verbosity=2)
