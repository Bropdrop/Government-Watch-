"""Manual, hash-bound adjudication of a single supplied-scope report.

This module performs no model calls and supplies no semantic ground truth.
Independent review is a caller declaration, never an authenticated fact.
"""

from __future__ import annotations

import copy
import re
from datetime import date, datetime
from typing import Any

from jsonschema import Draft202012Validator

from .contracts import (
    FINDING_SCHEMA,
    ContractError,
    canonical_hash,
    obj,
    text_hash,
    validate_analyst,
    validate_pair,
)


_ID = {"type": "string", "pattern": r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$"}
_HASH = {"type": "string", "pattern": r"^[a-f0-9]{64}$"}
_NULLABLE_TEXT = {"type": ["string", "null"], "maxLength": 4000}
_NULLABLE_BOOL = {"type": ["boolean", "null"]}
_QUOTE = {"type": ["string", "null"], "minLength": 1, "maxLength": 20000}
_SCOPE = obj({
    "kind": {"enum": ["full_bill", "selected_clauses"]},
    "description": {"type": "string"},
})

ANNOTATION_SCHEMA = obj({
    "schema_version": {"const": "1.0"},
    "report_sha256": _HASH,
    "pair_sha256": _HASH,
    "scope": _SCOPE,
    "review_provenance": obj({
        "reviewer_id": _NULLABLE_TEXT,
        "reviewer_kind": {"enum": [None, "human", "assistant", "test_fixture"]},
        "independence_declared": _NULLABLE_BOOL,
        "independence_basis": _NULLABLE_TEXT,
        "reviewed_at": _NULLABLE_TEXT,
        "method": {"enum": [None, "blinded_source_first", "source_first_unblinded", "retrospective", "synthetic_fixture"]},
    }),
    "inventory": obj({
        "complete": _NULLABLE_BOOL,
        "scope_note": _NULLABLE_TEXT,
        "expected_changes": {
            "type": "array", "maxItems": 500,
            "items": obj({
                "expected_id": _ID,
                "description": {"type": "string", "minLength": 1, "maxLength": 4000},
                "old_quote": _QUOTE,
                "new_quote": _QUOTE,
                "reason": {"type": "string", "minLength": 1, "maxLength": 4000},
            }),
        },
    }),
    "adjudication_complete": _NULLABLE_BOOL,
    "judgments": {
        "type": "array", "maxItems": 50,
        "items": obj({
            "finding_id": _ID,
            "finding_sha256": _HASH,
            "disposition": {"enum": [None, "supported_change", "false_positive", "unjudged"]},
            "expected_change_ids": {"type": "array", "maxItems": 500, "items": _ID},
            "reason": _NULLABLE_TEXT,
        }),
    },
})


def _hash(value: Any, label: str) -> str:
    try:
        return canonical_hash(value)
    except (TypeError, ValueError, UnicodeError, RecursionError):
        raise ContractError(f"{label} must be a valid JSON-compatible record") from None


def _report_context(report: Any) -> tuple[dict[str, Any], dict[str, str]]:
    """Validate identity and content, without certifying the report's origin."""
    if not isinstance(report, dict):
        raise ContractError("Evaluation report must be an object")
    if report.get("schema_version") != "1.0":
        raise ContractError("Unsupported evaluation report schema version")
    pair = report.get("pair")
    validate_pair(pair)
    if report.get("pair_sha256") != _hash(pair, "Pair"):
        raise ContractError("Report pair hash does not match its supplied pair")
    source_hashes = report.get("source_hashes")
    if not isinstance(source_hashes, dict) or any(
        source_hashes.get(side) != text_hash(pair[side]["text"]) for side in ("old", "new")
    ):
        raise ContractError("Report source hashes do not match its supplied text")
    if report.get("analysis_status") not in {"complete", "incomplete", "failed"}:
        raise ContractError("Report analysis status is missing or invalid")
    if report.get("outcome") not in {"findings", "no_verified_findings", "needs_review", "failed"}:
        raise ContractError("Report outcome is missing or invalid")
    if report.get("review_mode") not in {"fixture_replay", "supplied_review", "live_model"}:
        raise ContractError("Report reviewer mode is missing or invalid")
    coverage = report.get("coverage")
    if not isinstance(coverage, dict) or any(
        not isinstance(coverage.get(key), bool)
        for key in ("input_complete", "analyst_complete", "candidate_limit_reached")
    ):
        raise ContractError("Report coverage flags are missing or invalid")
    findings, counts = report.get("findings"), report.get("counts")
    if not isinstance(findings, list) or not isinstance(counts, dict):
        raise ContractError("Report findings and counts are required")
    if type(counts.get("approved")) is not int or counts["approved"] != len(findings):
        raise ContractError("Report accepted count does not match its findings")
    if type(counts.get("unreviewed")) is not int or counts["unreviewed"] < 0:
        raise ContractError("Report unreviewed count is invalid")
    bodies = []
    finding_hashes: dict[str, str] = {}
    fields = set(FINDING_SCHEMA["properties"])
    for finding in findings:
        if not isinstance(finding, dict) or not fields.issubset(finding):
            raise ContractError("Accepted finding is missing required fields")
        body = {key: finding[key] for key in fields}
        bodies.append(body)
        digest = _hash(body, "Accepted finding")
        if finding.get("finding_sha256") != digest:
            raise ContractError("Accepted finding hash does not match its content")
        finding_id = finding.get("finding_id")
        if not isinstance(finding_id, str) or finding_id in finding_hashes:
            raise ContractError("Accepted finding identifiers must be unique strings")
        finding_hashes[finding_id] = digest
    validate_analyst({"findings": bodies, "coverage_complete": True, "candidate_limit_reached": False}, candidate_limit=50)
    complete = (
        report["analysis_status"] == "complete"
        and report["outcome"] not in {"failed", "needs_review"}
        and coverage["input_complete"]
        and coverage["analyst_complete"]
        and not coverage["candidate_limit_reached"]
        and counts["unreviewed"] == 0
    )
    return {
        "comparison_id": pair["comparison_id"],
        "scope": copy.deepcopy(pair["scope"]),
        "analysis_status": report["analysis_status"],
        "outcome": report["outcome"],
        "review_mode": report["review_mode"],
        "pair_origin": pair["origin"],
        "analysis_coverage": copy.deepcopy(coverage),
        "unreviewed_candidate_count": counts["unreviewed"],
        "output_complete": complete,
        "output_incomplete_or_failed": not complete,
    }, finding_hashes


def prepare_evaluation(report: Any) -> dict[str, Any]:
    """Create an unreviewed annotation template bound to this exact report."""
    context, findings = _report_context(report)
    return {
        "schema_version": "1.0",
        "report_sha256": _hash(report, "Report"),
        "pair_sha256": report["pair_sha256"],
        "scope": context["scope"],
        "review_provenance": {
            "reviewer_id": None, "reviewer_kind": None,
            "independence_declared": None, "independence_basis": None,
            "reviewed_at": None, "method": None,
        },
        "inventory": {"complete": None, "scope_note": None, "expected_changes": []},
        "adjudication_complete": None,
        "judgments": [
            {"finding_id": fid, "finding_sha256": digest, "disposition": None,
             "expected_change_ids": [], "reason": None}
            for fid, digest in findings.items()
        ],
    }


def _validate_annotation(report: dict[str, Any], annotation: Any, findings: dict[str, str]) -> None:
    if next(Draft202012Validator(ANNOTATION_SCHEMA).iter_errors(annotation), None) is not None:
        # Schema errors can contain raw source-controlled values; do not echo them.
        raise ContractError("Evaluation annotation does not match the required schema")
    if annotation["report_sha256"] != _hash(report, "Report"):
        raise ContractError("Annotation is stale or belongs to a different report")
    if annotation["pair_sha256"] != report["pair_sha256"]:
        raise ContractError("Annotation is not bound to this pair")
    if annotation["scope"] != report["pair"]["scope"]:
        raise ContractError("Annotation scope differs from the report's supplied scope")
    expected_ids: set[str] = set()
    expected_records: set[str] = set()
    for expected in annotation["inventory"]["expected_changes"]:
        eid = expected["expected_id"]
        if eid in expected_ids:
            raise ContractError("Expected-change identifiers must be unique")
        expected_ids.add(eid)
        if not expected["description"].strip() or not expected["reason"].strip():
            raise ContractError("Expected changes need a substantive description and manual reason")
        if expected["old_quote"] is None and expected["new_quote"] is None:
            raise ContractError("Expected changes need at least one source quotation")
        for side in ("old", "new"):
            quote = expected[f"{side}_quote"]
            if quote is not None and (not quote.strip() or quote not in report["pair"][side]["text"]):
                raise ContractError("Expected-change evidence is not verbatim in its specified source")
        fingerprint = _hash({key: value for key, value in expected.items() if key != "expected_id"}, "Expected change")
        if fingerprint in expected_records:
            raise ContractError("An identical expected-change record was entered more than once")
        expected_records.add(fingerprint)
    seen_findings: set[str] = set()
    for judgment in annotation["judgments"]:
        fid = judgment["finding_id"]
        if fid not in findings:
            raise ContractError("Annotation references an unknown accepted finding")
        if fid in seen_findings:
            raise ContractError("Each accepted finding must have exactly one judgment")
        seen_findings.add(fid)
        if judgment["finding_sha256"] != findings[fid]:
            raise ContractError("Judgment is stale or bound to a different finding")
        matches = judgment["expected_change_ids"]
        if len(matches) != len(set(matches)):
            raise ContractError("A finding cannot repeat an expected-change match")
        if not set(matches).issubset(expected_ids):
            raise ContractError("Judgment references an unknown expected change")
        disposition = judgment["disposition"]
        if disposition == "supported_change" and not matches:
            raise ContractError("A supported finding needs an explicit expected-change mapping")
        if disposition != "supported_change" and matches:
            raise ContractError("Only a supported finding may map to expected changes")
    if seen_findings != set(findings):
        raise ContractError("Annotation is missing judgments for accepted findings")
    reviewed_at = annotation["review_provenance"]["reviewed_at"]
    if reviewed_at and reviewed_at.strip():
        try:
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}", reviewed_at):
                date.fromisoformat(reviewed_at)
            else:
                stamp = datetime.fromisoformat(reviewed_at.replace("Z", "+00:00"))
                if stamp.tzinfo is None:
                    raise ValueError("Timezone missing")
        except ValueError:
            raise ContractError("Review date must be an ISO date or a timestamp with timezone") from None


