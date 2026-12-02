#!/usr/bin/env python3
"""Reconstruct the retained pilot. This script never generates model responses.

prepare-audits records only actual engine callback arguments, using a deliberately
unavailable auditor. That planning run is not scored or published as a report.
replay consumes first-attempt assistant responses and applies the ordinary gates.
Raw responses, sealed references, and annotations are never repaired or replaced.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path

from government_watch.acquisition import verify_bundle
from government_watch.cli import write_report
from government_watch.contracts import canonical_hash, read_json
from government_watch.engine import analyze_pair
from government_watch.evaluation import prepare_evaluation


ROOT = Path(__file__).resolve().parents[1]
PILOT = ROOT / "benchmarks/pilot-2026-12-02"
EXECUTION_COMMIT = "9be78c0f70b0f65a0a979370b1cd7b77578431d2"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def create(path: Path, value: object) -> None:
    """Existing identical artifacts are reusable; differing evidence is refused."""
    raw = (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")
    if path.exists():
        if path.read_bytes() != raw:
            raise RuntimeError(f"Refusing to replace a different artifact: {path.relative_to(ROOT)}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)


def items(selected: list[str]):
    for item in read_json(PILOT / "input_map.json"):
        if item["input"]:
            input_id = Path(item["input"]).stem
            if not selected or input_id in selected:
                yield input_id, item


def prepare_audits(selected: list[str]) -> None:
    for input_id, item in items(selected):
        pair = read_json(PILOT / item["input"])
        response_path = PILOT / f"responses/analyst/{input_id}.json"
        scheduled = []
        calls = {"analyst": 0, "auditor": 0}

        def analyst(_pair, limit):
            calls["analyst"] += 1
            assert limit == 20 and _pair == pair
            return read_json(response_path)

        def capture(_pair, finding):
            calls["auditor"] += 1
            index = len(scheduled) + 1
            relative = f"audit_inputs/{input_id}/{index:03d}.json"
            create(PILOT / relative, {"pair": _pair, "finding": finding})
            scheduled.append({
                "index": index, "finding_id": finding["finding_id"],
                "finding_sha256": canonical_hash(finding), "input": relative,
                "response": f"responses/auditor/{input_id}/{index:03d}.json",
            })
            raise RuntimeError("Planning only: no semantic auditor was invoked")

        planning = analyze_pair(pair, analyst, capture)
        record = {
            "kind": "audit_call_plan_not_a_semantic_result", "input_id": input_id,
            "pair_sha256": canonical_hash(pair), "execution_commit": EXECUTION_COMMIT,
            "analyst_response_sha256": digest(response_path) if response_path.exists() else None,
            "scheduled": scheduled,
            "deterministic_rejections": [
                {"finding_id": r["finding_id"], "reasons": r["deterministic"]["reasons"]}
                for r in planning["reviews"] if not r["deterministic"]["pass"]
            ],
            "planning_errors": planning["errors"],
            "planning_callback_counts": calls,
            "semantic_auditor_calls_in_planning": 0,
        }
        create(PILOT / f"audit_plans/{input_id}.json", record)
        print(f"{input_id}: {len(scheduled)} audit responses needed; "
              f"{len(record['deterministic_rejections'])} deterministic rejections")


def replay(selected: list[str], destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    for input_id, item in items(selected):
        output = destination / input_id
        if output.exists():
            raise RuntimeError("Use a new output directory; retained reports are not overwritten")
        pair = read_json(PILOT / item["input"])
        plan = read_json(PILOT / f"audit_plans/{input_id}.json")
        if plan["pair_sha256"] != canonical_hash(pair):
            raise RuntimeError("Pair changed after audit planning")
        response_path = PILOT / f"responses/analyst/{input_id}.json"
        if plan["analyst_response_sha256"] is not None and digest(response_path) != plan["analyst_response_sha256"]:
            raise RuntimeError("Analyst response changed after audit planning")
        scheduled = {entry["finding_id"]: entry for entry in plan["scheduled"]}
        calls = {"analyst": 0, "auditor": 0}
        consumed = []

        def analyst(_pair, limit):
            calls["analyst"] += 1
            assert limit == 20 and _pair == pair
            return read_json(response_path)

        def auditor(_pair, finding):
            calls["auditor"] += 1
            entry = scheduled[finding["finding_id"]]
            if canonical_hash(finding) != entry["finding_sha256"]:
                raise RuntimeError("Finding changed after audit planning")
            payload = read_json(PILOT / entry["input"])
            if payload != {"pair": _pair, "finding": finding}:
                raise RuntimeError("Auditor input does not match callback")
            path = PILOT / entry["response"]
            consumed.append({"path": entry["response"], "sha256": digest(path)})
            return read_json(path)

        report = analyze_pair(pair, analyst, auditor)
        report["provenance"] = {
            **report["provenance"],
            "method": "Fresh assistant-context responses, reconstructed through supplied-review callbacks",
            "execution_kind": "assistant_mediated", "execution_commit": EXECUTION_COMMIT,
            "model_label": "ChatGPT delegated assistant contexts (exact model snapshot not authenticated)",
            "model_identity_authenticated": False, "model_api_calls": 0,
            "native_api_structured_decoding_exercised": False,
            "prompt_sha256": {name: digest(PILOT / f"prompts/{name}-instructions.txt") for name in ("analyst", "auditor")},
            "schema_sha256": {name: digest(PILOT / f"prompts/{name}.schema.json") for name in ("analyst", "auditor")},
            "analyst_response_sha256": digest(response_path) if response_path.exists() else None,
            "auditor_responses": consumed, "callback_counts": calls,
            "reference_seal_sha256": digest(PILOT / "reference-seal.json"),
            "context_separation": "Fresh contexts were instructed to read only assigned instructions, schema, and input; not an OS access boundary",
        }
        bundle = PILOT / "cases" / item["case_id"] / "bundle"
        if bundle.exists():
            verified = verify_bundle(bundle)
            if verified["pair"] != pair:
                raise RuntimeError("Retained source bundle differs from supplied pair")
            report["provenance"]["source_acquisition"] = verified["acquisition"]
        write_report(report, output)
        create(output / "execution.json", {"input_id": input_id, "case_id": item["case_id"], "callback_counts": calls})
        if item["expected_gate"] == "analyze":
            template = prepare_evaluation(report)
            template["inventory"] = copy.deepcopy(read_json(PILOT / f"reference_final/{input_id}.json")["inventory"])
            create(output / "annotation-template.json", template)
        print(f"{input_id}: {report['outcome']}; {report['counts']}; callbacks {calls}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("prepare-audits", "replay"))
    parser.add_argument("--inputs", nargs="*", default=[])
    parser.add_argument("--out", type=Path, default=PILOT / "reports")
    args = parser.parse_args()
    if args.stage == "prepare-audits":
        prepare_audits(args.inputs)
    else:
        replay(args.inputs, args.out)


if __name__ == "__main__":
    main()
