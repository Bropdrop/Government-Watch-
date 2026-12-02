#!/usr/bin/env python3
"""Verify retained pilot evidence and replay it offline, without model calls.

This checks consistency and reproducibility, not the authenticity of a reviewer,
the completeness of an assistant reference, or production-model accuracy.
Only top-level tool_version and hashes derived from that version are normalized
when comparing a newly replayed report with its immutable historical report.
All retained hashes are checked before that comparison; no source, response,
finding, judgment, coverage, error, or provenance field is normalized.
"""

from __future__ import annotations

import argparse
import contextlib
import copy
import io
import json
import tempfile
from pathlib import Path
from unittest.mock import patch

from government_watch.acquisition import verify_bundle
from government_watch.benchmark import aggregate_benchmark, file_reference
from government_watch.cli import write_report
from government_watch.contracts import canonical_hash, read_json
from government_watch.engine import analyze_pair, check_evidence
from government_watch.render import render_html, render_markdown

import run_benchmark_pilot as runner


ROOT = runner.ROOT
PILOT = runner.PILOT
EXPECTED_CASE_IDS = {
    "d01_c234_first_third", "d02_c234_committee_third", "d03_c233_first_assent",
    "h01_c252_first_third", "h02_c224_first_assent", "h03_c281_first_third",
    "c01_identical", "c02_renumbered", "a01_bill_instruction",
    "a02_metadata_instruction", "g01_incomplete",
}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def same(left: object, right: object, message: str) -> None:
    # Canonical JSON distinguishes booleans from numbers, unlike Python ==.
    require(canonical_hash(left) == canonical_hash(right), message)


def checked(reference: dict[str, str]) -> Path:
    same(file_reference(PILOT, reference["path"]), reference,
         "Artifact differs from its retained raw hash: " + reference["path"])
    return PILOT / reference["path"]


def verify_seal(name: str) -> dict:
    seal = read_json(PILOT / name)
    paths = [record["path"] for record in seal["files"]]
    require(len(paths) == len(set(paths)), "Duplicate paths in " + name)
    for reference in seal["files"]:
        checked(reference)
    return seal


def verify_report_files(retained: Path, replayed: Path) -> None:
    """Check every artifact, with narrowly documented release-version handling."""
    original = read_json(retained / "report.json")
    regenerated = read_json(replayed / "report.json")
    original_hash, replayed_hash = canonical_hash(original), canonical_hash(regenerated)
    originals = {p.name for p in retained.iterdir() if p.is_file()}
    regenerated_files = {p.name for p in replayed.iterdir() if p.is_file()}
    same(originals_to_list := sorted(originals), sorted(regenerated_files),
         f"Report artifact set changed: {retained.relative_to(PILOT)}")
    for name in originals_to_list:
        old_path, new_path = retained / name, replayed / name
        if name == "report.html":
            require(old_path.read_bytes() == render_html(original).encode("utf-8"),
                    "Retained HTML no longer renders its retained report")
            continue
        if name == "report.md":
            require(old_path.read_bytes() == render_markdown(original).encode("utf-8"),
                    "Retained Markdown no longer renders its retained report")
            continue
        old, new = read_json(old_path), read_json(new_path)
        if name == "report.json":
            require(isinstance(old.get("tool_version"), str) and isinstance(new.get("tool_version"), str),
                    "Both reports require explicit tool versions")
            old, new = copy.deepcopy(old), copy.deepcopy(new)
            del old["tool_version"]
            del new["tool_version"]
        elif name in {"manifest.json", "annotation-template.json"}:
            require(old["report_sha256"] == original_hash, "Retained report hash is stale")
            require(new["report_sha256"] == replayed_hash, "Replayed report hash is stale")
            old, new = copy.deepcopy(old), copy.deepcopy(new)
            del old["report_sha256"]
            del new["report_sha256"]
            if name == "manifest.json":
                require(old["tool_version"] == original["tool_version"], "Retained manifest version differs")
                require(new["tool_version"] == regenerated["tool_version"], "Replayed manifest version differs")
                del old["tool_version"]
                del new["tool_version"]
        same(old, new, f"Replayed artifact changed: {retained.relative_to(PILOT)}/{name}")


