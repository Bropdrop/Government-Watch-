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
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from unittest.mock import patch

from government_watch.acquisition import _read_bound, _verify_transport_record, acquire_pair, verify_bundle
from government_watch.benchmark import file_reference
from government_watch.contracts import ContractError, canonical_hash, read_json
from government_watch.parliament_http import FetchResult, ParliamentHTTPError, build_document_url, discover_document


ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "benchmarks/extraction-1.3-2026-12-02"
PROFILES = ("1.2", "1.3")
SPLITS = ("development_recovery", "post_freeze_evaluation")
EXPECTED_CASE_IDS = {
    "r01_c241", "r02_c291", "r03_c320", "e01_c219", "e02_c223",
    "e03_c242", "e04_c277", "e05_c282", "e06_c323",
}
BUNDLE_FILES = {"manifest.json", "pair.json"} | {
    f"{directory}/{side}.{extension}"
    for side in ("old", "new")
    for directory, extension in (("sources", "html"), ("sources", "xml"),
                                 ("text", "txt"), ("extraction", "json"))
}
REQUIRED_CODE = {
    "scripts/benchmark_extraction_v13.py", "scripts/verify_extraction_v13.py",
    "scripts/fetch_extraction_v13_sources.py", "scripts/verify_historical_extraction.py", "scripts/verify_preserved_extraction.py", "pyproject.toml",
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
    # Schemas affect acceptance just as Python does; prompts and packaged input
    # resources also belong to the checked runtime, not an unbound side channel.
    package = ROOT / "src/government_watch"
    # Bind the imported package location as well as files on disk. Otherwise an
    # unrelated installed package could execute while this tree's bytes are
    # recorded. This is an import-consistency check, not interpreter attestation.
    for name, module in tuple(sys.modules.items()):
        if name != "government_watch" and not name.startswith("government_watch."):
            continue
        origin = getattr(module, "__file__", None)
        require(isinstance(origin, str), "Runtime module lacks a bound source origin")
        base = ROOT / "src" / name.replace(".", "/")
        allowed = {base.with_suffix(".py").resolve(), (base / "__init__.py").resolve()}
        require(Path(origin).resolve() in allowed, "Runtime import origin differs from the protected source tree")
    paths = REQUIRED_CODE | {path.relative_to(ROOT).as_posix()
                             for path in package.rglob("*")
                             if path.is_file() and path.suffix in {".py", ".json", ".md"}
                             and "__pycache__" not in path.parts}
    return {path: digest(_read_bound(ROOT, path)) for path in sorted(paths)}


def utc_time(value: object) -> datetime:
    require(isinstance(value, str), "A recorded UTC timestamp is required")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise RuntimeError("A recorded UTC timestamp is invalid") from None
    require(parsed.utcoffset() is not None and parsed.utcoffset().total_seconds() == 0,
            "Recorded timestamps must use UTC")
    return parsed


def git_bytes(*args: str) -> bytes:
    require((ROOT / ".git").exists(), "Verification requires this project's local Git metadata")
    # Revision claims refer to the actual stored object, not a replace-ref view
    # or a repository selected by inherited process configuration.
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1", GIT_CONFIG_NOSYSTEM="1",
               GIT_CONFIG_GLOBAL=os.devnull, GIT_CEILING_DIRECTORIES=str(ROOT.parent))
    result = subprocess.run(["git", "--no-replace-objects", "--work-tree=" + str(ROOT),
                             "-c", "core.fsmonitor=false", *args], cwd=ROOT, env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, timeout=60)
    require(result.returncode == 0,
            "Frozen execution verification needs complete local Git history and matching revisions")
    return result.stdout


