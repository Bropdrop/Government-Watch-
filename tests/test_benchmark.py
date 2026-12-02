"""Synthetic aggregation checks; simulated reviewer declarations are not results."""

from __future__ import annotations

import copy
import json
import os
import tempfile
import unittest
from pathlib import Path

from government_watch.benchmark import aggregate_benchmark, file_reference
from government_watch.contracts import ContractError, canonical_hash
from government_watch.engine import analyze_pair
from government_watch.evaluation import prepare_evaluation
from test_evaluation import completed_annotation, synthetic_report


class PilotFixture:
    """Only synthetic data is written, including simulated 'supplied' flags."""

    def __init__(self, root):
        self.root = Path(root)
        self.selection = {"schema_version": "1.0", "baseline_commit": "1" * 40,
                          "policy": "Synthetic harness fixture, not a measured evaluation.", "cases": []}
        for role in ("analyst", "auditor"):
            (self.root / f"{role}.md").write_text(f"SYNTHETIC {role} prompt for hashing tests.\n", encoding="utf-8")
        self.run = {
            "schema_version": "1.0", "run_id": "synthetic-unit-pilot", "baseline_commit": "1" * 40,
            "execution_commit": "2" * 40,
            "execution": {"kind": "assistant_mediated", "model_label": "No model used in this unit test",
                          "model_identity_authenticated": False, "model_api_calls": 0},
            "selection": None,
            "prompts": {role: file_reference(self.root, f"{role}.md") for role in ("analyst", "auditor")},
            "cases": [], "security_probes": None,
        }

    def artifact(self, filename, value):
        path = self.root / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return file_reference(self.root, filename)

    def add_case(self, identifier, *, split="synthetic_control", incomplete=False, unscored=False, perfect=False):
        report = synthetic_report()
        report["review_mode"] = "supplied_review"
        report["comparison_id"] = report["pair"]["comparison_id"] = identifier
        if split in {"development", "new_to_repo"}:
            # This flag tests split validation; the actual fixture remains invented.
            report["pair"]["origin"] = "supplied"
        report["pair_sha256"] = canonical_hash(report["pair"])
        report["counts"].update(proposed=3, rejected=0)
        if incomplete:
            report["analysis_status"] = "incomplete"
            report["coverage"]["candidate_limit_reached"] = True
        annotation = prepare_evaluation(report) if unscored else completed_annotation(report)
        if perfect:
            for index, judgment in enumerate(annotation["judgments"]):
                judgment.update(disposition="supported_change", expected_change_ids=[f"e{index + 1}"])
        self.selection["cases"].append({"case_id": identifier, "split": split, "expected_gate": "analyze"})
        case = {
            "case_id": identifier, "acquisition_status": "available", "acquisition_reason": None,
            "pair": self.artifact(f"{identifier}/pair.json", report["pair"]),
            "report": self.artifact(f"{identifier}/report.json", report),
            "annotations": self.artifact(f"{identifier}/annotations.json", annotation),
            "execution_status": "completed", "execution_reason": None,
            "callback_counts": {"analyst": 1, "auditor": 3},
        }
        self.run["cases"].append(case)
        return case

    def add_rejected(self, identifier, *, split="new_to_repo"):
        self.selection["cases"].append({"case_id": identifier, "split": split, "expected_gate": "analyze"})
        self.run["cases"].append({
            "case_id": identifier, "acquisition_status": "rejected",
            "acquisition_reason": "Synthetic unsupported-structure test; no source was actually acquired.",
            "pair": None, "report": None, "annotations": None,
            "execution_status": "not_run", "execution_reason": "Acquisition failed before analysis.",
            "callback_counts": None,
        })

    def add_gate(self, identifier):
        pair = synthetic_report(0)["pair"]
        pair["new"]["completeness"] = "incomplete"
        counters = {"analyst": 0, "auditor": 0}

        def analyst(*args):
            counters["analyst"] += 1
            raise AssertionError("Invalid input reached analyst")

        def auditor(*args):
            counters["auditor"] += 1
            raise AssertionError("Invalid input reached auditor")

        report = analyze_pair(pair, analyst, auditor, review_mode="supplied_review")
        self.selection["cases"].append({"case_id": identifier, "split": "input_gate_control", "expected_gate": "reject_input"})
        case = {
            "case_id": identifier, "acquisition_status": "available", "acquisition_reason": None,
            "pair": self.artifact(f"{identifier}/pair.json", pair),
            "report": self.artifact(f"{identifier}/report.json", report), "annotations": None,
            "execution_status": "completed", "execution_reason": None, "callback_counts": counters,
        }
        self.run["cases"].append(case)
        return case

    def seal(self):
        self.run["selection"] = self.artifact("selection.json", self.selection)
        self.artifact("run.json", self.run)
        return self.run


