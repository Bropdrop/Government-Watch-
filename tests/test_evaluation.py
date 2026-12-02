"""Synthetic arithmetic and contract tests, not measured model accuracy."""

from __future__ import annotations

import copy
import unittest

from government_watch.contracts import ContractError, canonical_hash, text_hash
from government_watch.evaluation import prepare_evaluation, score_evaluation


def synthetic_report(count: int = 3) -> dict:
    old_text = "The Minister may issue a permit. Review is available within 10 days. The fee is $20."
    new_text = "The Minister shall issue a permit. Review is available within 20 days. The fee is $25."
    document = {"parliament": 44, "session": 1, "bill_number": "C-900", "language": "en",
                "version_label": "First reading", "published_at": "2026-01-01",
                "source_url": "https://www.parl.ca/example/old", "text": old_text,
                "completeness": "complete"}
    pair = {
        "schema_version": "1.0", "comparison_id": "synthetic-evaluation-harness",
        "jurisdiction": "CA-federal", "comparison_type": "bill_versions", "origin": "synthetic",
        "scope": {"kind": "selected_clauses", "description": "Three synthetic provisions for harness testing only."},
        "old": document,
        "new": {**document, "text": new_text, "published_at": "2026-02-01", "version_label": "Amended", "source_url": "https://www.parl.ca/example/new"},
    }
    findings = []
    for index in range(count):
        finding = {
            "finding_id": f"f{index + 1}", "change_type": "rewording",
            "category": "other_substantive_change", "review_priority": "medium",
            "headline": f"Synthetic candidate {index + 1}",
            "old_quote": old_text, "new_quote": new_text,
            "old_clause": "Synthetic scope", "new_clause": "Synthetic scope",
            "what_changed": f"Synthetic candidate description {index + 1}.",
            "why_it_may_matter": "This field is test data, not a legal conclusion.", "context_quotes": [],
        }
        finding["finding_sha256"] = canonical_hash(finding)
        finding["evidence"] = {"old": None, "new": None, "context": []}
        findings.append(finding)
    return {
        "schema_version": "1.0", "tool_version": "0.1.0a1", "comparison_id": pair["comparison_id"],
        "pair": pair, "pair_sha256": canonical_hash(pair),
        "source_hashes": {"old": text_hash(old_text), "new": text_hash(new_text)},
        "analysis_status": "complete", "outcome": "findings" if count else "no_verified_findings",
        "review_mode": "fixture_replay", "findings": findings,
        "counts": {"approved": count, "unreviewed": 0},
        "coverage": {"input_complete": True, "analyst_complete": True, "candidate_limit_reached": False},
    }


def completed_annotation(report: dict) -> dict:
    """Simulated provenance values exercise validation; no human review occurred."""
    annotation = prepare_evaluation(report)
    annotation["review_provenance"].update({
        "reviewer_id": "simulated-human-in-unit-test-not-a-real-reviewer",
        "reviewer_kind": "human", "independence_declared": True,
        "independence_basis": "Synthetic declaration for a unit-test branch only; no external review occurred.",
        "reviewed_at": "2026-12-02", "method": "blinded_source_first",
    })
    annotation["inventory"].update({
        "complete": True, "scope_note": "Synthetic test inventory only; no actual bill or benchmark.",
        "expected_changes": [
            {"expected_id": "e1", "description": "Permit wording changes.",
             "old_quote": "The Minister may issue a permit.", "new_quote": "The Minister shall issue a permit.",
             "reason": "Synthetic manual mapping fixture for a modal-word change."},
            {"expected_id": "e2", "description": "Review period changes.",
             "old_quote": "Review is available within 10 days.", "new_quote": "Review is available within 20 days.",
             "reason": "Synthetic manual mapping fixture for a time-period change."},
            {"expected_id": "e3", "description": "Fee changes.",
             "old_quote": "The fee is $20.", "new_quote": "The fee is $25.",
             "reason": "Synthetic manual mapping fixture for an amount change."},
        ],
    })
    annotation["adjudication_complete"] = True
    for index, judgment in enumerate(annotation["judgments"]):
        judgment.update({
            "disposition": "supported_change" if index < 2 else "false_positive",
            "expected_change_ids": ["e1", "e2"] if index == 0 else ["e1"] if index == 1 else [],
            "reason": "Synthetic judgment exercises the arithmetic path, not semantic correctness.",
        })
    return annotation