@lru_cache(maxsize=4)
def revision_hashes(commit: str, paths: tuple[str, ...]) -> dict[str, str]:
    require(re.fullmatch(r"[a-f0-9]{40}", commit) is not None, "A complete Git revision is required")
    git_bytes("cat-file", "-e", commit + "^{commit}")
    return {name: digest(git_bytes("show", commit + ":" + name)) for name in paths}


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
    require(set(actual) == set(frozen["code_sha256"]), "Execution freeze must bind the exact protected code inventory")
    for name, expected in frozen["code_sha256"].items():
        require(digest(_read_bound(ROOT, name)) == expected, "Code changed after extraction execution freeze")
    same(revision_hashes(frozen["execution_commit"], tuple(sorted(actual))), frozen["code_sha256"],
         "Protected files do not match the claimed execution revision")
    require(re.fullmatch(r"[a-f0-9]{40}", frozen["selection_commit"]) is not None,
            "Selection must identify a complete Git revision")
    selection_name = (CORPUS / "selection.json").relative_to(ROOT).as_posix()
    require(digest(git_bytes("show", frozen["selection_commit"] + ":" + selection_name))
            == frozen["selection_sha256"], "Selection differs from its committed revision")
    git_bytes("merge-base", "--is-ancestor", frozen["selection_commit"], frozen["execution_commit"])
    commit_epoch = int(git_bytes("show", "-s", "--format=%ct", frozen["execution_commit"]).strip())
    require(utc_time(frozen["frozen_at_utc"]).timestamp() >= commit_epoch,
            "Recorded freeze predates its execution revision")
    return {"frozen": True, "execution_commit": frozen["execution_commit"],
            "freeze": reference("execution.json"), "code_sha256": actual,
            "label": "frozen extraction profiles on retained source bytes"}