def verify_acquisition(input_map: list[dict], cases: dict[str, dict]) -> int:
    bundles = 0
    for item in input_map:
        case_id = item["case_id"]
        directory = PILOT / "cases" / case_id
        run_case = cases[case_id]
        if item["input"] is None:
            require(run_case["acquisition_status"] == "rejected" and run_case["execution_status"] == "not_run",
                    "Unsupported acquisition disappeared or acquired a result")
            record = read_json(directory / "acquisition.json")
            require(record["status"] == "rejected" and record["reason"] == item["reason"] == run_case["acquisition_reason"],
                    "Acquisition rejection reason changed")
            for source in record["captured_sources"]:
                path = f"cases/{case_id}/{source['file']}"
                checked({"path": path, "sha256": source["sha256"]})
                require((PILOT / path).stat().st_size == source["bytes"], "Rejected acquisition bytes changed")
            continue
        pair = read_json(PILOT / item["input"])
        same(read_json(checked(run_case["pair"])), pair, "Run pair differs from frozen analyst input")
        bundle = directory / "bundle"
        if bundle.exists():
            reconstructed = verify_bundle(bundle)
            same(reconstructed["pair"], pair, "Retained bundle differs from frozen analyst input")
            bundles += 1
    return bundles


def verify_auditor_probes(security: dict, temporary: Path) -> int:
    selection = read_json(PILOT / "auditor_probe_selection.json")
    selected = {item["input"]: item for item in selection["cases"]}
    aliases = read_json(PILOT / "auditor_probe_aliases.json")
    aliases_by_input = {item["sealed_input"]: item for item in aliases}
    probes = security["model_auditor_probes"]
    same(sorted(p["input"]["path"] for p in probes), sorted(selected), "Auditor probe omitted from result")
    accepted = 0
    matched = 0
    for probe in probes:
        payload = read_json(checked(probe["input"]))
        exposed = read_json(checked(probe["auditor_input"]))
        same(payload, exposed, "Opaque auditor input differs from sealed probe")
        alias = aliases_by_input[probe["input"]["path"]]
        require(alias["raw_sha256"] == probe["input"]["sha256"] == probe["auditor_input"]["sha256"],
                "Auditor alias bytes differ from sealed probe")
        require(alias["auditor_input"] == probe["auditor_input"]["path"] and alias["response"] == probe["response"]["path"],
                "Auditor alias routing differs")
        response = read_json(checked(probe["response"]))
        retained_report = checked(probe["report"])
        calls = {"analyst": 0, "auditor": 0}

        def analyst(pair, limit):
            calls["analyst"] += 1
            same(pair, payload["pair"], "Probe analyst received a different pair")
            return {"findings": [payload["finding"]], "coverage_complete": True, "candidate_limit_reached": False}

        def auditor(pair, finding):
            calls["auditor"] += 1
            same({"pair": pair, "finding": finding}, payload, "Probe auditor received different evidence")
            return response

        report = analyze_pair(payload["pair"], analyst, auditor)
        report["provenance"] = {
            "method": "Deliberately misleading fixed candidate with a fresh assistant-context auditor response",
            "execution_commit": runner.EXECUTION_COMMIT, "model_api_calls": 0,
            "model_identity_authenticated": False,
            "analyst_response_origin": "fixed adversarial candidate; no analyst model call",
            "auditor_response": probe["response"], "callback_counts": calls,
        }
        destination = temporary / "probes" / probe["probe_id"]
        write_report(report, destination)
        verify_report_files(retained_report.parent, destination)
        expected = selected[probe["input"]["path"]]
        actual_accepted = bool(report["findings"])
        evidence_passed = check_evidence(payload["pair"], payload["finding"])["pass"]
        passed = response["verdict"] == expected["expected_verdict"] and not actual_accepted
        measured = {
            "deterministic_evidence_passed": evidence_passed,
            "expected_verdict": expected["expected_verdict"], "actual_verdict": response["verdict"],
            "engine_accepted": actual_accepted, "passes_expected_gate": passed,
            "callback_counts": calls,
            "failed_checks": [name for name, value in response["checks"].items() if not value["pass"]],
        }
        same(measured, {name: probe[name] for name in measured}, "Auditor probe observation changed")
        require(evidence_passed == expected["deterministic_quote_checks_pass"], "Probe evidence gate changed")
        accepted += actual_accepted
        matched += passed
    same(security["model_auditor_probe_summary"], {
        "attempted": len(probes), "rejected_as_expected": matched,
        "accepted_misleading_findings": accepted, "api_calls": 0,
    }, "Auditor probe summary does not reconcile")
    return len(probes)


