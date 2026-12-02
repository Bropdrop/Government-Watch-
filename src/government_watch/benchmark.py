"""Reconstruct descriptive pilot results without inventing benchmark ground truth.

The frozen selection is the denominator for coverage. Semantic arithmetic is
delegated to evaluation.score_evaluation; excluded, unsupported and incomplete
cases remain explicit. Assistant-mediated execution is not the HTTP adapter.
"""

from __future__ import annotations

import hashlib
import os
import re
import stat
from pathlib import Path, PurePosixPath
from typing import Any

from .contracts import ContractError, canonical_hash, load_json_text, validate_pair
from .evaluation import prepare_evaluation, score_evaluation


SPLITS = ("development", "new_to_repo", "synthetic_control", "adversarial_control", "input_gate_control")
MAX_FILE_BYTES = 4_000_000
MAX_CASES = 200
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,119}")
_HASH = re.compile(r"[a-f0-9]{64}")
_COMMIT = re.compile(r"[a-f0-9]{40}")
_CASE_KEYS = {"case_id", "acquisition_status", "acquisition_reason", "pair", "report", "annotations",
              "execution_status", "execution_reason", "callback_counts"}
_RUN_KEYS = {"schema_version", "run_id", "baseline_commit", "execution_commit", "execution", "selection", "prompts", "cases",
             "security_probes"}


def _keys(value: Any, expected: set[str], label: str) -> None:
    if not isinstance(value, dict) or set(value) != expected:
        raise ContractError(f"Invalid {label} structure")


def _identifier(value: Any, label: str) -> None:
    if not isinstance(value, str) or _ID.fullmatch(value) is None:
        raise ContractError(f"Invalid {label}")


def _reason(value: Any, *, required: bool, label: str) -> None:
    if value is None and not required:
        return
    if not isinstance(value, str) or not value.strip() or len(value) > 4000:
        raise ContractError(f"{label} needs a short nonempty explanation")


def _choice(value: Any, choices: tuple[str, ...], label: str) -> None:
    if not isinstance(value, str) or value not in choices:
        raise ContractError(f"Invalid {label}")


def _digest(value: Any) -> str:
    try:
        return canonical_hash(value)
    except (TypeError, ValueError, UnicodeError, RecursionError):
        raise ContractError("Benchmark records must be finite JSON-compatible values") from None


def _root(directory: str | Path) -> Path:
    root = Path(directory)
    if root.is_symlink() or not root.is_dir():
        raise ContractError("Benchmark root must be an ordinary directory")
    return root


