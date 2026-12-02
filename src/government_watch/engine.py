"""Evidence gates around candidate generation and separate semantic review."""

from __future__ import annotations

import copy
import difflib
import re
from typing import Any, Callable

from . import __version__
from .contracts import (
    AUDIT_CHECKS, ContractError, canonical_hash, text_hash,
    validate_analyst, validate_audit, validate_json_tree, validate_pair,
)

PRIORITY = {"high": 0, "medium": 1, "low": 2}
BASE_LIMITATIONS = [
    "This compares wording within the supplied scope. It does not determine current law, "
    "constitutionality, legal effect, intent, or personal consequences.",
    "Publication labels, dates, source URLs and completeness are supplied metadata. "
    "The comparison engine does not independently download or authenticate the sources.",
    "Exact quotation checks establish text membership, not semantic correctness. "
    "A semantic review may share an analyst's blind spots and does not establish recall.",
    "No verified findings means that no candidate passed the configured checks; "
    "it is not proof that there are no significant changes.",
    "Clause labels are analyst annotations; source spans are computed from the supplied text.",
]


def _base_report(pair: Any, review_mode: str) -> dict[str, Any]:
    safe_pair = pair if isinstance(pair, dict) else {}
    hashes = {}
    for side in ("old", "new"):
        doc = safe_pair.get(side, {})
        text = doc.get("text", "") if isinstance(doc, dict) else ""
        hashes[side] = text_hash(text) if isinstance(text, str) else None
    return {
        "schema_version": "1.0", "tool_version": __version__,
        "comparison_id": safe_pair.get("comparison_id", "invalid-input"),
        "analysis_status": "failed", "outcome": "failed", "review_mode": review_mode,
        "pair_sha256": canonical_hash(pair), "source_hashes": hashes,
        "pair": copy.deepcopy(safe_pair), "analyst_response": None, "findings": [], "reviews": [],
        "counts": {"proposed": 0, "approved": 0, "rejected": 0,
                   "unreviewed": 0, "displayed": 0, "not_displayed": 0},
        "coverage": {"input_complete": False, "analyst_complete": False,
                     "candidate_limit_reached": False},
        "limitations": list(BASE_LIMITATIONS), "errors": [], "provenance": {},
    }


def exact_span(text: str, quote: str, side: str) -> dict[str, Any]:
    """Use exact Unicode matching; ambiguity is held rather than guessed away."""
    start = text.find(quote)
    if start < 0:
        raise ContractError(f"{side} quotation is not an exact substring of its source")
    if text.find(quote, start + 1) >= 0:
        raise ContractError(f"{side} quotation is ambiguous; include more source context")
    return {"start": start, "end": start + len(quote), "quote": quote, "side": side}


