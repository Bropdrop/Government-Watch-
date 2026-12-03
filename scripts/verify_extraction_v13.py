#!/usr/bin/env python3
"""Replay the immutable extraction follow-up offline; do not rerun models or fetch.

Original raw hashes are checked before reconstruction. Bundle creation times
are replayed from the recorded case time, not normalized away. Only a top-level
package tool_version and its directly derived manifest hashes can differ during
bundle comparison; code/selection freeze checks remain explicit and strict.
The final gate includes frozen package metadata: a later release must verify
this historical run from its frozen revision or record a separate new execution,
not rewrite these outcomes to make changed code appear to have produced them.
"""

from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path
import tempfile

from government_watch.acquisition import verify_bundle
from government_watch.contracts import canonical_hash, read_json

import benchmark_extraction_v13 as runner


def check_bundle_record(directory: Path, record: dict, profile: str) -> None:
    runner.same(runner.bundle_inventory(directory), record["files"], "Recorded bundle file hashes changed")
    checked = verify_bundle(directory)
    runner.require(canonical_hash(checked["manifest"]) == record["manifest_sha256"], "Recorded bundle manifest hash changed")
    runner.require(canonical_hash(checked["pair"]) == record["pair_sha256"], "Recorded bundle pair hash changed")
    runner.require({checked["manifest"]["sources"][side]["extraction_metadata"]["version"]
                    for side in ("old", "new")} == {profile}, "Recorded bundle mixes extraction profiles")


def compare_case(original: dict, regenerated: dict, retained: Path, replayed: Path) -> int:
    before, after = copy.deepcopy(original), copy.deepcopy(regenerated)
    bundles = 0
    for profile in runner.PROFILES:
        old = before["profiles"][profile]
        new = after["profiles"][profile]
        runner.require(old["status"] == new["status"], "Extraction success/rejection changed")
        if old["status"] != "available":
            runner.require(old["bundle"] is None and new["bundle"] is None,
                           "Rejected or unavailable case must not retain a successful bundle")
            runner.require(not (retained / profile / "bundle").exists(),
                           "Rejected or unavailable case has an unrecorded bundle")
            continue
        runner.require(old["bundle"]["directory"] == new["bundle"]["directory"] == f"{profile}/bundle",
                       "Bundle directory differs from profile")
        old_directory = retained / old["bundle"]["directory"]
        new_directory = replayed / new["bundle"]["directory"]
        check_bundle_record(old_directory, old["bundle"], profile)
        check_bundle_record(new_directory, new["bundle"], profile)
        for path in sorted(runner.BUNDLE_FILES):
            old_bytes = runner._read_bound(old_directory, path)
            new_bytes = runner._read_bound(new_directory, path)
            if path == "manifest.json":
                old_manifest = read_json(old_directory / path)
                new_manifest = read_json(new_directory / path)
                runner.require(isinstance(old_manifest["tool_version"], str)
                               and isinstance(new_manifest["tool_version"], str), "Bundle tool version is missing")
                old_manifest.pop("tool_version")
                new_manifest.pop("tool_version")
                runner.same(old_manifest, new_manifest, "Bundle manifest fields changed during replay")
            else:
                runner.require(old_bytes == new_bytes, "Source bytes, canonical text or extraction metadata changed")
        # Any version difference is permitted only after every immutable retained
        # file hash and all remaining manifest fields have been checked above.
        old["bundle"].pop("manifest_sha256")
        new["bundle"].pop("manifest_sha256")
        old["bundle"]["files"].pop("manifest.json")
        new["bundle"]["files"].pop("manifest.json")
        bundles += 1
    runner.same(before, after, "Replayed extraction outcome changed")
    return bundles


def verify() -> dict[str, int]:
    runner.execution(required=True)
    selected = runner.selection()
    run = read_json(runner.CORPUS / "run.json")
    computed = runner.aggregate(run)
    runner.same(computed, read_json(runner.CORPUS / "summary.json"), "Retained extraction summary is stale")
    cases = {item["case_id"]: item for item in selected["cases"]}
    runner.same(sorted(cases), sorted(runner.EXPECTED_CASE_IDS), "All nine selected cases must remain in verification")
    bundles = 0
    source_files = 0
    replayed_profiles = 0
    with tempfile.TemporaryDirectory(prefix="government-watch-extraction-") as temporary:
        destination = Path(temporary)
        for case_id, case in cases.items():
            original_path = runner.checked(run["outcomes"][case_id])
            original = read_json(original_path)
            source, transport = runner.load_sources(case)
            source_files += len(transport)
            runner.same(source, original["source_acquisition"], "Source acquisition record changed")
            runner.same(original["execution"], runner.execution(required=True),
                        "Outcome was not generated under the frozen source revision")
            regenerated = runner.execute_case(case, destination / case_id,
                                              declaration=original["execution"],
                                              recorded_at_utc=original["recorded_at_utc"])
            bundles += compare_case(original, regenerated, original_path.parent, destination / case_id)
            replayed_profiles += len(runner.PROFILES)
    runner.execution(required=True)
    return {"selected_pairs": len(cases), "profile_outcomes_replayed": replayed_profiles,
            "retained_source_files_checked": source_files, "successful_bundles_reconstructed": bundles,
            "network_calls": 0, "model_api_calls": 0}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    with runner.no_network():
        result = verify()
    print("Extraction benchmark reconstruction passed: " + json.dumps(result, sort_keys=True))
    print("Coverage and evidence consistency only; no semantic model accuracy or publisher authentication claim.")


if __name__ == "__main__":
    main()
