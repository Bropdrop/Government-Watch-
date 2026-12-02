"""Strict input/output contracts, stable hashes and safe JSON decoding."""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import stat
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from jsonschema import Draft202012Validator

CATEGORIES = (
    "scope_and_definitions", "rights_duties_and_permissions",
    "eligibility_and_benefits", "taxes_fees_and_funding",
    "enforcement_and_penalties", "government_powers",
    "oversight_appeals_and_review", "privacy_and_disclosure",
    "commencement_and_transition", "other_substantive_change",
)
AUDIT_CHECKS = (
    "real_change", "context_preserved", "summary_accurate", "category_correct",
    "priority_defensible", "neutral_tone", "significance_grounded",
    "scope_and_status", "absence_supported",
)
MAX_JSON_BYTES = 4_000_000
MAX_JSON_DEPTH = 64
MAX_JSON_NODES = 100_000
MAX_JSON_INTEGER_BITS = 4096


def obj(properties: dict[str, Any]) -> dict[str, Any]:
    return {"type": "object", "properties": properties,
            "required": list(properties), "additionalProperties": False}


def enum(*values: str) -> dict[str, Any]:
    return {"type": "string", "enum": list(values)}


STRING = {"type": "string"}
NULLABLE_STRING = {"type": ["string", "null"]}
DOCUMENT_SCHEMA = obj({
    "parliament": {"type": "integer", "minimum": 1},
    "session": {"type": "integer", "minimum": 1},
    "bill_number": STRING, "language": enum("en", "fr"),
    "version_label": STRING, "published_at": STRING,
    "source_url": STRING, "text": STRING,
    "completeness": enum("complete", "incomplete", "unknown"),
})
PAIR_SCHEMA = obj({
    "schema_version": enum("1.0"), "comparison_id": STRING,
    "jurisdiction": enum("CA-federal"), "comparison_type": enum("bill_versions"),
    "origin": enum("synthetic", "supplied"),
    "scope": obj({"kind": enum("full_bill", "selected_clauses"), "description": STRING}),
    "old": DOCUMENT_SCHEMA, "new": DOCUMENT_SCHEMA,
})
FINDING_SCHEMA = obj({
    "finding_id": STRING,
    "change_type": enum("addition", "deletion", "rewording"),
    "category": enum(*CATEGORIES), "review_priority": enum("high", "medium", "low"),
    "headline": STRING, "old_quote": NULLABLE_STRING, "new_quote": NULLABLE_STRING,
    "old_clause": NULLABLE_STRING, "new_clause": NULLABLE_STRING,
    "what_changed": STRING, "why_it_may_matter": STRING,
    "context_quotes": {"type": "array", "items": obj({
        "side": enum("old", "new"), "quote": STRING, "role": STRING,
    })},
})
ANALYST_SCHEMA = obj({
    "findings": {"type": "array", "items": FINDING_SCHEMA},
    "coverage_complete": {"type": "boolean"},
    "candidate_limit_reached": {"type": "boolean"},
})
AUDIT_SCHEMA = obj({
    "checks": obj({name: obj({"pass": {"type": "boolean"}, "reason": STRING})
                   for name in AUDIT_CHECKS}),
    "verdict": enum("approve", "reject"), "suggested_fix": STRING,
})


class ContractError(ValueError):
    """Input violates the documented data contract."""


