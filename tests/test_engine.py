import copy
import unittest

from government_watch.contracts import (
    AUDIT_CHECKS, ContractError, canonical_hash, load_json_text, validate_pair,
)
from government_watch.engine import ReplayReviewer, analyze_pair, check_evidence, diff_pair


def pair():
    document = {
        "parliament": 44, "session": 1, "bill_number": "C-999", "language": "en",
        "version_label": "First reading", "published_at": "2024-01-01",
        "source_url": "https://example.invalid/bill/old", "completeness": "complete",
        "text": "12. The Minister must publish the report within 30 days.",
    }
    newer = dict(document, version_label="As amended", published_at="2024-02-01",
                 source_url="https://example.invalid/bill/new",
                 text="12. The Minister may publish the report.")
    return {"schema_version": "1.0", "comparison_id": "unit-example", "jurisdiction": "CA-federal",
            "comparison_type": "bill_versions", "origin": "synthetic",
            "scope": {"kind": "selected_clauses", "description": "Clause 12 only"},
            "old": document, "new": newer}


def finding(p=None):
    p = p or pair()
    return {
        "finding_id": "f1", "change_type": "rewording", "category": "oversight_appeals_and_review",
        "review_priority": "high", "headline": "Proposed reporting wording changes",
        "old_quote": p["old"]["text"], "new_quote": p["new"]["text"],
        "old_clause": "12", "new_clause": "12",
        "what_changed": "The revised clause replaces must with may and removes the 30-day deadline.",
        "why_it_may_matter": "The proposed publication wording and stated time limit differ.",
        "context_quotes": [],
    }


def approval():
    return {"checks": {key: {"pass": True, "reason": ""} for key in AUDIT_CHECKS},
            "verdict": "approve", "suggested_fix": ""}


def candidates(*findings):
    return {"findings": list(findings), "coverage_complete": True, "candidate_limit_reached": False}


def run(p=None, f=None, audit=None, **options):
    p = p or pair()
    output = candidates(f or finding(p))
    return analyze_pair(p, lambda p, limit: output, lambda p, f: audit or approval(), **options)


class ContractTests(unittest.TestCase):
    def test_duplicate_json_keys_rejected(self):
        with self.assertRaises(ContractError):
            load_json_text('{"verdict":"reject","verdict":"approve"}')

    def test_nonfinite_json_rejected(self):
        for value in ("NaN", "Infinity", "-Infinity"):
            with self.subTest(value=value), self.assertRaises(ContractError):
                load_json_text('{"value":' + value + '}')

    def test_session_and_language_collisions_rejected(self):
        for field, value in (("session", 2), ("parliament", 45), ("bill_number", "C-998"), ("language", "fr")):
            p = pair()
            p["new"][field] = value
            with self.subTest(field=field), self.assertRaises(ContractError):
                validate_pair(p)

    def test_empty_and_incomplete_fail_before_analysis(self):
        called = []
        for field, value in (("text", ""), ("completeness", "incomplete"), ("completeness", "unknown")):
            p = pair()
            p["new"][field] = value
            report = analyze_pair(p, lambda *a: called.append(True), lambda *a: approval())
            self.assertEqual(report["analysis_status"], "failed")
            self.assertEqual(report["findings"], [])
        self.assertEqual(called, [])

    def test_date_order_and_invalid_calendar_dates_rejected(self):
        for value in ("2023-01-01", "2024-02-30", "20240201"):
            p = pair()
            p["new"]["published_at"] = value
            with self.subTest(value=value), self.assertRaises(ContractError):
                validate_pair(p)

    def test_unsafe_source_url_rejected(self):
        for url in ("javascript:alert(1)", "http://example.org", "https://user:secret@example.org", "https://examp\\le.org"):
            p = pair()
            p["new"]["source_url"] = url
            with self.subTest(url=url), self.assertRaises(ContractError):
                validate_pair(p)

    def test_oversize_scope_not_silently_truncated(self):
        report = run(max_chars=10)
        self.assertEqual(report["analysis_status"], "failed")
        self.assertIn("scope limit", report["errors"][0])