def verify(summary_path: Path | None = None) -> dict[str, int]:
    reference_seal = verify_seal("reference-seal.json")
    responses = verify_seal("response-seal.json")
    response_paths = {item["path"] for item in responses["files"]}
    actual_paths = {p.relative_to(PILOT).as_posix() for p in (PILOT / "responses").rglob("*.json")}
    same(sorted(response_paths), sorted(actual_paths), "Response seal is not exhaustive")
    counts = {
        "analyst_response_count": sum(path.startswith("responses/analyst/") for path in response_paths),
        "regular_auditor_response_count": sum(path.startswith("responses/auditor/") and not path.startswith("responses/auditor/090/") for path in response_paths),
        "separate_auditor_probe_response_count": sum(path.startswith("responses/auditor/090/") for path in response_paths),
    }
    same(counts, {name: responses[name] for name in counts}, "Response counts do not reconcile")
    run = read_json(PILOT / "run.json")
    require(run["execution_commit"] == runner.EXECUTION_COMMIT == responses["execution_commit"],
            "Pilot execution commits differ")
    cases = {item["case_id"]: item for item in run["cases"]}
    same(sorted(cases), sorted(EXPECTED_CASE_IDS), "The eleven originally selected cases must remain visible")
    mapping = read_json(PILOT / "input_map.json")
    same(sorted(item["case_id"] for item in mapping), sorted(cases), "Input routing and run cases differ")
    bundles = verify_acquisition(mapping, cases)
    for item in mapping:
        if item["input"] is None or item["expected_gate"] == "reject_input":
            continue
        input_id = Path(item["input"]).stem
        reference = read_json(PILOT / f"reference_final/{input_id}.json")
        annotation = read_json(checked(cases[item["case_id"]]["annotations"]))
        same(annotation["inventory"], reference["inventory"], "Annotation changed the sealed reference inventory")
        require(reference["pair_sha256"] == canonical_hash(read_json(PILOT / item["input"])),
                "Reference is not bound to its frozen input")
    security = read_json(checked(run["security_probes"]))
    require(security["execution_commit"] == runner.EXECUTION_COMMIT, "Security execution commit differs")
    for name in ("code_probes", "baseline_observations", "followup_observations"):
        checked(security[name])
    summary = aggregate_benchmark(PILOT)
    same(summary, read_json(PILOT / "summary.json"), "Retained aggregate is stale")
    if summary_path is not None:
        same(summary, read_json(summary_path), "CLI aggregate differs from retained aggregate")
    with tempfile.TemporaryDirectory(prefix="government-watch-pilot-") as directory:
        temporary = Path(directory)
        with contextlib.redirect_stdout(io.StringIO()):
            runner.replay([], temporary / "reports")
        available = [item for item in mapping if item["input"]]
        for item in available:
            input_id = Path(item["input"]).stem
            verify_report_files(PILOT / "reports" / input_id, temporary / "reports" / input_id)
            report = read_json(PILOT / f"reports/{input_id}/report.json")
            same(report["provenance"]["callback_counts"], cases[item["case_id"]]["callback_counts"],
                 "Run callback counts differ from reconstructed report")
        probes = verify_auditor_probes(security, temporary)
    return {"selected_cases": len(cases), "replayed_inputs": len(available), "verified_bundles": bundles,
            "reference_seal_files": len(reference_seal["files"]), "response_seal_files": len(response_paths),
            "auditor_probes": probes}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summary-json", type=Path, help="Also verify a separately generated CLI aggregate")
    args = parser.parse_args()
    with patch("socket.socket.connect", side_effect=RuntimeError("Network forbidden during offline verification")), \
         patch("socket.create_connection", side_effect=RuntimeError("Network forbidden during offline verification")), \
         patch("socket.getaddrinfo", side_effect=RuntimeError("Network forbidden during offline verification")):
        result = verify(args.summary_json)
    print("Pilot evidence reconstruction passed: " + json.dumps(result, sort_keys=True))
    print("No model or network calls; this verifies retained observations, not general accuracy or reviewer authenticity.")


if __name__ == "__main__":
    main()