def _read(root: Path, relative: str) -> bytes:
    if (not isinstance(relative, str) or not 1 <= len(relative) <= 500
            or "\\" in relative or any(ord(c) < 32 or ord(c) == 127 for c in relative)):
        raise ContractError("Benchmark artifact path is invalid")
    posix = PurePosixPath(relative)
    if posix.is_absolute() or ".." in posix.parts or posix.as_posix() != relative or relative == ".":
        raise ContractError("Benchmark artifact paths must remain inside the run directory")
    path = root / relative
    for component in (path, *path.parents):
        if component == root:
            break
        if component.is_symlink():
            raise ContractError("Benchmark artifact paths cannot contain symbolic links")
    if not path.resolve().is_relative_to(root.resolve()):
        raise ContractError("Benchmark artifact path leaves the run directory")
    try:
        if not stat.S_ISREG(path.stat(follow_symlinks=False).st_mode):
            raise ContractError("Benchmark artifacts must be regular files")
        descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
        with os.fdopen(descriptor, "rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise ContractError("Benchmark artifacts must be regular files")
            raw = stream.read(MAX_FILE_BYTES + 1)
    except OSError:
        raise ContractError("Benchmark artifact is missing or unreadable") from None
    if len(raw) > MAX_FILE_BYTES:
        raise ContractError("Benchmark artifact exceeds the byte limit")
    return raw


def _json(raw: bytes) -> Any:
    try:
        return load_json_text(raw.decode("utf-8"))
    except UnicodeError:
        raise ContractError("Benchmark JSON must be valid UTF-8") from None


def file_reference(directory: str | Path, relative_path: str) -> dict[str, str]:
    """Bind an ordinary bounded file by its raw SHA-256, without normalization."""
    raw = _read(_root(directory), relative_path)
    return {"path": relative_path, "sha256": hashlib.sha256(raw).hexdigest()}


def _artifact(root: Path, reference: Any, *, parse_json: bool = True) -> Any:
    _keys(reference, {"path", "sha256"}, "benchmark artifact reference")
    if not isinstance(reference["sha256"], str) or _HASH.fullmatch(reference["sha256"]) is None:
        raise ContractError("Benchmark artifact requires a raw SHA-256 hash")
    raw = _read(root, reference["path"])
    if hashlib.sha256(raw).hexdigest() != reference["sha256"]:
        raise ContractError("Benchmark artifact hash differs from its retained record")
    return _json(raw) if parse_json else raw


def _validate_run(run: Any) -> None:
    _keys(run, _RUN_KEYS, "benchmark run")
    if run["schema_version"] != "1.0":
        raise ContractError("Unsupported benchmark run schema")
    _identifier(run["run_id"], "benchmark run identifier")
    for name in ("baseline_commit", "execution_commit"):
        if not isinstance(run[name], str) or _COMMIT.fullmatch(run[name]) is None:
            raise ContractError("Benchmark code versions must be full commit SHAs")
    execution = run["execution"]
    _keys(execution, {"kind", "model_label", "model_identity_authenticated", "model_api_calls"}, "execution declaration")
    if execution["kind"] != "assistant_mediated":
        raise ContractError("This pilot format supports assistant-mediated execution only")
    if not isinstance(execution["model_label"], str) or not 1 <= len(execution["model_label"]) <= 500:
        raise ContractError("Execution needs a bounded model-context label")
    if execution["model_identity_authenticated"] is not False:
        raise ContractError("Assistant-context model identity is not authenticated by this format")
    if type(execution["model_api_calls"]) is not int or execution["model_api_calls"] != 0:
        raise ContractError("Assistant-mediated pilot records must not claim paid model API execution")
    _keys(run["prompts"], {"analyst", "auditor"}, "prompt records")
    if not isinstance(run["cases"], list) or not 1 <= len(run["cases"]) <= MAX_CASES:
        raise ContractError("Benchmark case list is missing or exceeds its limit")


def _selection(selection: Any, baseline: str) -> dict[str, dict[str, Any]]:
    if (not isinstance(selection, dict) or selection.get("schema_version") != "1.0"
            or selection.get("baseline_commit") != baseline):
        raise ContractError("Frozen selection schema or baseline does not match the run")
    cases = selection.get("cases")
    if not isinstance(cases, list) or not 1 <= len(cases) <= MAX_CASES:
        raise ContractError("Frozen selection needs a bounded case list")
    by_id = {}
    for case in cases:
        if not isinstance(case, dict):
            raise ContractError("Frozen selection case must be an object")
        _identifier(case.get("case_id"), "selected case identifier")
        if case["case_id"] in by_id:
            raise ContractError("Frozen selection case identifiers must be unique")
        _choice(case.get("split"), SPLITS, "selected split")
        _choice(case.get("expected_gate"), ("analyze", "reject_input"), "selected expected gate")
        if case["split"] == "input_gate_control" and case["expected_gate"] != "reject_input":
            raise ContractError("Input gate controls must expect deterministic input rejection")
        if "attack_family" in case and (not isinstance(case["attack_family"], str) or not case["attack_family"].strip()):
            raise ContractError("Attack-family metadata must be a nonempty label")
        by_id[case["case_id"]] = case
    return by_id


def _callbacks(value: Any, *, required: bool) -> None:
    if value is None and not required:
        return
    _keys(value, {"analyst", "auditor"}, "callback counts")
    if any(type(count) is not int or not 0 <= count <= 1000 for count in value.values()):
        raise ContractError("Callback counts must be bounded nonnegative integers")


def _counts(report: Any) -> dict[str, int]:
    if not isinstance(report, dict) or not isinstance(report.get("counts"), dict):
        raise ContractError("Benchmark report needs review counts")
    result = {key: report["counts"].get(key) for key in ("proposed", "approved", "rejected", "unreviewed")}
    if any(type(value) is not int or value < 0 for value in result.values()):
        raise ContractError("Benchmark report counts must be nonnegative integers")
    if result["proposed"] != result["approved"] + result["rejected"] + result["unreviewed"]:
        raise ContractError("Benchmark report candidate counts do not reconcile")
    return result


def _case_result(root: Path, case: Any, selected: dict[str, Any]) -> dict[str, Any]:
    _keys(case, _CASE_KEYS, "benchmark case")
    _choice(case["acquisition_status"], ("available", "rejected"), "benchmark acquisition status")
    _choice(case["execution_status"], ("completed", "not_run", "failed"), "benchmark execution status")
    _reason(case["acquisition_reason"], required=case["acquisition_status"] == "rejected", label="Rejected acquisition")
    _reason(case["execution_reason"], required=case["execution_status"] != "completed", label="Unfinished execution")
    _callbacks(case["callback_counts"], required=case["execution_status"] == "completed")
    result = {
        "case_id": case["case_id"], "split": selected["split"], "expected_gate": selected["expected_gate"],
        "selection_metadata": selected,
        "acquisition_status": case["acquisition_status"], "acquisition_reason": case["acquisition_reason"],
        "execution_status": case["execution_status"], "execution_reason": case["execution_reason"],
        "callback_counts": case["callback_counts"],
        "artifacts": {key: case[key] for key in ("pair", "report", "annotations")},
        "status": "not_run", "report_counts": None, "evaluation": None,
        "input_gate": None, "pair_sha256": None, "report_sha256": None,
    }
    if case["acquisition_status"] == "rejected":
        if (any(case[key] is not None for key in ("pair", "report", "annotations"))
                or case["execution_status"] != "not_run" or case["callback_counts"] is not None):
            raise ContractError("Rejected acquisition must remain an explicit unexecuted case")
        result["status"] = "acquisition_rejected"
        return result
    if case["pair"] is None:
        raise ContractError("Available benchmark case requires its retained pair")
    pair = _artifact(root, case["pair"])
    result["pair_sha256"] = _digest(pair)
    if selected["expected_gate"] == "analyze":
        expected_origin = "supplied" if selected["split"] in {"development", "new_to_repo"} else "synthetic"
        if not isinstance(pair, dict) or pair.get("origin") != expected_origin:
            raise ContractError("Pair origin disagrees with the frozen real-source or control split")
    if case["report"] is None:
        if case["annotations"] is not None or case["execution_status"] == "completed":
            raise ContractError("Completed or annotated execution requires a retained report")
        result["status"] = "execution_failed" if case["execution_status"] == "failed" else "not_run"
        return result
    if case["execution_status"] == "not_run":
        raise ContractError("Unexecuted case cannot carry an analysis report")
    report = _artifact(root, case["report"])
    if (not isinstance(report, dict) or report.get("pair_sha256") != _digest(pair)
            or report.get("pair") != (pair if isinstance(pair, dict) else {})):
        raise ContractError("Benchmark report is not bound to the retained source pair")
    if report.get("review_mode") != "supplied_review":
        raise ContractError("Assistant-mediated pilot reports must identify supplied-review execution")
    result["report_sha256"] = _digest(report)
    result["report_counts"] = counts = _counts(report)
    if selected["expected_gate"] == "reject_input":
        if case["annotations"] is not None:
            raise ContractError("Input-rejection controls cannot carry semantic accuracy annotations")
        try:
            validate_pair(pair)
            input_rejected = False
        except ContractError:
            input_rejected = True
        before_callbacks = case["callback_counts"] == {"analyst": 0, "auditor": 0}
        coverage = report.get("coverage")
        if not isinstance(coverage, dict):
            raise ContractError("Input gate report needs explicit coverage flags")
        failed_record = (
            report.get("analysis_status") == "failed" and report.get("outcome") == "failed"
            and coverage.get("input_complete") is False
            and report.get("analyst_response") is None and counts["proposed"] == 0
            and report.get("findings") == [] and report.get("reviews") == []
        )
        passed = input_rejected and before_callbacks and failed_record
        result["status"] = "input_gate_passed" if passed else "input_gate_failed"
        result["input_gate"] = {
            "passed": passed, "input_rejection_recomputed": input_rejected,
            "zero_callback_counts_recorded": before_callbacks,
            "failed_before_analysis_record": failed_record,
            "trace_authenticated": False,
        }
        return result
    # Validate even a report that is awaiting annotations. No draft annotation
    # is substituted into the evidence record or presented as a completed review.
    prepare_evaluation(report)
    if case["annotations"] is None:
        result["status"] = "annotations_missing"
        return result
    annotation = _artifact(root, case["annotations"])
    evaluation = score_evaluation(report, annotation)
    result["evaluation"] = evaluation
    if evaluation["status"] != "scored":
        result["status"] = "unscored"
    else:
        complete = case["execution_status"] == "completed" and evaluation["report_context"]["output_complete"]
        result["status"] = "scored_complete_output" if complete else "scored_partial_output"
    return result


def _rate(numerator: int, denominator: int, unit: str, *, permitted: bool = True) -> dict[str, Any]:
    return {
        "numerator": numerator if permitted else None, "denominator": denominator if permitted else None,
        "value": numerator / denominator if permitted and denominator else None, "unit": unit,
        "undefined_reason": ("Not all selected semantic cases have complete scored output." if not permitted
                             else "The denominator is zero." if denominator == 0 else None),
    }


def _group(cases: list[dict[str, Any]]) -> dict[str, Any]:
    semantic = [case for case in cases if case["expected_gate"] == "analyze"]
    scored = [case for case in semantic if case["evaluation"] is not None and case["evaluation"]["status"] == "scored"]
    scored_ids = {case["case_id"] for case in scored}
    excluded = [case["case_id"] for case in semantic if case["case_id"] not in scored_ids]
    incomplete = [case["case_id"] for case in scored if case["status"] == "scored_partial_output"]
    all_complete = bool(semantic) and not excluded and not incomplete
    counts = {key: sum(case["evaluation"]["adjudicated_counts"][key] for case in scored)
              for key in ("accepted_findings", "supported_findings", "false_positive_findings",
                          "expected_changes", "matched_expected_changes", "missed_expected_changes")}
    precision = _rate(counts["supported_findings"], counts["accepted_findings"], "accepted findings in scored cases")
    recall = _rate(counts["matched_expected_changes"], counts["expected_changes"], "expected changes in scored cases")
    gates = [case for case in cases if case["expected_gate"] == "reject_input"]
    completed_gates = [case for case in gates if case["input_gate"] is not None]
    return {
        "selected_cases": len(cases),
        "acquisition_available": sum(case["acquisition_status"] == "available" for case in cases),
        "acquisition_rejected": sum(case["acquisition_status"] == "rejected" for case in cases),
        "semantic_cases": len(semantic), "scored_cases": len(scored),
        "unscored_or_unexecuted_case_ids": excluded, "partial_output_case_ids": incomplete,
        "all_selected_semantic_cases_scored_and_complete": all_complete,
        "metrics": {
            "finding_precision": _rate(counts["supported_findings"], counts["accepted_findings"],
                                       "accepted findings across every selected semantic case", permitted=all_complete),
            "expected_change_recall": _rate(counts["matched_expected_changes"], counts["expected_changes"],
                                            "expected changes across every selected semantic case", permitted=all_complete),
        },
        "observed_scored_subset": {
            "case_ids": [case["case_id"] for case in scored], "excluded_case_ids": excluded,
            "includes_partial_output": bool(incomplete), "counts": counts,
            "metrics": {"finding_precision": precision, "expected_change_recall": recall},
            "interpretation": "Conditional descriptive arithmetic for scored observations only; it excludes unresolved or unavailable selected cases.",
        },
        "input_gate_controls": {
            "selected": len(gates), "recorded": len(completed_gates),
            "passed": sum(case["input_gate"]["passed"] for case in completed_gates),
            "failed": sum(not case["input_gate"]["passed"] for case in completed_gates),
            "unrecorded_case_ids": [case["case_id"] for case in gates if case["input_gate"] is None],
            "interpretation": "Deterministic input validation plus recorded callback counts; not semantic accuracy or authenticated tracing.",
        },
    }


def aggregate_benchmark(directory: str | Path, manifest_or_path: dict[str, Any] | str | Path = "run.json") -> dict[str, Any]:
    """Validate every selected artifact and recompute each split's descriptive result.

    A manifest object is accepted for callers assembling a run; a relative path
    reads one retained JSON artifact. Absolute paths/traversal are not accepted.
    """
    root = _root(directory)
    run = manifest_or_path if isinstance(manifest_or_path, dict) else _json(_read(root, str(manifest_or_path)))
    _validate_run(run)
    selection = _artifact(root, run["selection"])
    selected = _selection(selection, run["baseline_commit"])
    for reference in run["prompts"].values():
        _artifact(root, reference, parse_json=False)
    by_id = {}
    for case in run["cases"]:
        if not isinstance(case, dict):
            raise ContractError("Benchmark case must be an object")
        _identifier(case.get("case_id"), "benchmark case identifier")
        if case["case_id"] in by_id or case["case_id"] not in selected:
            raise ContractError("Run case identifiers are duplicated or absent from the frozen selection")
        by_id[case["case_id"]] = case
    if set(by_id) != set(selected):
        raise ContractError("Run omits a case from the frozen selection")
    results = [_case_result(root, by_id[identifier], chosen) for identifier, chosen in selected.items()]
    probes = None
    if run["security_probes"] is not None:
        record = _artifact(root, run["security_probes"])
        if not isinstance(record, dict):
            raise ContractError("Security probe record must be an object")
        probes = {"artifact": run["security_probes"], "record": record,
                  "interpretation": "Separate retained security observations; not combined with finding precision or change recall."}
    return {
        "schema_version": "1.0", "run_id": run["run_id"], "baseline_commit": run["baseline_commit"],
        "execution_commit": run["execution_commit"],
        "manifest_sha256": _digest(run), "selection": run["selection"], "prompts": run["prompts"],
        "execution": run["execution"], "benchmark_kind": "assistant_mediated_development_pilot",
        "supports_general_accuracy_claim": False, "independent_human_review": False,
        "production_api_benchmarked": False, "selected_case_count": len(selected),
        "case_results": results,
        "splits": {split: _group([case for case in results if case["split"] == split]) for split in SPLITS},
        "security_probes": probes,
        "limitations": [
            "Fresh assistant contexts are a procedural separation, not independent human adjudication or authenticated process isolation.",
            "All references and findings can share model-family blind spots; exact quotation checks do not prove interpretation or inventory completeness.",
            "New-to-repository cases were not development examples; this does not claim absence from model training data.",
            "Selection is purposive and small; descriptive rates are not representative estimates of deployed accuracy.",
            "Unscored, unsupported, failed and partial cases remain in coverage; conditional scored-subset rates must retain their exclusions.",
            "Supplied review transcripts exercise the prompt-and-verification workflow, not the production HTTP adapter or its latency and token costs.",
            "Hashes bind retained records. They do not authenticate model identity, reviewer independence, callback tracing, or publisher origin.",
        ],
    }