def validate_json_tree(value: Any) -> None:
    """Bound ordinary JSON data before hashing, copying or schema traversal.

    The walk is iterative and counts object keys as nodes. Reused acyclic
    containers are allowed and counted each time, as they are when serialized.
    Byte accounting matches compact, ensure_ascii=False UTF-8 JSON. Strings
    are checked without changing their Unicode, whitespace or punctuation.
    """
    pending = [(value, 0, False)]
    active: set[int] = set()
    nodes = 0
    encoded_bytes = 0
    while pending:
        current, depth, leaving = pending.pop()
        if leaving:
            active.remove(id(current))
            continue
        nodes += 1
        if nodes > MAX_JSON_NODES or depth > MAX_JSON_DEPTH:
            raise ContractError("JSON tree exceeds its depth or node limit")
        kind = type(current)
        if kind in (dict, list):
            if id(current) in active:
                raise ContractError("Cyclic data is not valid JSON")
            count = len(current)
            child_nodes = count * 2 if kind is dict else count
            if child_nodes > MAX_JSON_NODES - nodes:
                raise ContractError("JSON tree exceeds its node limit")
            # Brackets/braces, separators and (for objects) key/value colons.
            encoded_bytes += 2 + max(0, count - 1) + (count if kind is dict else 0)
            active.add(id(current))
            pending.append((current, depth, True))
            if kind is dict:
                for key, item in reversed(current.items()):
                    if type(key) is not str:
                        raise ContractError("JSON object keys must be strings")
                    pending.append((item, depth + 1, False))
                    pending.append((key, depth + 1, False))
            else:
                pending.extend((item, depth + 1, False) for item in reversed(current))
        elif kind is str:
            if len(current) > MAX_JSON_BYTES:
                raise ContractError("JSON data exceeds its byte limit")
            try:
                encoded_bytes += len(json.dumps(current, ensure_ascii=False).encode("utf-8"))
            except UnicodeError:
                raise ContractError("JSON strings must contain valid Unicode scalar values") from None
        elif current is None:
            encoded_bytes += 4
        elif kind is bool:
            encoded_bytes += 4 if current else 5
        elif kind is int:
            if current.bit_length() > MAX_JSON_INTEGER_BITS:
                raise ContractError("JSON integer exceeds its supported size")
            encoded_bytes += len(str(current))
        elif kind is float:
            if not math.isfinite(current):
                raise ContractError("Non-finite JSON numbers are not permitted")
            encoded_bytes += len(json.dumps(current, allow_nan=False))
        else:
            raise ContractError("Only ordinary JSON data types are supported")
        if encoded_bytes > MAX_JSON_BYTES:
            raise ContractError("JSON data exceeds its byte limit")


def canonical_hash(value: Any) -> str:
    validate_json_tree(value)
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"),
                         ensure_ascii=False, allow_nan=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def text_hash(value: str) -> str:
    if type(value) is not str:
        raise ContractError("Source text must be a string")
    try:
        return hashlib.sha256(value.encode("utf-8")).hexdigest()
    except UnicodeError:
        raise ContractError("Source text must contain valid Unicode scalar values") from None


def _unique_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ContractError("Duplicate JSON object key")
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    raise ContractError(f"Non-finite JSON value is not permitted: {value}")


def load_json_text(text: str) -> Any:
    try:
        if type(text) is not str:
            raise ContractError("JSON input must be text")
        if len(text.encode("utf-8")) > MAX_JSON_BYTES:
            raise ContractError("JSON input exceeds 4 MB limit")
        value = json.loads(text, object_pairs_hook=_unique_keys,
                           parse_constant=_reject_constant)
        validate_json_tree(value)
        return value
    except ContractError:
        raise
    except (ValueError, UnicodeError, RecursionError, OverflowError) as exc:
        raise ContractError("Invalid JSON input") from exc