def _unfinished_reasons(annotation: dict[str, Any]) -> list[str]:
    reasons = []
    inventory, provenance = annotation["inventory"], annotation["review_provenance"]
    if inventory["complete"] is not True:
        reasons.append("The reviewer has not confirmed a complete expected-change inventory for the supplied scope.")
    if not inventory["scope_note"] or not inventory["scope_note"].strip():
        reasons.append("The expected-change inventory needs a reviewer scope note.")
    if annotation["adjudication_complete"] is not True:
        reasons.append("Adjudication has not been marked complete.")
    if any(item["disposition"] in {None, "unjudged"} for item in annotation["judgments"]):
        reasons.append("Every accepted finding needs a finished supported-change or false-positive judgment.")
    if any(not item["reason"] or not item["reason"].strip() for item in annotation["judgments"]):
        reasons.append("Every finding judgment needs a manual reason, including false positives and unjudged findings.")
    for field, label in (("reviewer_id", "Reviewer identity"), ("independence_basis", "Independence basis"), ("reviewed_at", "Review date"), ("method", "Review method")):
        value = provenance[field]
        if not value or not value.strip():
            reasons.append(f"{label} has not been declared.")
    if provenance["reviewer_kind"] is None:
        reasons.append("Reviewer kind has not been declared.")
    if provenance["independence_declared"] is not True:
        reasons.append("Independent review has not been declared; it cannot be inferred from hashes or separate files.")
    if provenance["reviewer_kind"] == "test_fixture" or provenance["method"] == "synthetic_fixture":
        reasons.append("Synthetic harness annotations do not establish independent adjudication and are not scored as a benchmark.")
    return reasons