def _spaced(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def check_evidence(pair: dict[str, Any], finding: dict[str, Any]) -> dict[str, Any]:
    """Deterministic checks do not purport to establish legal or semantic truth."""
    reasons: list[str] = []
    hints: list[str] = []
    evidence: dict[str, Any] = {"old": None, "new": None, "context": []}
    operation = finding["change_type"]
    old, new = finding["old_quote"], finding["new_quote"]
    correct_nulls = {
        "addition": old is None and new is not None,
        "deletion": old is not None and new is None,
        "rewording": old is not None and new is not None,
    }
    if not correct_nulls[operation]:
        reasons.append("Quote presence does not match the stated change type")
    for side in ("old", "new"):
        quote = finding[f"{side}_quote"]
        if quote is not None:
            try:
                evidence[side] = exact_span(pair[side]["text"], quote, side)
            except ContractError as exc:
                reasons.append(str(exc))
    for context in finding["context_quotes"]:
        try:
            span = exact_span(pair[context["side"]]["text"], context["quote"], context["side"])
            span["role"] = context["role"]
            evidence["context"].append(span)
        except ContractError as exc:
            reasons.append(f"Context: {exc}")
    if old is not None and new is not None and _spaced(old) == _spaced(new):
        reasons.append("The proposed before/after quotations are identical or differ only in whitespace")
    if operation == "addition" and new and new in pair["old"]["text"]:
        hints.append("Exact new quotation also occurs in the old scope; audit its context and absence claim")
    if operation == "deletion" and old and old in pair["new"]["text"]:
        hints.append("Exact old quotation also occurs in the new scope; audit its context and absence claim")
    return {"pass": not reasons, "reasons": reasons, "hints": hints, "evidence": evidence}


def analyze_pair(
    pair: Any,
    analyst: Callable[[dict[str, Any], int], dict[str, Any]],
    auditor: Callable[[dict[str, Any], dict[str, Any]], dict[str, Any]],
    *, candidate_limit: int = 20, display_limit: int = 5, max_chars: int = 100000,
    review_mode: str = "supplied_review",
) -> dict[str, Any]:
    """Run bounded analysis. Every candidate must pass code and semantic checks."""
    if not 1 <= candidate_limit <= 50:
        raise ContractError("Candidate limit must be between 1 and 50")
    if not 1 <= display_limit <= 5:
        raise ContractError("Display limit must be between 1 and 5")
    if review_mode not in {"fixture_replay", "supplied_review", "live_model"}:
        raise ContractError("Unknown review mode")
    validate_json_tree(pair)
    # Private snapshots prevent a caller/provider from changing evidence mid-run.
    frozen_pair = copy.deepcopy(pair)
    report = _base_report(frozen_pair, review_mode)
    try:
        validate_pair(frozen_pair, max_chars=max_chars)
    except ContractError as exc:
        report["errors"].append(str(exc))
        return report
    report["coverage"]["input_complete"] = True
    if review_mode == "fixture_replay":
        report["limitations"].insert(0, "Offline replay of assistant-authored expected fixtures. "
                                      "No live model analysis or independent semantic validation occurred.")
    if review_mode == "supplied_review":
        report["limitations"].insert(0, "Semantic review records were supplied by the caller. "
                                      "Hash binding checks consistency, not reviewer identity or independence.")
    if frozen_pair["origin"] == "synthetic":
        report["limitations"].insert(0, "Synthetic demonstration: this is not an actual bill or government action.")
    if frozen_pair["old"]["text"] == frozen_pair["new"]["text"]:
        report["analysis_status"] = "complete"
        report["outcome"] = "no_verified_findings"
        report["coverage"]["analyst_complete"] = True
        report["provenance"]["identical_text_short_circuit"] = True
        return report
    try:
        proposed = analyst(copy.deepcopy(frozen_pair), candidate_limit)
        validate_json_tree(proposed)
        candidates = copy.deepcopy(proposed)
        validate_analyst(candidates, candidate_limit=candidate_limit)
    except Exception as exc:
        report["errors"].append(_public_error("Analyst", exc))
        return report
    findings = candidates["findings"]
    report["analyst_response"] = copy.deepcopy(candidates)
    report["counts"]["proposed"] = len(findings)
    report["coverage"]["analyst_complete"] = candidates["coverage_complete"]
    # Reaching the bound is visible even if a model falsely omits its limit flag.
    report["coverage"]["candidate_limit_reached"] = (
        candidates["candidate_limit_reached"] or len(findings) == candidate_limit
    )
    seen_changes: set[str] = set()
    for finding in findings:
        deterministic = check_evidence(frozen_pair, finding)
        fingerprint = canonical_hash({k: finding[k] for k in ("change_type", "old_quote", "new_quote")})
        if fingerprint in seen_changes:
            deterministic["pass"] = False
            deterministic["reasons"].append("Duplicate before/after evidence already proposed")
        seen_changes.add(fingerprint)
        review = {
            "finding_id": finding["finding_id"], "finding_sha256": canonical_hash(finding),
            "pair_sha256": report["pair_sha256"], "accepted": False,
            "deterministic": deterministic, "audit": None,
            "reasons": list(deterministic["reasons"]),
        }
        if deterministic["pass"]:
            try:
                proposed_audit = auditor(copy.deepcopy(frozen_pair), copy.deepcopy(finding))
                validate_json_tree(proposed_audit)
                audit = copy.deepcopy(proposed_audit)
                validate_audit(audit)
                review["audit"] = audit
                for name in AUDIT_CHECKS:
                    if not audit["checks"][name]["pass"]:
                        review["reasons"].append(f"{name}: {audit['checks'][name]['reason']}")
                if audit["verdict"] != "approve":
                    review["reasons"].append("Auditor rejected the finding")
                # Explicit counterpart hints demand a written contextual explanation.
                if deterministic["hints"] and not audit["checks"]["absence_supported"]["reason"].strip():
                    review["reasons"].append("An exact counterpart requires an explicit absence/context explanation")
                review["accepted"] = not review["reasons"]
            except Exception as exc:
                review["reasons"].append(_public_error("Auditor", exc))
                report["counts"]["unreviewed"] += 1
        if review["accepted"]:
            accepted = copy.deepcopy(finding)
            accepted["finding_sha256"] = review["finding_sha256"]
            accepted["evidence"] = deterministic["evidence"]
            report["findings"].append(accepted)
            report["counts"]["approved"] += 1
        elif review["audit"] is not None or not deterministic["pass"]:
            report["counts"]["rejected"] += 1
        report["reviews"].append(review)
    report["findings"].sort(key=lambda f: PRIORITY[f["review_priority"]])
    count = report["counts"]
    count["displayed"] = min(display_limit, count["approved"])
    count["not_displayed"] = count["approved"] - count["displayed"]
    coverage = report["coverage"]
    incomplete = (not coverage["analyst_complete"] or coverage["candidate_limit_reached"]
                  or count["unreviewed"] > 0)
    report["analysis_status"] = "incomplete" if incomplete else "complete"
    if count["approved"]:
        report["outcome"] = "findings"
    elif incomplete or count["rejected"]:
        report["outcome"] = "needs_review"
    else:
        report["outcome"] = "no_verified_findings"
    if coverage["candidate_limit_reached"]:
        report["limitations"].append("The candidate limit was reached; additional changes may not have been assessed.")
    if not coverage["analyst_complete"]:
        report["limitations"].append("The analyst did not confirm complete processing of the supplied scope.")
    return report


def _public_error(stage: str, exc: Exception) -> str:
    # Never dump transport exceptions, request headers, keys or raw model output.
    if isinstance(exc, ContractError):
        return f"{stage}: {exc}"
    return f"{stage} failed ({type(exc).__name__}); no result was accepted for this step"


def diff_pair(pair: Any, *, max_chars: int = 100000) -> dict[str, Any]:
    validate_pair(pair, max_chars=max_chars)
    before, after = pair["old"]["text"], pair["new"]["text"]
    changes = []
    old_lines, new_lines = before.splitlines(keepends=True), after.splitlines(keepends=True)
    # This is an unreviewed navigation aid. Popular-line suppression bounds the
    # common repeated-line case; it is not used to determine semantic findings.
    matcher = difflib.SequenceMatcher(a=old_lines, b=new_lines, autojunk=True)
    for tag, a, b, c, d in matcher.get_opcodes():
        if tag != "equal":
            changes.append({"operation": tag, "old_lines": [a + 1, b], "new_lines": [c + 1, d],
                            "old_text": "".join(old_lines[a:b]), "new_text": "".join(new_lines[c:d])})
    return {
        "comparison_id": pair["comparison_id"], "pair_sha256": canonical_hash(pair),
        "classification": "unreviewed_wording_diff", "changes": changes,
        "limitations": ["Raw wording differences are not findings of substantive or legal significance.",
                        "Moved text and formatting changes may appear in this diff."],
    }


class ReplayReviewer:
    """Replay a hash-bound transcript without implying the reviews are authentic."""

    def __init__(self, pair: dict[str, Any], candidates: dict[str, Any], bundle: dict[str, Any]):
        validate_json_tree(pair)
        validate_json_tree(candidates)
        validate_json_tree(bundle)
        if not isinstance(bundle, dict):
            raise ContractError("Audit bundle must be a JSON object")
        self.pair_hash = canonical_hash(pair)
        self.candidates = copy.deepcopy(candidates)
        self.bundle = copy.deepcopy(bundle)
        if set(bundle) != {"schema_version", "pair_sha256", "finding_sha256", "reviews"}:
            raise ContractError("Audit bundle has unexpected or missing fields")
        if bundle["schema_version"] != "1.0" or bundle["pair_sha256"] != self.pair_hash:
            raise ContractError("Audit bundle is not bound to this input pair")
        validate_analyst(candidates, candidate_limit=50)
        if not isinstance(bundle["finding_sha256"], dict) or not isinstance(bundle["reviews"], dict):
            raise ContractError("Audit bundle hashes and reviews must be objects")
        ids = {f["finding_id"] for f in candidates["findings"]}
        if set(bundle["finding_sha256"]) != ids or not set(bundle["reviews"]).issubset(ids):
            raise ContractError("Audit bundle finding identities do not match candidates")
        for finding in candidates["findings"]:
            if bundle["finding_sha256"][finding["finding_id"]] != canonical_hash(finding):
                raise ContractError("Stale or modified finding does not match its audit binding")

    def analyst(self, pair: dict[str, Any], limit: int) -> dict[str, Any]:
        if canonical_hash(pair) != self.pair_hash:
            raise ContractError("Replay pair changed")
        return copy.deepcopy(self.candidates)

    def auditor(self, pair: dict[str, Any], finding: dict[str, Any]) -> dict[str, Any]:
        if canonical_hash(pair) != self.pair_hash:
            raise ContractError("Replay pair changed")
        if canonical_hash(finding) != self.bundle["finding_sha256"].get(finding["finding_id"]):
            raise ContractError("Replay finding changed")
        if finding["finding_id"] not in self.bundle["reviews"]:
            raise ContractError("No supplied audit for this finding")
        return copy.deepcopy(self.bundle["reviews"][finding["finding_id"]])