def read_json(path: str | Path) -> Any:
    try:
        source = Path(path)
        if source.is_symlink() or not stat.S_ISREG(source.stat(follow_symlinks=False).st_mode):
            raise ContractError("JSON input must be a regular file without a symbolic link")
        descriptor = os.open(source, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
                             | getattr(os, "O_NONBLOCK", 0))
        with os.fdopen(descriptor, "rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise ContractError("JSON input must be a regular file")
            raw = stream.read(MAX_JSON_BYTES + 1)
    except OSError:
        raise ContractError("Unable to read JSON input as a regular file") from None
    if len(raw) > MAX_JSON_BYTES:
        raise ContractError("JSON input exceeds 4 MB limit")
    try:
        return load_json_text(raw.decode("utf-8"))
    except UnicodeError as exc:
        raise ContractError("Input must be valid UTF-8") from exc


def _schema_validate(value: Any, schema: dict[str, Any], label: str) -> None:
    validate_json_tree(value)
    error = next(Draft202012Validator(schema).iter_errors(value), None)
    if error:
        location = ".".join(str(x) for x in error.absolute_path) or "root"
        # Do not echo arbitrary source/model content in exceptions or API logs.
        raise ContractError(f"{label}: invalid {location} ({error.validator})")


def safe_https_url(value: str) -> bool:
    try:
        parsed = urlsplit(value)
        return bool(parsed.scheme == "https" and parsed.hostname
                    and not parsed.username and not parsed.password
                    and not re.search(r"[\x00-\x20\\]", value))
    except ValueError:
        return False


def validate_pair(pair: Any, *, max_chars: int = 100000) -> dict[str, Any]:
    _schema_validate(pair, PAIR_SCHEMA, "Pair")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,119}", pair["comparison_id"]):
        raise ContractError("comparison_id must be a short safe identifier")
    if not pair["scope"]["description"].strip():
        raise ContractError("The compared scope needs a description")
    identity = ("parliament", "session", "bill_number", "language")
    if any(pair["old"][key] != pair["new"][key] for key in identity):
        raise ContractError("Both documents must identify the same bill, session and language")
    dates = []
    for side in ("old", "new"):
        doc = pair[side]
        if not re.fullmatch(r"[CS]-[1-9][0-9]{0,4}", doc["bill_number"]):
            raise ContractError(f"{side}: expected a Canadian federal bill number")
        if not doc["version_label"].strip() or len(doc["version_label"]) > 300:
            raise ContractError(f"{side}: invalid version label")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", doc["published_at"]):
            raise ContractError(f"{side}: publication date must be YYYY-MM-DD")
        try:
            dates.append(date.fromisoformat(doc["published_at"]))
        except ValueError as exc:
            raise ContractError(f"{side}: invalid publication date") from exc
        if not safe_https_url(doc["source_url"]):
            raise ContractError(f"{side}: source URL must be a credential-free HTTPS URL")
        if doc["completeness"] != "complete":
            raise ContractError(f"{side}: supplied scope completeness is {doc['completeness']}")
        if not doc["text"].strip():
            raise ContractError(f"{side}: empty text cannot establish additions or deletions")
        if len(doc["text"]) > max_chars:
            raise ContractError(f"{side}: text exceeds the {max_chars}-character scope limit")
        if "\x00" in doc["text"]:
            raise ContractError(f"{side}: source text contains a NUL character")
    if dates[0] > dates[1]:
        raise ContractError("Old publication date must not follow the new publication date")
    return pair


def validate_analyst(payload: Any, candidate_limit: int = 20) -> dict[str, Any]:
    _schema_validate(payload, ANALYST_SCHEMA, "Analyst output")
    if len(payload["findings"]) > candidate_limit:
        raise ContractError("Analyst exceeded the configured candidate limit")
    seen = set()
    for finding in payload["findings"]:
        fid = finding["finding_id"]
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}", fid) or fid in seen:
            raise ContractError("Finding identifiers must be unique, short safe identifiers")
        seen.add(fid)
        if len(finding["headline"].split()) > 15:
            raise ContractError(f"{fid}: headline exceeds 15 words")
        for key in ("headline", "what_changed", "why_it_may_matter"):
            if not finding[key].strip() or len(finding[key]) > 3000:
                raise ContractError(f"{fid}: invalid {key} length")
        if len(finding["context_quotes"]) > 10:
            raise ContractError(f"{fid}: too many context quotations")
        for side in ("old", "new"):
            quote, clause = finding[f"{side}_quote"], finding[f"{side}_clause"]
            if (quote is None) != (clause is None):
                raise ContractError(f"{fid}: null quotation and clause must agree")
            if quote is not None and (not quote.strip() or len(quote) > 20000):
                raise ContractError(f"{fid}: quotation must be nonempty and at most 20000 characters")
            if clause is not None and (not clause.strip() or len(clause) > 300):
                raise ContractError(f"{fid}: invalid clause label")
        for context in finding["context_quotes"]:
            if not context["quote"].strip() or len(context["quote"]) > 20000:
                raise ContractError(f"{fid}: invalid context quotation")
            if not context["role"].strip() or len(context["role"]) > 300:
                raise ContractError(f"{fid}: invalid context role")
    return payload


def validate_audit(payload: Any) -> dict[str, Any]:
    _schema_validate(payload, AUDIT_SCHEMA, "Auditor output")
    for key, check in payload["checks"].items():
        if not check["pass"] and not check["reason"].strip():
            raise ContractError(f"Failed audit check {key} needs a reason")
        if len(check["reason"]) > 2000:
            raise ContractError("Audit reason exceeds limit")
    if len(payload["suggested_fix"]) > 2000:
        raise ContractError("Suggested fix exceeds limit")
    return payload