class EvidenceTests(unittest.TestCase):
    def test_accepted_evidence_round_trips_at_exact_spans(self):
        report = run()
        self.assertEqual(report["counts"]["approved"], 1)
        self.assertEqual(report["analysis_status"], "complete")
        for side in ("old", "new"):
            span = report["findings"][0]["evidence"][side]
            self.assertEqual(report["pair"][side]["text"][span["start"]:span["end"]], span["quote"])

    def test_fabricated_quote_blocks_auditor(self):
        p, f, called = pair(), finding(), []
        f["new_quote"] = "12. The Minister will publish the report."
        report = analyze_pair(p, lambda *a: candidates(f), lambda *a: called.append(True))
        self.assertEqual(report["counts"]["rejected"], 1)
        self.assertEqual(called, [])
        self.assertEqual(report["outcome"], "needs_review")

    def test_unicode_quote_is_not_silently_normalized(self):
        p = pair()
        p["new"]["text"] = "12. Café may publish the report."
        f = finding(p)
        f["new_quote"] = p["new"]["text"].replace("é", "e\u0301")
        self.assertFalse(check_evidence(p, f)["pass"])

    def test_ambiguous_quote_held(self):
        p = pair()
        p["new"]["text"] += "\n" + p["new"]["text"]
        f = finding()
        result = check_evidence(p, f)
        self.assertFalse(result["pass"])
        self.assertIn("ambiguous", " ".join(result["reasons"]))

    def test_operation_null_rules(self):
        f = finding()
        f["change_type"] = "addition"
        self.assertFalse(check_evidence(pair(), f)["pass"])

    def test_nonexistent_context_quote_blocks_candidate(self):
        f = finding()
        f["context_quotes"] = [{"side": "new", "quote": "There is no appeal.", "role": "exception"}]
        self.assertFalse(check_evidence(pair(), f)["pass"])

    def test_meaningful_maturity_date_change_kept(self):
        p = pair()
        p["old"]["text"] = "The authorization expires on June 30, 2028."
        p["new"]["text"] = "The authorization expires on June 30, 2027."
        self.assertEqual(run(p=p)["counts"]["approved"], 1)

    def test_identical_text_needs_no_model_calls(self):
        p, called = pair(), []
        p["new"]["text"] = p["old"]["text"]
        report = analyze_pair(p, lambda *a: called.append(True), lambda *a: called.append(True))
        self.assertEqual(called, [])
        self.assertEqual(report["outcome"], "no_verified_findings")

    def test_moved_passage_requires_context_explanation(self):
        p = pair()
        p["old"]["text"] = "A: A public report is required.\nB: An audit is required."
        p["new"]["text"] = "B: An audit is required.\nA: A public report is required."
        f = finding(p)
        f.update(change_type="addition", old_quote=None, old_clause=None,
                 new_quote="A: A public report is required.")
        report = run(p=p, f=f)
        self.assertEqual(report["counts"]["approved"], 0)
        self.assertIn("counterpart", " ".join(report["reviews"][0]["reasons"]))