def score_evaluation(report: Any, annotation: Any) -> dict[str, Any]:
    """Describe adjudicated finding precision and expected-change recall.

    Invalid/stale identities raise ContractError. Valid unfinished annotations
    return ``status='unscored'`` and null metrics. Exact quotation checks cannot
    replace a reviewer's substantive judgment or complete expected inventory.
    """
    context, findings = _report_context(report)
    _validate_annotation(report, annotation, findings)
    reasons = _unfinished_reasons(annotation)
    expected = annotation["inventory"]["expected_changes"]
    provenance = annotation["review_provenance"]
    synthetic = context["pair_origin"] == "synthetic" or provenance["reviewer_kind"] == "test_fixture"
    result: dict[str, Any] = {
        "schema_version": "1.0", "status": "unscored" if reasons else "scored",
        "report_sha256": _hash(report, "Report"), "pair_sha256": report["pair_sha256"],
        "annotation_sha256": _hash(annotation, "Annotation"),
        "report_context": context,
        "reviewer_kind": provenance["reviewer_kind"],
        "review_provenance": copy.deepcopy(provenance),
        "independence": {
            "status": "declared_not_authenticated" if provenance["independence_declared"] is True else "not_declared",
            "authenticated": False,
        },
        "synthetic_fixture": synthetic,
        "non_benchmark": True,
        "performance_claim": "Single-report descriptive adjudication only; no general model-accuracy benchmark is established.",
        "unscored_reasons": reasons,
        "metrics": {
            "finding_precision": {
                "value": None, "numerator": None, "denominator": len(findings),
                "unit": "accepted findings",
                "definition": "Accepted findings judged fully supported, counted once each, divided by all accepted findings.",
                "undefined_reason": "Adjudication is unfinished." if reasons else None,
            },
            "expected_change_recall": {
                "value": None, "numerator": None,
                "denominator": len(expected) if annotation["inventory"]["complete"] is True else None,
                "unit": "expected substantive changes in the supplied scope",
                "definition": "Distinct expected changes matched by at least one supported finding, divided by the confirmed expected-change inventory.",
                "undefined_reason": "Adjudication or the expected inventory is unfinished." if reasons else None,
            },
        },
        "adjudicated_counts": None,
        "false_positive_finding_ids": None,
        "missed_expected_change_ids": None,
        "limitations": [
            "Independence and reviewer identity are declarations, not authenticated provenance.",
            "Expected source quotes are checked verbatim; their significance and mappings remain manual judgments.",
            "Finding precision and expected-change recall use different units; one-to-many and many-to-one mappings are counted once per unit.",
            "The expected inventory can omit changes even when its author marks it complete.",
            "These rates concern only accepted output and the declared supplied scope, not all proposals, current law, or general model performance.",
        ],
    }
    if context["output_incomplete_or_failed"]:
        result["limitations"].append("The analysis output is incomplete, failed, or unresolved; any rates describe only the observed partial output, not a completed run.")
    if synthetic:
        result["limitations"].append("This involves synthetic material or a harness fixture and is not evidence of real-world accuracy.")
    if context["review_mode"] != "live_model":
        result["limitations"].append("The evaluated report is a replay/supplied review record, not evidence of live model detection accuracy.")
    if provenance["reviewer_kind"] == "assistant":
        result["limitations"].append("Adjudication was declared assistant-authored, not external human review; correlated model errors remain possible.")
    if reasons:
        return result
    supported = [item for item in annotation["judgments"] if item["disposition"] == "supported_change"]
    false_positive = [item["finding_id"] for item in annotation["judgments"] if item["disposition"] == "false_positive"]
    matched = {eid for item in supported for eid in item["expected_change_ids"]}
    missed = [item["expected_id"] for item in expected if item["expected_id"] not in matched]
    precision, recall = result["metrics"]["finding_precision"], result["metrics"]["expected_change_recall"]
    precision["numerator"] = len(supported)
    recall["numerator"] = len(matched)
    if findings:
        precision["value"] = len(supported) / len(findings)
    else:
        precision["undefined_reason"] = "No accepted findings; the precision denominator is zero."
    if expected:
        recall["value"] = len(matched) / len(expected)
    else:
        recall["undefined_reason"] = "The confirmed inventory contains no expected changes; the recall denominator is zero."
    result["adjudicated_counts"] = {
        "accepted_findings": len(findings), "supported_findings": len(supported),
        "false_positive_findings": len(false_positive), "expected_changes": len(expected),
        "matched_expected_changes": len(matched), "missed_expected_changes": len(missed),
    }
    result["false_positive_finding_ids"] = false_positive
    result["missed_expected_change_ids"] = missed
    return result
