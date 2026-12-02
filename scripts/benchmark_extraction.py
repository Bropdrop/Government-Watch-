#!/usr/bin/env python3
"""Compare two extraction profiles on retained sources, without network/model calls.

The selected cases are immutable. Outcomes are never overwritten. A missing or
failed source stays in coverage as unavailable, and a parser rejection stays a
rejection. Development can be tried in a separate output directory before the
execution freeze; evaluation requires the frozen code and selection hashes.
"""

from __future__ import annotations

import argparse
import contextlib
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
from unittest.mock import patch

from government_watch.acquisition import _read_bound, _verify_transport_record, acquire_pair, verify_bundle
from government_watch.benchmark import file_reference
from government_watch.contracts import ContractError, canonical_hash, read_json
from government_watch.parliament_http import FetchResult, ParliamentHTTPError, build_document_url, discover_document


ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "benchmarks/extraction-2026-12-02"
PROFILES = ("1.0", "1.1")
SPLITS = ("development_recovery", "post_freeze_evaluation")
EXPECTED_CASE_IDS = {
    "r01_c252", "r02_c224", "r03_c281", "e01_c226", "e02_c228",
    "e03_c244", "e04_c284", "e05_c295", "e06_c321",
}
BUNDLE_FILES = {"manifest.json", "pair.json"} | {
    f"{directory}/{side}.{extension}"
    for side in ("old", "new")
    for directory, extension in (("sources", "html"), ("sources", "xml"),
                                 ("text", "txt"), ("extraction", "json"))
}
REQUIRED_CODE = {
    "scripts/benchmark_extraction.py", "scripts/verify_extraction_benchmark.py",
    "scripts/fetch_extraction_sources.py", "pyproject.toml",
}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def same(left: object, right: object, message: str) -> None:
    require(canonical_hash(left) == canonical_hash(right), message)


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def write_new(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


def reference(path: str) -> dict[str, str]:
    return file_reference(CORPUS, path)


def checked(ref: dict[str, str]) -> Path:
    same(reference(ref["path"]), ref, "Retained extraction artifact hash changed")
    return CORPUS / ref["path"]


def selection() -> dict:
    value = read_json(CORPUS / "selection.json")
    require(value["schema_version"] == "1.0", "Unknown extraction selection schema")
    cases = value["cases"]
    require(isinstance(cases, list) and len(cases) == 9, "All nine selected pairs are required")
    same(sorted(case["case_id"] for case in cases), sorted(EXPECTED_CASE_IDS), "Selected pair IDs changed")
    require(all(case["split"] in SPLITS for case in cases), "Unknown extraction split")
    require(sum(case["split"] == SPLITS[0] for case in cases) == 3, "Development split must retain three pairs")
    require(sum(case["split"] == SPLITS[1] for case in cases) == 6, "Evaluation split must retain six pairs")
    return value


def code_hashes() -> dict[str, str]:
    paths = REQUIRED_CODE | {path.relative_to(ROOT).as_posix()
                             for path in (ROOT / "src/government_watch").glob("*.py")}
    return {path: digest(_read_bound(ROOT, path)) for path in sorted(paths)}


def execution(*, required: bool) -> dict:
    path = CORPUS / "execution.json"
    actual = code_hashes()
    if not path.exists():
        require(not required, "Evaluation requires an execution freeze before it can run")
        return {"frozen": False, "execution_commit": None, "freeze": None,
                "code_sha256": actual, "label": "exploratory development; not frozen evaluation"}
    frozen = read_json(path)
    require(re.fullmatch(r"[a-f0-9]{40}", frozen["execution_commit"]) is not None,
            "Execution freeze requires a full commit SHA")
    require(frozen["baseline_commit"] == selection()["baseline_commit"], "Execution baseline differs from selection")
    require(frozen["selection_sha256"] == reference("selection.json")["sha256"], "Selection changed after freeze")
    require(set(actual).issubset(frozen["code_sha256"]), "Execution freeze omits required production or runner code")
    for name, expected in frozen["code_sha256"].items():
        require(digest(_read_bound(ROOT, name)) == expected, "Code changed after extraction execution freeze")
    return {"frozen": True, "execution_commit": frozen["execution_commit"],
            "freeze": reference("execution.json"), "code_sha256": actual,
            "label": "frozen extraction profiles on retained source bytes"}


def source_folder(case: dict) -> Path:
    prefix = "development_sources" if case["split"] == SPLITS[0] else "evaluation_sources"
    return CORPUS / prefix / case["case_id"]


def load_sources(case: dict) -> tuple[dict, dict[tuple[str, str], FetchResult]]:
    """Check every retained source byte, including sources from failed downloads."""
    folder = source_folder(case)
    manifest_path = folder / "manifest.json"
    if not manifest_path.exists():
        return {"status": "missing", "manifest": None, "network_requests": 0,
                "errors": ["No source acquisition attempt was retained for this selected pair."]}, {}
    manifest = read_json(manifest_path)
    require(manifest["case_id"] == case["case_id"] and manifest["split"] == case["split"], "Source routing differs from selection")
    require(manifest["selection_sha256"] == reference("selection.json")["sha256"], "Sources are not bound to frozen selection")
    require(manifest["model_api_calls"] == 0, "Source acquisition must not claim model calls")
    require(set(manifest["sources"]) == {"old", "new"}, "Both source sides must remain visible")
    transport = {}
    errors = []
    available = []
    request_count = 0
    for side in ("old", "new"):
        record = manifest["sources"][side]
        require(record["status"] in {"downloaded", "failed"}, "Unknown source acquisition status")
        require(type(record["network_requests"]) is int and 0 <= record["network_requests"] <= 4,
                "Invalid source request count")
        request_count += record["network_requests"]
        documents = record["documents"]
        require(isinstance(documents, list) and len(documents) <= 2, "Unexpected source file inventory")
        kinds = [document["kind"] for document in documents]
        require(len(kinds) == len(set(kinds)) and set(kinds) <= {"html", "xml"}, "Duplicate or unsupported source kind")
        expected_html = build_document_url(case["parliament"], case["session"], case["bill_number"],
                                           case["language"], case[f"{side}_version"])
        discovered = None
        by_kind = {document["kind"]: document for document in documents}
        for kind in ("html", "xml"):
            if kind not in by_kind:
                continue
            row = by_kind[kind]
            require(row["file"] == f"sources/{side}.{kind}", "Unexpected retained source path")
            raw = _read_bound(folder, row["file"])
            require(type(row["bytes"]) is int and row["bytes"] == len(raw)
                    and row["sha256"] == digest(raw), "Retained source byte/hash mismatch")
            require(type(row["http_status"]) is int and row["http_status"] == 200, "Retained source HTTP status mismatch")
            if kind == "html":
                require(row["url"] == expected_html, "Retained HTML URL differs from selection")
                try:
                    discovered = discover_document(raw, expected_html)
                except ParliamentHTTPError:
                    require(record["status"] == "failed" and record["discovery"] is None,
                            "Successful source record no longer passes discovery")
                same(discovered, record["discovery"], "Retained HTML discovery changed")
            else:
                require(discovered is not None and row["url"] == discovered["xml_url"],
                        "Retained XML was not advertised by its selected HTML")
            _verify_transport_record({
                "file": row["file"], "url": row["url"], "content_type": row["content_type"],
                "retrieved_at_utc": row["retrieved_at_utc"], "sha256": row["sha256"],
                "status": row["http_status"], "bytes": row["bytes"],
            }, f"sources/{side}.{kind}", raw, expected_html if kind == "html" else discovered["xml_url"])
            inherited = row.get("inherited_from")
            if inherited is not None:
                require(case["prior_case_id"] is not None and side == "old", "Unexpected inherited evaluation source")
                allowed = f"benchmarks/pilot-2026-12-02/cases/{case['prior_case_id']}/attempt_sources/"
                require(inherited == allowed + ("01.html" if kind == "html" else "02.xml"), "Unexpected inheritance path")
                require(_read_bound(ROOT, inherited) == raw, "Inherited source differs from the prior failed attempt")
            key = (kind, row["url"])
            require(key not in transport, "Duplicate source URL/kind")
            transport[key] = FetchResult(row["url"], raw, row["content_type"], row["retrieved_at_utc"], row["sha256"], row["http_status"])
        if record["status"] == "downloaded":
            require(set(kinds) == {"html", "xml"} and record["error"] is None and discovered is not None,
                    "Downloaded source is incomplete")
        else:
            require(isinstance(record["error"], str) and record["error"].strip(), "Failed source needs its retained reason")
            errors.append({"side": side, "reason": record["error"]})
        available.append(record["status"] == "downloaded")
    expected_status = "downloaded" if all(available) else "incomplete"
    require(manifest["status"] == expected_status, "Source-pair status does not reconcile")
    require(request_count == manifest["network_requests"] and request_count <= 4, "Source request totals do not reconcile")
    return {"status": expected_status,
            "manifest": reference(manifest_path.relative_to(CORPUS).as_posix()),
            "network_requests": request_count, "errors": errors}, transport


class ReplayClient:
    def __init__(self, records: dict[tuple[str, str], FetchResult]):
        self.records = records
        self.calls: list[dict[str, str]] = []

    def fetch(self, url: str, *, kind: str) -> FetchResult:
        key = (kind, url)
        require(key in self.records, "Offline acquisition requested an unretained URL or kind")
        require(len(self.calls) < 4 and {"kind": kind, "url": url} not in self.calls,
                "Offline acquisition exceeded its one-pass source request budget")
        self.calls.append({"kind": kind, "url": url})
        return self.records[key]


def bundle_inventory(directory: Path) -> dict[str, dict[str, object]]:
    paths = {path.relative_to(directory).as_posix() for path in directory.rglob("*") if path.is_file()}
    same(sorted(paths), sorted(BUNDLE_FILES), "Unexpected bundle file inventory")
    return {name: {"sha256": digest(raw := _read_bound(directory, name)), "bytes": len(raw)}
            for name in sorted(paths)}


def bundle_metrics(directory: Path, checked_bundle: dict, profile: str) -> dict:
    documents = {}
    for side in ("old", "new"):
        extraction = read_json(directory / f"extraction/{side}.json")
        require(extraction["extraction"]["version"] == profile, "Extraction bundle mixes profiles")
        segments = extraction["segments"]
        documents[side] = {
            "unicode_codepoints": len(checked_bundle["pair"][side]["text"]),
            "source_text_codepoints": sum(len(segment["text"]) for segment in segments if not segment.get("generated", False)),
            "segments": len(segments),
            "generated_structure_segments": sum(segment.get("generated", False) is True for segment in segments),
            "source_sha256": extraction["extraction"]["source_sha256"],
            "canonical_text_sha256": extraction["extraction"]["text_sha256"],
        }
    return documents


def execute_case(case: dict, destination: Path, *, declaration: dict, recorded_at_utc: str | None = None) -> dict:
    require(not destination.exists(), "Results already exist; use a new output directory")
    observed = recorded_at_utc or datetime.now(timezone.utc).isoformat()
    timestamp = datetime.fromisoformat(observed.replace("Z", "+00:00"))
    require(timestamp.utcoffset() is not None and timestamp.utcoffset().total_seconds() == 0, "Observation time must be UTC")
    source, transport = load_sources(case)
    result = {"schema_version": "1.0", "kind": "retained_source_extraction_profile_comparison",
              "case_id": case["case_id"], "split": case["split"],
              "recorded_at_utc": observed, "selection": reference("selection.json"),
              "execution": declaration, "source_acquisition": source, "profiles": {},
              "network_calls_during_extraction": 0, "model_api_calls": 0,
              "timestamp_convention": "Bundle creation times are pinned to the recorded case start for reproducible replay."}

    class RecordedTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return timestamp.astimezone(tz) if tz is not None else timestamp.replace(tzinfo=None)

    for profile in PROFILES:
        outcome = {"status": "unavailable", "reason": None, "replay_requests": [],
                   "documents": None, "bundle": None}
        if source["status"] != "downloaded":
            outcome["reason"] = "Selected pair lacks two complete retained publication sources."
        else:
            client = ReplayClient(transport)
            bundle = destination / profile / "bundle"
            try:
                with patch("government_watch.acquisition.datetime", RecordedTime):
                    acquired = acquire_pair(
                        parliament=case["parliament"], session=case["session"], bill_number=case["bill_number"],
                        language=case["language"], old_version=case["old_version"], new_version=case["new_version"],
                        out=bundle, client=client, extraction_version=profile)
                verified = verify_bundle(bundle)
                same(acquired["pair"], verified["pair"], "Fresh bundle does not reconstruct")
                outcome.update(status="available", documents=bundle_metrics(bundle, verified, profile),
                               bundle={"directory": f"{profile}/bundle", "files": bundle_inventory(bundle),
                                       "manifest_sha256": canonical_hash(verified["manifest"]),
                                       "pair_sha256": canonical_hash(verified["pair"])})
            except (ContractError, ParliamentHTTPError) as exc:
                require(not bundle.exists(), "A rejected extraction left a completed bundle")
                outcome.update(status="rejected", reason=str(exc))
            outcome["replay_requests"] = client.calls
        result["profiles"][profile] = outcome
    write_new(destination / "outcome.json", result)
    return result


def run_phase(phase: str, output: Path) -> list[dict]:
    wanted = SPLITS[0] if phase == "development" else SPLITS[1]
    declaration = execution(required=phase == "evaluation")
    cases = [case for case in selection()["cases"] if case["split"] == wanted]
    require(all(not (output / case["case_id"]).exists() for case in cases), "Selected output already exists")
    results = []
    for case in cases:
        same(execution(required=phase == "evaluation"), declaration, "Extraction code changed during the run")
        result = execute_case(case, output / case["case_id"], declaration=declaration)
        results.append(result)
        print(json.dumps({"case_id": case["case_id"], "source_status": result["source_acquisition"]["status"],
                          "profiles": {name: {"status": value["status"], "reason": value["reason"]}
                                       for name, value in result["profiles"].items()}}), flush=True)
    same(execution(required=phase == "evaluation"), declaration, "Extraction code changed during the run")
    return results


def aggregate(run: dict) -> dict:
    chosen = selection()
    same(run["selection"], reference("selection.json"), "Run selection hash differs")
    same(run["execution"], reference("execution.json"), "Run execution freeze hash differs")
    require(run["baseline_commit"] == chosen["baseline_commit"], "Run baseline differs")
    frozen = read_json(checked(run["execution"]))
    require(run["execution_commit"] == frozen["execution_commit"], "Run code revision differs")
    same(run["profiles"], list(PROFILES), "Both extraction profiles must remain visible")
    same(sorted(run["outcomes"]), sorted(EXPECTED_CASE_IDS), "Run omitted a selected pair")
    results = []
    for case in chosen["cases"]:
        outcome = read_json(checked(run["outcomes"][case["case_id"]]))
        require(outcome["case_id"] == case["case_id"] and outcome["split"] == case["split"], "Outcome routing changed")
        same(outcome["selection"], run["selection"], "Outcome selection changed")
        require(outcome["execution"]["frozen"] is True
                and outcome["execution"]["execution_commit"] == run["execution_commit"], "Final outcome was not executed under the freeze")
        same(outcome["execution"]["freeze"], run["execution"], "Outcome freeze changed")
        same(sorted(outcome["profiles"]), sorted(PROFILES), "Outcome omitted a profile")
        require(all(value["status"] in {"available", "rejected", "unavailable"}
                    for value in outcome["profiles"].values()), "Unknown extraction outcome status")
        require(outcome["network_calls_during_extraction"] == outcome["model_api_calls"] == 0,
                "Extraction records must not claim network/model execution")
        results.append(outcome)
    splits = {}
    for split in SPLITS:
        subset = [item for item in results if item["split"] == split]
        splits[split] = {
            "selected_pairs": len(subset),
            "complete_source_pairs": sum(item["source_acquisition"]["status"] == "downloaded" for item in subset),
            "incomplete_source_pairs": sum(item["source_acquisition"]["status"] == "incomplete" for item in subset),
            "missing_source_attempts": sum(item["source_acquisition"]["status"] == "missing" for item in subset),
            "profiles": {profile: {
                "available_pairs": sum(item["profiles"][profile]["status"] == "available" for item in subset),
                "rejected_pairs": sum(item["profiles"][profile]["status"] == "rejected" for item in subset),
                "unavailable_pairs": sum(item["profiles"][profile]["status"] == "unavailable" for item in subset),
                "case_statuses": {item["case_id"]: item["profiles"][profile]["status"] for item in subset},
                "pair_coverage": {"numerator": sum(item["profiles"][profile]["status"] == "available" for item in subset),
                                  "denominator": len(subset), "unit": "selected source pairs with a reconstructed extraction"},
            } for profile in PROFILES},
        }
    return {"schema_version": "1.0", "run_id": chosen["run_id"],
            "kind": "extraction_coverage_followup", "run_sha256": canonical_hash(run),
            "selection": run["selection"], "execution": run["execution"],
            "baseline_commit": run["baseline_commit"], "execution_commit": run["execution_commit"],
            "selected_pair_count": len(results), "splits": splits, "case_results": results,
            "model_api_calls": 0, "semantic_accuracy_measured": False,
            "independent_human_review": False,
            "limitations": [
                "The sample is small and purposive; extraction coverage is not a representative generalization estimate.",
                "Development pairs were used to tune the parser; additional evaluation pairs are kept in a separate split.",
                "All rejections and unavailable pairs remain in the selected-case denominator.",
                "Profile 1.0 is the retained legacy extraction convention executed by the current frozen code, not a new live run of the old release.",
                "No legislative findings or semantic model responses were generated; extraction success is not legal accuracy.",
                "Hashes and offline reconstruction establish consistency, not publisher signatures, trusted retrieval times or reviewer identity.",
            ]}


def summarize() -> dict:
    declaration = execution(required=True)
    require(not (CORPUS / "run.json").exists() and not (CORPUS / "summary.json").exists(),
            "Final records already exist; preserve them")
    run = {"schema_version": "1.0", "kind": "retained_source_extraction_run",
           "baseline_commit": selection()["baseline_commit"], "execution_commit": declaration["execution_commit"],
           "selection": reference("selection.json"), "execution": reference("execution.json"),
           "profiles": list(PROFILES),
           "outcomes": {case["case_id"]: reference(f"results/{case['case_id']}/outcome.json")
                        for case in selection()["cases"]}}
    summary = aggregate(run)
    write_new(CORPUS / "run.json", run)
    write_new(CORPUS / "summary.json", summary)
    print(json.dumps(summary["splits"], indent=2))
    return summary


@contextlib.contextmanager
def no_network():
    with patch("socket.socket.connect", side_effect=RuntimeError("Network forbidden during offline extraction")), \
         patch("socket.create_connection", side_effect=RuntimeError("Network forbidden during offline extraction")), \
         patch("socket.getaddrinfo", side_effect=RuntimeError("Network forbidden during offline extraction")):
        yield


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=("development", "evaluation", "summarize"), required=True)
    parser.add_argument("--out", type=Path, default=CORPUS / "results",
                        help="New result directory for development/evaluation; final aggregation uses retained results")
    args = parser.parse_args()
    with no_network():
        if args.phase == "summarize":
            summarize()
        else:
            run_phase(args.phase, args.out)


if __name__ == "__main__":
    main()