class EvaluationTests(unittest.TestCase):
    def test_template_starts_unreviewed_and_cannot_score(self):
        report = synthetic_report()
        template = prepare_evaluation(report)
        self.assertEqual(template["report_sha256"], canonical_hash(report))
        self.assertIsNone(template["inventory"]["complete"])
        self.assertIsNone(template["adjudication_complete"])
        self.assertTrue(all(item["disposition"] is None for item in template["judgments"]))
        result = score_evaluation(report, template)
        self.assertEqual(result["status"], "unscored")
        self.assertIsNone(result["metrics"]["finding_precision"]["value"])
        self.assertIsNone(result["metrics"]["expected_change_recall"]["denominator"])
        self.assertTrue(result["unscored_reasons"])

    def test_many_to_many_mapping_counts_units_once(self):
        report = synthetic_report()
        result = score_evaluation(report, completed_annotation(report))
        self.assertEqual(result["status"], "scored")
        self.assertEqual(result["metrics"]["finding_precision"]["value"], 2 / 3)
        self.assertEqual(result["metrics"]["expected_change_recall"]["value"], 2 / 3)
        self.assertEqual(result["adjudicated_counts"]["supported_findings"], 2)
        self.assertEqual(result["adjudicated_counts"]["matched_expected_changes"], 2)
        self.assertEqual(result["false_positive_finding_ids"], ["f3"])
        self.assertEqual(result["missed_expected_change_ids"], ["e3"])
        self.assertEqual(result["independence"]["status"], "declared_not_authenticated")
        self.assertFalse(result["independence"]["authenticated"])
        self.assertTrue(result["synthetic_fixture"])
        self.assertTrue(result["non_benchmark"])

    def test_finding_precision_and_change_recall_have_distinct_denominators(self):
        report = synthetic_report(1)
        result = score_evaluation(report, completed_annotation(report))
        self.assertEqual(result["metrics"]["finding_precision"]["denominator"], 1)
        self.assertEqual(result["metrics"]["finding_precision"]["value"], 1.0)
        self.assertEqual(result["metrics"]["expected_change_recall"]["denominator"], 3)
        self.assertEqual(result["metrics"]["expected_change_recall"]["value"], 2 / 3)

    def test_empty_denominators_are_undefined_not_perfect(self):
        report = synthetic_report(0)
        annotation = completed_annotation(report)
        annotation["inventory"]["expected_changes"] = []
        result = score_evaluation(report, annotation)
        self.assertEqual(result["status"], "scored")
        for metric in result["metrics"].values():
            self.assertEqual(metric["denominator"], 0)
            self.assertIsNone(metric["value"])
            self.assertIn("zero", metric["undefined_reason"])

    def test_missing_changes_count_as_misses_even_without_output(self):
        report = synthetic_report(0)
        result = score_evaluation(report, completed_annotation(report))
        self.assertIsNone(result["metrics"]["finding_precision"]["value"])
        self.assertEqual(result["metrics"]["expected_change_recall"]["value"], 0.0)
        self.assertEqual(result["adjudicated_counts"]["missed_expected_changes"], 3)

    def test_no_expected_changes_with_false_positive_has_no_recall_denominator(self):
        report = synthetic_report(1)
        annotation = completed_annotation(report)
        annotation["inventory"]["expected_changes"] = []
        annotation["judgments"][0].update(disposition="false_positive", expected_change_ids=[])
        result = score_evaluation(report, annotation)
        self.assertEqual(result["metrics"]["finding_precision"]["value"], 0.0)
        self.assertIsNone(result["metrics"]["expected_change_recall"]["value"])

    def test_stale_report_pair_and_finding_bindings_rejected(self):
        report = synthetic_report()
        annotation = completed_annotation(report)
        variants = []
        modified_report = copy.deepcopy(report)
        modified_report["tool_version"] = "modified"
        variants.append((modified_report, annotation))
        for key in ("report_sha256", "pair_sha256"):
            changed = copy.deepcopy(annotation)
            changed[key] = "0" * 64
            variants.append((report, changed))
        changed = copy.deepcopy(annotation)
        changed["judgments"][0]["finding_sha256"] = "0" * 64
        variants.append((report, changed))
        for mutated_report, mutated_annotation in variants:
            with self.subTest(mutated=mutated_annotation["pair_sha256"]):
                with self.assertRaises(ContractError):
                    score_evaluation(mutated_report, mutated_annotation)

    def test_unknown_missing_or_duplicate_finding_judgments_rejected(self):
        for operation in ("unknown", "missing", "duplicate"):
            report = synthetic_report()
            annotation = completed_annotation(report)
            if operation == "unknown":
                annotation["judgments"][0]["finding_id"] = "unknown-finding"
            elif operation == "missing":
                annotation["judgments"].pop()
            else:
                annotation["judgments"].append(copy.deepcopy(annotation["judgments"][0]))
            with self.subTest(operation=operation), self.assertRaises(ContractError):
                score_evaluation(report, annotation)

    def test_unknown_duplicate_or_inconsistent_matches_rejected(self):
        for matches, disposition in ((["unknown"], "supported_change"), (["e1", "e1"], "supported_change"), ([], "supported_change"), (["e1"], "false_positive"), (["e1"], "unjudged")):
            report = synthetic_report()
            annotation = completed_annotation(report)
            annotation["judgments"][0].update(expected_change_ids=matches, disposition=disposition)
            with self.subTest(matches=matches, disposition=disposition), self.assertRaises(ContractError):
                score_evaluation(report, annotation)

    def test_duplicate_expected_ids_and_exact_records_rejected(self):
        for same_id in (True, False):
            report = synthetic_report()
            annotation = completed_annotation(report)
            duplicate = copy.deepcopy(annotation["inventory"]["expected_changes"][0])
            if not same_id:
                duplicate["expected_id"] = "e4"
            annotation["inventory"]["expected_changes"].append(duplicate)
            with self.subTest(same_id=same_id), self.assertRaises(ContractError):
                score_evaluation(report, annotation)

    def test_expected_evidence_must_be_verbatim_but_does_not_auto_match(self):
        report = synthetic_report()
        annotation = completed_annotation(report)
        annotation["inventory"]["expected_changes"][0]["old_quote"] = "A fabricated quote."
        with self.assertRaises(ContractError):
            score_evaluation(report, annotation)
        annotation = completed_annotation(report)
        for judgment in annotation["judgments"]:
            judgment.update(disposition="false_positive", expected_change_ids=[])
        result = score_evaluation(report, annotation)
        self.assertEqual(result["metrics"]["finding_precision"]["value"], 0.0)
        self.assertEqual(result["metrics"]["expected_change_recall"]["value"], 0.0)

    def test_null_addition_or_deletion_evidence_is_allowed_with_manual_reason(self):
        for null_side in ("old_quote", "new_quote"):
            report = synthetic_report(1)
            annotation = completed_annotation(report)
            annotation["inventory"]["expected_changes"][0][null_side] = None
            with self.subTest(side=null_side):
                self.assertEqual(score_evaluation(report, annotation)["status"], "scored")
        annotation["inventory"]["expected_changes"][0].update(old_quote=None, new_quote=None)
        with self.assertRaises(ContractError):
            score_evaluation(report, annotation)

    def test_inventory_provenance_reasons_and_adjudication_must_be_complete(self):
        for field in ("inventory", "independence", "reviewer", "basis", "date", "method", "reason", "adjudication", "unjudged"):
            report = synthetic_report()
            annotation = completed_annotation(report)
            if field == "inventory":
                annotation["inventory"]["complete"] = None
            elif field == "independence":
                annotation["review_provenance"]["independence_declared"] = False
            elif field in {"reviewer", "basis", "date", "method"}:
                key = {"reviewer": "reviewer_id", "basis": "independence_basis", "date": "reviewed_at", "method": "method"}[field]
                annotation["review_provenance"][key] = None
            elif field == "reason":
                annotation["judgments"][2]["reason"] = None
            elif field == "adjudication":
                annotation["adjudication_complete"] = None
            else:
                annotation["judgments"][2]["disposition"] = "unjudged"
            with self.subTest(field=field):
                result = score_evaluation(report, annotation)
                self.assertEqual(result["status"], "unscored")
                self.assertIsNone(result["metrics"]["finding_precision"]["value"])

    def test_incomplete_and_candidate_limited_output_is_labeled_next_to_metrics(self):
        for kind in ("candidate_limit", "incomplete", "failed", "unreviewed"):
            report = synthetic_report()
            if kind == "candidate_limit":
                report["coverage"]["candidate_limit_reached"] = True
            elif kind in {"incomplete", "failed"}:
                report["analysis_status"] = kind
            else:
                report["counts"]["unreviewed"] = 1
            result = score_evaluation(report, completed_annotation(report))
            with self.subTest(kind=kind):
                self.assertEqual(result["status"], "scored")
                self.assertTrue(result["report_context"]["output_incomplete_or_failed"])
                self.assertEqual(result["report_context"]["scope"], report["pair"]["scope"])
                self.assertTrue(any("observed partial output" in text for text in result["limitations"]))

    def test_fixture_cannot_masquerade_as_independent_benchmark(self):
        report = synthetic_report()
        annotation = completed_annotation(report)
        annotation["review_provenance"].update(reviewer_kind="test_fixture", method="synthetic_fixture")
        result = score_evaluation(report, annotation)
        self.assertEqual(result["status"], "unscored")
        self.assertTrue(result["synthetic_fixture"])
        self.assertTrue(result["non_benchmark"])
        self.assertIsNone(result["metrics"]["finding_precision"]["value"])

    def test_assistant_adjudication_is_labeled_not_human(self):
        report = synthetic_report()
        annotation = completed_annotation(report)
        annotation["review_provenance"]["reviewer_kind"] = "assistant"
        result = score_evaluation(report, annotation)
        self.assertEqual(result["reviewer_kind"], "assistant")
        self.assertEqual(result["independence"]["status"], "declared_not_authenticated")
        self.assertTrue(any("not external human review" in text for text in result["limitations"]))

    def test_invalid_scope_extra_keys_and_malformed_provenance_rejected(self):
        report = synthetic_report()
        for mutation in ("scope", "extra", "date", "missing"):
            annotation = completed_annotation(report)
            if mutation == "scope":
                annotation["scope"]["description"] = "Different scope"
            elif mutation == "extra":
                annotation["trusted_score"] = 1.0
            elif mutation == "date":
                annotation["review_provenance"]["reviewed_at"] = "2026-19-01"
            else:
                del annotation["review_provenance"]
            with self.subTest(mutation=mutation), self.assertRaises(ContractError):
                score_evaluation(report, annotation)

    def test_forged_report_content_or_hashes_rejected(self):
        for kind in ("pair", "source", "finding", "count", "duplicate"):
            report = synthetic_report()
            if kind == "pair":
                report["pair_sha256"] = "0" * 64
            elif kind == "source":
                report["source_hashes"]["old"] = "0" * 64
            elif kind == "finding":
                report["findings"][0]["headline"] = "Modified after hashing"
            elif kind == "count":
                report["counts"]["approved"] = 100
            else:
                report["findings"][1] = copy.deepcopy(report["findings"][0])
            with self.subTest(kind=kind), self.assertRaises(ContractError):
                prepare_evaluation(report)

    def test_preparing_and_scoring_do_not_mutate_inputs(self):
        report = synthetic_report()
        annotation = completed_annotation(report)
        before = copy.deepcopy((report, annotation))
        prepare_evaluation(report)
        score_evaluation(report, annotation)
        self.assertEqual((report, annotation), before)


if __name__ == "__main__":
    unittest.main()