class GateTests(unittest.TestCase):
    def test_failed_boolean_overrides_approve_verdict(self):
        audit = approval()
        audit["checks"]["context_preserved"] = {"pass": False, "reason": "Negation was omitted"}
        report = run(audit=audit)
        self.assertEqual(report["counts"]["approved"], 0)
        self.assertEqual(report["outcome"], "needs_review")

    def test_reject_verdict_cannot_be_overridden_by_true_checks(self):
        audit = approval()
        audit["verdict"] = "reject"
        self.assertEqual(run(audit=audit)["counts"]["approved"], 0)

    def test_truthy_string_does_not_pass_audit(self):
        audit = approval()
        audit["checks"]["real_change"]["pass"] = "true"
        report = run(audit=audit)
        self.assertEqual(report["counts"]["unreviewed"], 1)
        self.assertEqual(report["analysis_status"], "incomplete")

    def test_missing_audit_check_fails_closed(self):
        audit = approval()
        del audit["checks"]["scope_and_status"]
        self.assertEqual(run(audit=audit)["counts"]["approved"], 0)

    def test_quote_with_omitted_negation_needs_semantic_rejection(self):
        p = pair()
        p["new"]["text"] = "The agency must not disclose personal information."
        f = finding(p)
        f["new_quote"] = "disclose personal information"
        self.assertTrue(check_evidence(p, f)["pass"])
        audit = approval()
        audit["checks"]["context_preserved"] = {"pass": False, "reason": "Source prohibits disclosure"}
        self.assertEqual(run(p=p, f=f, audit=audit)["counts"]["approved"], 0)

    def test_zero_candidates_is_not_processing_failure(self):
        report = analyze_pair(pair(), lambda *a: candidates(), lambda *a: approval())
        self.assertEqual(report["analysis_status"], "complete")
        self.assertEqual(report["outcome"], "no_verified_findings")

    def test_unknown_coverage_not_reported_as_unchanged(self):
        output = candidates()
        output["coverage_complete"] = False
        report = analyze_pair(pair(), lambda *a: output, lambda *a: approval())
        self.assertEqual(report["analysis_status"], "incomplete")
        self.assertEqual(report["outcome"], "needs_review")

    def test_candidate_cap_exposed_even_if_model_hides_it(self):
        report = run(candidate_limit=1)
        self.assertTrue(report["coverage"]["candidate_limit_reached"])
        self.assertEqual(report["analysis_status"], "incomplete")

    def test_display_cap_applied_after_review_and_keeps_all_findings(self):
        p = pair()
        p["old"]["text"] = "\n".join(f"Clause {i}: report in 30 days." for i in range(7))
        p["new"]["text"] = "\n".join(f"Clause {i}: report in 60 days." for i in range(7))
        fs = []
        for i in range(7):
            f = finding(p)
            f.update(finding_id=f"f{i}", old_quote=p["old"]["text"].splitlines()[i],
                     new_quote=p["new"]["text"].splitlines()[i])
            fs.append(f)
        report = analyze_pair(p, lambda *a: candidates(*fs), lambda *a: approval(), display_limit=5)
        self.assertEqual(len(report["findings"]), 7)
        self.assertEqual(report["counts"]["displayed"], 5)
        self.assertEqual(report["counts"]["not_displayed"], 2)
        with self.assertRaisesRegex(ContractError, "Display limit"):
            analyze_pair(p, lambda *a: candidates(*fs), lambda *a: approval(), display_limit=6)

    def test_duplicate_evidence_not_counted_twice(self):
        f1, f2 = finding(), finding()
        f2["finding_id"] = "f2"
        report = analyze_pair(pair(), lambda *a: candidates(f1, f2), lambda *a: approval())
        self.assertEqual(report["counts"]["approved"], 1)
        self.assertEqual(report["counts"]["rejected"], 1)

    def test_transport_failure_does_not_leak_secret(self):
        def broken(*args):
            raise RuntimeError("API secret sk-do-not-log-me")
        report = analyze_pair(pair(), lambda *a: candidates(finding()), broken)
        self.assertNotIn("sk-do-not-log-me", str(report))
        self.assertEqual(report["counts"]["unreviewed"], 1)

    def test_provider_cannot_mutate_retained_evidence(self):
        original = pair()
        def proposer(p, limit):
            p["new"]["text"] = "Tampered source"
            return candidates(finding())
        report = analyze_pair(original, proposer, lambda *a: approval())
        self.assertEqual(report["pair"], original)
        self.assertEqual(report["counts"]["approved"], 1)


class ReplayTests(unittest.TestCase):
    def setUp(self):
        self.pair = pair()
        self.f = finding()
        self.c = candidates(self.f)
        self.bundle = {"schema_version": "1.0", "pair_sha256": canonical_hash(self.pair),
                       "finding_sha256": {"f1": canonical_hash(self.f)}, "reviews": {"f1": approval()}}

    def test_stale_pair_rejected(self):
        self.pair["new"]["text"] += " Changed."
        with self.assertRaises(ContractError):
            ReplayReviewer(self.pair, self.c, self.bundle)

    def test_nonobject_audit_bundles_fail_cleanly(self):
        for invalid in (None, 42, [], ["schema_version", "pair_sha256", "finding_sha256", "reviews"]):
            with self.subTest(invalid=invalid), self.assertRaises(ContractError):
                ReplayReviewer(self.pair, self.c, invalid)

    def test_changed_summary_rejected_even_when_quotes_unchanged(self):
        self.f["headline"] = "Different claim"
        with self.assertRaises(ContractError):
            ReplayReviewer(self.pair, self.c, self.bundle)

    def test_missing_review_stays_unreviewed(self):
        self.bundle["reviews"] = {}
        replay = ReplayReviewer(self.pair, self.c, self.bundle)
        report = analyze_pair(self.pair, replay.analyst, replay.auditor)
        self.assertEqual(report["counts"]["unreviewed"], 1)
        self.assertEqual(report["outcome"], "needs_review")

    def test_raw_diff_is_explicitly_unreviewed(self):
        result = diff_pair(self.pair)
        self.assertEqual(result["classification"], "unreviewed_wording_diff")
        self.assertNotIn("findings", result)

    def test_repetitive_raw_diff_remains_bounded(self):
        import subprocess
        import sys
        code = '''
from government_watch.engine import diff_pair
import json,sys
p=json.loads(sys.stdin.read())
p["old"]["text"]="A\\n"*15000+"old"
p["new"]["text"]="A\\n"*15000+"new"
r=diff_pair(p)
assert r["changes"]
'''
        import json
        result = subprocess.run([sys.executable, "-c", code], input=json.dumps(self.pair),
                                text=True, capture_output=True, timeout=3)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