def committed_freeze() -> dict:
    """Require the current freeze bytes to exist in Git before source retrieval."""
    declaration = execution(required=True)
    relative = (CORPUS / "execution.json").relative_to(ROOT).as_posix()
    freeze_commit = git_bytes("log", "-1", "--format=%H", "--", relative).decode().strip()
    require(re.fullmatch(r"[a-f0-9]{40}", freeze_commit) is not None,
            "Evaluation requires the freeze record to be committed before retrieval")
    require(digest(git_bytes("show", freeze_commit + ":" + relative)) == declaration["freeze"]["sha256"],
            "Freeze record changed after its committed checkpoint")
    git_bytes("merge-base", "--is-ancestor", declaration["execution_commit"], freeze_commit)
    epoch = int(git_bytes("show", "-s", "--format=%ct", freeze_commit).strip())
    frozen = read_json(CORPUS / "execution.json")
    require(epoch >= int(utc_time(frozen["frozen_at_utc"]).timestamp()),
            "Freeze checkpoint commit predates the recorded freeze")
    return {"commit": freeze_commit, "record_sha256": declaration["freeze"]["sha256"],
            "committed_at_utc": datetime.fromtimestamp(epoch, timezone.utc).isoformat()}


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
    if case["split"] == SPLITS[1]:
        same(manifest["freeze_record"], committed_freeze(), "Evaluation source freeze checkpoint differs")
    require(set(manifest["sources"]) == {"old", "new"}, "Both source sides must remain visible")
    transport = {}
    errors = []
    available = []
    request_count = 0
    attempt_starts = []
    attempt_finishes = []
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
        if case["split"] == SPLITS[1]:
            # Failed requests need chronology too; an empty transport inventory
            # cannot establish that a request happened after the committed freeze.
            start = utc_time(record.get("attempt_started_at_utc"))
            finish = utc_time(record.get("attempt_finished_at_utc"))
            frozen_at = utc_time(read_json(CORPUS / "execution.json")["frozen_at_utc"])
            require(start >= frozen_at
                    and start >= utc_time(manifest["freeze_record"]["committed_at_utc"])
                    and finish >= start, "Evaluation request attempt predates freeze or has reversed times")
            attempt_starts.append(start)
            attempt_finishes.append(finish)
            require(1 <= record["network_requests"] <= 2
                    and record["network_requests"] >= len(documents),
                    "Fresh source request count does not account for retained documents")
            if record["status"] == "downloaded":
                require(record["network_requests"] == 2, "A downloaded publication requires two fresh requests")
            else:
                require(len(documents) <= 1, "A failed attempt cannot claim two complete source documents")
        else:
            require(record["network_requests"] == 0, "Development source reuse must not claim fresh requests")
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
            if case["split"] == SPLITS[1]:
                frozen = read_json(CORPUS / "execution.json")
                require(utc_time(row["retrieved_at_utc"]) >= utc_time(frozen["frozen_at_utc"])
                        and utc_time(row["retrieved_at_utc"]) >= utc_time(manifest["freeze_record"]["committed_at_utc"]),
                        "Recorded evaluation retrieval predates the committed execution freeze")
                require(start <= utc_time(row["retrieved_at_utc"]) <= finish,
                        "Source retrieval is outside its recorded request attempt")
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
            if case["split"] == SPLITS[0]:
                require(case["prior_case_id"] is not None and inherited is not None,
                        "Development sources must preserve their prior acquisition provenance")
                allowed = f"benchmarks/extraction-1.2-2026-12-02/evaluation_sources/{case['prior_case_id']}/"
                require(inherited == allowed + f"sources/{side}.{kind}", "Unexpected inheritance path")
                require(_read_bound(ROOT, inherited) == raw, "Inherited source differs from the prior failed attempt")
                inherited_manifest = row["inherited_manifest"]
                require(inherited_manifest["path"] == allowed + "manifest.json", "Unexpected inherited manifest path")
                prior_raw = _read_bound(ROOT, inherited_manifest["path"])
                require(digest(prior_raw) == inherited_manifest["sha256"], "Inherited acquisition manifest changed")
                prior = read_json(ROOT / inherited_manifest["path"])
                records = [item for item in prior["sources"][side]["documents"] if item["kind"] == kind]
                require(len(records) == 1 and prior["sources"][side]["status"] == "downloaded",
                        "Prior source acquisition was not complete")
                for field in ("url", "content_type", "retrieved_at_utc", "http_status", "sha256", "bytes"):
                    require(row[field] == records[0][field], "Inherited retrieval metadata changed")
            else:
                require(inherited is None and "inherited_manifest" not in row,
                        "Additional evaluation sources cannot be inherited")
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
    if attempt_starts:
        require(attempt_finishes[0] <= attempt_starts[1], "Selected publication requests must retain sequential timing")
    return {"status": expected_status,
            "manifest": reference(manifest_path.relative_to(CORPUS).as_posix()),
            "network_requests": request_count, "errors": errors,
            "attempt_started_at_utc": min(attempt_starts).isoformat() if attempt_starts else None,
            "attempt_finished_at_utc": max(attempt_finishes).isoformat() if attempt_finishes else None}, transport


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
    if case["split"] == SPLITS[1]:
        require(all(timestamp >= utc_time(record.retrieved_at_utc) for record in transport.values()),
                "Recorded evaluation execution predates source retrieval")
        freeze = committed_freeze()
        frozen_at = utc_time(read_json(CORPUS / "execution.json")["frozen_at_utc"])
        require(timestamp >= frozen_at and timestamp >= utc_time(freeze["committed_at_utc"]),
                "Recorded evaluation execution predates the committed freeze")
        if source.get("attempt_finished_at_utc") is not None:
            require(timestamp >= utc_time(source["attempt_finished_at_utc"]),
                    "Recorded evaluation execution predates a completed source attempt")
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
                "Profile 1.2 is the retained legacy extraction convention executed by the current frozen code, not a new live run of the old release.",
                "No legislative findings or semantic model responses were generated; extraction success is not legal accuracy.",
                "Hashes and offline reconstruction establish consistency, not publisher signatures, trusted retrieval times or reviewer identity.",
                "Git bindings and UTC comparisons check committed bytes and recorded ordering; they do not authenticate the clocks or actual retrieval events.",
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
    with patch("socket.socket.connect_ex", side_effect=RuntimeError("Network forbidden during offline extraction")), \
         patch("socket.socket.connect", side_effect=RuntimeError("Network forbidden during offline extraction")), \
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