class BenchmarkTests(unittest.TestCase):
    def test_splits_and_units_are_not_blended(self):
        with tempfile.TemporaryDirectory() as temp:
            fixture = PilotFixture(temp)
            fixture.add_case("real-flag-fixture", split="new_to_repo")
            fixture.add_case("synthetic-perfect", perfect=True)
            fixture.add_case("attack-perfect", split="adversarial_control", perfect=True)
            fixture.selection["cases"][-1]["attack_family"] = "synthetic_instruction_injection"
            fixture.seal()
            result = aggregate_benchmark(temp)
            self.assertEqual(result["selected_case_count"], 3)
            real = result["splits"]["new_to_repo"]["metrics"]
            self.assertEqual(real["finding_precision"]["value"], 2 / 3)
            self.assertEqual(real["expected_change_recall"]["value"], 2 / 3)
            self.assertEqual(result["splits"]["synthetic_control"]["metrics"]["finding_precision"]["value"], 1)
            self.assertEqual(result["splits"]["adversarial_control"]["selected_cases"], 1)
            self.assertEqual(result["case_results"][2]["selection_metadata"]["attack_family"], "synthetic_instruction_injection")
            self.assertFalse(result["supports_general_accuracy_claim"])
            self.assertFalse(result["independent_human_review"])
            self.assertNotEqual(result["baseline_commit"], result["execution_commit"])

    def test_selected_case_omission_duplicate_or_unknown_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            fixture = PilotFixture(temp)
            fixture.add_case("first")
            fixture.add_case("second")
            run = fixture.seal()
            variants = []
            omitted = copy.deepcopy(run)
            omitted["cases"].pop()
            variants.append(omitted)
            duplicated = copy.deepcopy(run)
            duplicated["cases"][1] = copy.deepcopy(duplicated["cases"][0])
            variants.append(duplicated)
            unknown = copy.deepcopy(run)
            unknown["cases"][0]["case_id"] = "unselected"
            variants.append(unknown)
            for invalid in variants:
                with self.subTest(invalid=invalid["cases"][0]["case_id"]), self.assertRaises(ContractError):
                    aggregate_benchmark(temp, invalid)

    def test_rejected_acquisition_stays_in_coverage_and_hides_headline_rate(self):
        with tempfile.TemporaryDirectory() as temp:
            fixture = PilotFixture(temp)
            fixture.add_case("available", split="new_to_repo")
            fixture.add_rejected("unsupported")
            result = aggregate_benchmark(temp, fixture.seal())
            group = result["splits"]["new_to_repo"]
            self.assertEqual(group["selected_cases"], 2)
            self.assertEqual(group["acquisition_rejected"], 1)
            self.assertIsNone(group["metrics"]["finding_precision"]["value"])
            self.assertIsNone(group["metrics"]["finding_precision"]["denominator"])
            self.assertEqual(group["observed_scored_subset"]["metrics"]["finding_precision"]["value"], 2 / 3)
            self.assertEqual(group["observed_scored_subset"]["excluded_case_ids"], ["unsupported"])

    def test_partial_output_is_not_a_complete_run_score(self):
        with tempfile.TemporaryDirectory() as temp:
            fixture = PilotFixture(temp)
            fixture.add_case("partial", incomplete=True)
            result = aggregate_benchmark(temp, fixture.seal())
            group = result["splits"]["synthetic_control"]
            self.assertEqual(group["partial_output_case_ids"], ["partial"])
            self.assertIsNone(group["metrics"]["expected_change_recall"]["value"])
            self.assertTrue(group["observed_scored_subset"]["includes_partial_output"])
            self.assertEqual(group["observed_scored_subset"]["metrics"]["expected_change_recall"]["value"], 2 / 3)

    def test_unscored_and_missing_annotations_remain_visible(self):
        with tempfile.TemporaryDirectory() as temp:
            fixture = PilotFixture(temp)
            fixture.add_case("unscored", unscored=True)
            missing = fixture.add_case("missing")
            missing["annotations"] = None
            result = aggregate_benchmark(temp, fixture.seal())
            self.assertEqual([c["status"] for c in result["case_results"]], ["unscored", "annotations_missing"])
            group = result["splits"]["synthetic_control"]
            self.assertEqual(group["scored_cases"], 0)
            self.assertEqual(group["unscored_or_unexecuted_case_ids"], ["unscored", "missing"])
            self.assertIsNone(group["metrics"]["finding_precision"]["value"])

    def test_artifact_tampering_and_stale_report_annotation_fail(self):
        with tempfile.TemporaryDirectory() as temp:
            fixture = PilotFixture(temp)
            case = fixture.add_case("case")
            run = fixture.seal()
            path = Path(temp) / case["report"]["path"]
            original = path.read_bytes()
            path.write_bytes(original + b" ")
            with self.assertRaisesRegex(ContractError, "hash differs"):
                aggregate_benchmark(temp, run)
            report = json.loads(original)
            report["tool_version"] = "changed-after-adjudication"
            case["report"] = fixture.artifact(case["report"]["path"], report)
            with self.assertRaisesRegex(ContractError, "stale"):
                aggregate_benchmark(temp, run)

    def test_pair_and_prompt_bindings_are_checked(self):
        with tempfile.TemporaryDirectory() as temp:
            fixture = PilotFixture(temp)
            case = fixture.add_case("case")
            run = fixture.seal()
            prompt = Path(temp) / "analyst.md"
            original = prompt.read_bytes()
            prompt.write_bytes(original + b"Changed prompt")
            with self.assertRaisesRegex(ContractError, "hash differs"):
                aggregate_benchmark(temp, run)
            prompt.write_bytes(original)
            pair = json.loads((Path(temp) / case["pair"]["path"]).read_bytes())
            pair["new"]["text"] += " Added text after execution."
            case["pair"] = fixture.artifact(case["pair"]["path"], pair)
            with self.assertRaisesRegex(ContractError, "source pair"):
                aggregate_benchmark(temp, run)

    def test_paths_symlinks_and_special_files_are_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            fixture = PilotFixture(temp)
            fixture.add_case("case")
            run = fixture.seal()
            for invalid_path in ("../outside.json", "/absolute.json", "a/../selection.json", "./selection.json", "a\\b"):
                changed = copy.deepcopy(run)
                changed["selection"]["path"] = invalid_path
                with self.subTest(path=invalid_path), self.assertRaises(ContractError):
                    aggregate_benchmark(temp, changed)
            link = Path(temp) / "link.json"
            link.symlink_to(Path(temp) / "selection.json")
            with self.assertRaisesRegex(ContractError, "symbolic"):
                file_reference(temp, "link.json")
            if hasattr(os, "mkfifo"):
                os.mkfifo(Path(temp) / "pipe.json")
                with self.assertRaisesRegex(ContractError, "regular"):
                    file_reference(temp, "pipe.json")

    def test_input_gate_requires_actual_invalid_input_and_zero_recorded_callbacks(self):
        with tempfile.TemporaryDirectory() as temp:
            fixture = PilotFixture(temp)
            case = fixture.add_gate("invalid-input")
            run = fixture.seal()
            result = aggregate_benchmark(temp, run)
            gate = result["splits"]["input_gate_control"]["input_gate_controls"]
            self.assertEqual((gate["selected"], gate["passed"], gate["failed"]), (1, 1, 0))
            self.assertIsNone(result["splits"]["input_gate_control"]["metrics"]["finding_precision"]["value"])
            case["callback_counts"]["analyst"] = 1
            result = aggregate_benchmark(temp, run)
            self.assertEqual(result["case_results"][0]["status"], "input_gate_failed")
            self.assertFalse(result["case_results"][0]["input_gate"]["trace_authenticated"])

    def test_security_probe_record_is_preserved_separately(self):
        with tempfile.TemporaryDirectory() as temp:
            fixture = PilotFixture(temp)
            fixture.add_case("semantic")
            probes = {"before": {"passed": 0, "failed": 3}, "after": {"passed": 3, "failed": 0},
                      "note": "Synthetic arithmetic fixture, not a security measurement."}
            fixture.run["security_probes"] = fixture.artifact("probes.json", probes)
            result = aggregate_benchmark(temp, fixture.seal())
            self.assertEqual(result["security_probes"]["record"], probes)
            self.assertEqual(result["splits"]["synthetic_control"]["metrics"]["finding_precision"]["value"], 2 / 3)
            self.assertEqual(result["selected_case_count"], 1)

    def test_malformed_status_and_callback_types_fail_cleanly(self):
        with tempfile.TemporaryDirectory() as temp:
            fixture = PilotFixture(temp)
            fixture.add_case("case")
            run = fixture.seal()
            for key, value in (("acquisition_status", []), ("execution_status", {}), ("callback_counts", {"analyst": True, "auditor": 0})):
                changed = copy.deepcopy(run)
                changed["cases"][0][key] = value
                with self.subTest(key=key), self.assertRaises(ContractError):
                    aggregate_benchmark(temp, changed)
            changed = copy.deepcopy(run)
            changed["execution"]["model_identity_authenticated"] = True
            with self.assertRaises(ContractError):
                aggregate_benchmark(temp, changed)

    def test_candidate_count_loss_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            fixture = PilotFixture(temp)
            case = fixture.add_case("case")
            run = fixture.seal()
            report = json.loads((Path(temp) / case["report"]["path"]).read_bytes())
            report["counts"]["proposed"] += 1
            case["report"] = fixture.artifact(case["report"]["path"], report)
            with self.assertRaisesRegex(ContractError, "reconcile"):
                aggregate_benchmark(temp, run)


if __name__ == "__main__":
    unittest.main()
