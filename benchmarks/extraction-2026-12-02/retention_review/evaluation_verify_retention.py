#!/usr/bin/env python3
"""Read-only independent replay of evaluation source retention observations.

This checks retained output against the separately sealed source inventory. It
does not import or invoke Government Watch extraction or acquisition code.
"""

from __future__ import annotations

import argparse
from collections import Counter
import contextlib
from datetime import datetime, timezone
import json
from pathlib import Path
from unittest.mock import patch

from evaluation_build_source_inventory import CASE_IDS, CORPUS, HERE, build_cases, read_regular, sha


INVENTORY_SHA256 = "d099fff14dd12aced0123f34772d581cf48b9de32bd47323a3bc3a3fc7506d1a"
INVENTORY_SEAL_COMMIT = "b7458feb1639066bc7ff4d1ac1816686d1a16d36"
SOURCE_KINDS = {"LongTitle": "long_title", "TitleText": "heading", "MarginalNote": "marginal_note",
                "Label": "label", "Text": "text"}
METADATA_NAMES = {"BillNumber", "Parliament", "ShortTitle", "RunningHead", "BillHistory",
                  "BillSponsor", "BillRefNumber", "Chapter"}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def load(path: Path):
    return json.loads(read_regular(path))


def reference(path: Path) -> dict:
    raw = read_regular(path)
    return {"file": path.relative_to(CORPUS).as_posix(), "sha256": sha(raw), "bytes": len(raw)}


def below(path: str, ancestor: str) -> bool:
    return path == ancestor or path.startswith(ancestor + "/")


def review_document(case: dict, side: str, directory: Path, outcome: dict) -> dict:
    source = case["sources"][side]
    xml = source["xml"]
    nodes = xml["nodes"]
    by_path = {node["path"]: node for node in nodes}
    extraction_path = directory / f"extraction/{side}.json"
    extraction = load(extraction_path)
    metadata = extraction["extraction"]
    segments = extraction["segments"]
    text_path = directory / f"text/{side}.txt"
    text_raw = read_regular(text_path)
    text = text_raw.decode("utf-8")
    pair = load(directory / "pair.json")
    manifest = load(directory / "manifest.json")

    def logical(path):
        return "".join(slot["text"] if "text" in slot else logical(slot["child"])
                       for slot in by_path[path]["content"])

    def ancestry(path):
        result = []
        while path is not None:
            result.append(path)
            path = by_path[path]["parent"]
        return list(reversed(result))

    require(metadata["version"] == "1.1" and metadata["scope"] == "full_bill", "Unexpected extraction scope/profile")
    require(metadata["source_sha256"] == xml["sha256"], "Extraction source hash differs from sealed inventory")
    require(metadata["text_sha256"] == sha(text_raw), "Canonical text hash mismatch")
    require(pair[side]["text"] == text, "Pair text differs from retained canonical text")
    require(manifest["sources"][side]["extraction_metadata"] == metadata, "Manifest extraction metadata differs")
    for record in source["documents"]:
        kind = record["kind"]
        copied = directory / f"sources/{side}.{kind}"
        require(sha(read_regular(copied)) == record["sha256"], "Bundle source differs from inventoried source")
        bound = manifest["sources"][side][kind]
        for field in ("sha256", "bytes", "url", "retrieved_at_utc", "content_type"):
            require(bound[field] == record[field], "Manifest source binding differs from source inventory")
        require(bound["status"] == record["http_status"], "Manifest source status differs")
    for relative, expected in outcome["profiles"]["1.1"]["bundle"]["files"].items():
        raw = read_regular(directory / relative)
        require(sha(raw) == expected["sha256"] and len(raw) == expected["bytes"], "Outcome bundle file binding differs")

    # The independently observed source scope is title, all Introduction
    # sections and all Body sections. No parser-provided omission grants an
    # exemption for legislative content.
    expected_omissions = [node["path"] for node in nodes
                          if node["parent"] == "/Bill/Identification[1]" and node["name"] != "LongTitle"]
    require(all(by_path[path]["name"] in METADATA_NAMES for path in expected_omissions), "Unreviewed metadata omission")
    observed_omissions = metadata["omitted_sections"]
    require([item["path"] for item in observed_omissions] == expected_omissions, "Omission inventory differs from source-first scope")
    omission_records = []
    for item in observed_omissions:
        path = item["path"]
        count = sum(below(node["path"], path) for node in nodes)
        require(item["element_count"] == count and item["reason"].strip(), "Omission record does not account for its subtree")
        omission_records.append({"path": path, "elements": count, "decoded_characters": len(logical(path))})

    def omitted(path):
        return any(below(path, root) for root in expected_omissions)

    expected_source = [node for node in nodes if node["name"] in SOURCE_KINDS and not omitted(node["path"])]
    # None of the four successfully extracted evaluation documents contains an
    # empty legislative text placeholder. Such a new case needs its own review.
    require(all(logical(node["path"]).strip() for node in expected_source), "Empty source block needs separate review")
    source_segments = [segment for segment in segments if not segment.get("generated", False)]
    require([segment["path"] for segment in source_segments] == [node["path"] for node in expected_source],
            "Missing, duplicated, invented or reordered source blocks")
    source_paths = [node["path"] for node in expected_source]
    require(len(source_paths) == len(set(source_paths)), "Duplicated expected source path")
    require(all(not below(a, b) for a in source_paths for b in source_paths if a != b),
            "Overlapping source blocks would double-count wording")
    for segment, node in zip(source_segments, expected_source):
        require(segment["text"] == logical(node["path"]), "Logical XML wording changed")
        require(segment["kind"] == SOURCE_KINDS[node["name"]], "Source role mislabeled")
        require(segment.get("generated") in (None, False) and "structure_role" not in segment,
                "Original wording mislabeled as generated context")
        require("[[Government Watch XML:" not in segment["text"], "Generated marker prefix appears in source wording")

    # Account for every direct character-data slot without relying on the
    # renderer's success flag or its claimed list of included sections.
    retained_slots = omitted_slots = formatting_slots = 0
    retained_characters = omitted_characters = formatting_characters = 0
    for node in nodes:
        for slot in node["content"]:
            if "text" not in slot:
                continue
            value = slot["text"]
            owners = [root for root in source_paths if below(node["path"], root)]
            if owners:
                require(len(owners) == 1 and not omitted(node["path"]), "Source slot has multiple or contradictory owners")
                retained_slots += 1
                retained_characters += len(value)
            elif omitted(node["path"]):
                omitted_slots += 1
                omitted_characters += len(value)
            else:
                require(not value.strip(), "Unaccounted substantive source text")
                formatting_slots += 1
                formatting_characters += len(value)
    require(retained_characters == sum(len(segment["text"]) for segment in source_segments),
            "Retained character accounting differs")
    require(retained_characters + omitted_characters + formatting_characters == xml["statistics"]["decoded_characters"],
            "Whole-source character accounting does not reconcile")

    # Required block context is derived from each source node's actual parent
    # chain, including source-role leaves, rather than from a copied grammar.
    required_blocks = {ancestor for path in source_paths for ancestor in ancestry(path)}
    expected_headings = {node["path"]: node["attributes"]["level"] for node in nodes
                         if node["name"] == "Heading" and node["path"] in required_blocks}
    stack = []
    begin_paths = []
    end_paths = []
    heading_paths = []
    cursor = 0
    for segment in segments:
        require(type(segment["start"]) is int and type(segment["end"]) is int,
                "Segment offsets must be integers")
        require(segment["start"] == cursor and segment["end"] == cursor + len(segment["text"]),
                "Segment offsets differ from canonical sequence")
        require(text[segment["start"]:segment["end"]] == segment["text"], "Segment offset slice differs")
        cursor = segment["end"] + 2
        if segment.get("generated", False):
            require(segment["generated"] is True and segment["kind"] == "structure", "Generated/source attribution differs")
            path = segment["source_xml_path"]
            role = segment["structure_role"]
            require(path in required_blocks and path in by_path, "Generated marker references unrendered or nonexistent source context")
            node = by_path[path]
            require(segment["path"] == path + "/@structure[" + role + "]", "Generated segment path differs")
            if role in {"begin", "end"}:
                expected_text = "[[Government Watch XML: " + role + " " + node["name"] + "]]"
                require(segment["text"] == expected_text, "Generated role name differs from XML")
                if role == "begin":
                    require(stack == ancestry(path)[:-1], "Rendered XML parentage differs from source")
                    stack.append(path)
                    begin_paths.append(path)
                else:
                    require(stack == ancestry(path), "Generated end marker is misnested")
                    stack.pop()
                    end_paths.append(path)
            elif role == "heading_level":
                require(path in expected_headings and stack == ancestry(path), "Heading context differs")
                require(segment["text"] == "[[Government Watch XML: Heading level=" + expected_headings[path] + "]]",
                        "Heading level differs from source attribute")
                heading_paths.append(path)
            else:
                raise ValueError("Unreviewed generated marker role")
        else:
            require(stack == ancestry(segment["path"]), "Source block lacks complete visible ancestry")
    require(not stack, "Unclosed generated context")
    require(set(begin_paths) == required_blocks and len(begin_paths) == len(required_blocks), "Missing or repeated begin markers")
    require(set(end_paths) == required_blocks and len(end_paths) == len(required_blocks), "Missing or repeated end markers")
    require(set(heading_paths) == set(expected_headings) and len(heading_paths) == len(expected_headings),
            "Missing or repeated heading levels")
    require(text == "\n\n".join(segment["text"] for segment in segments) + "\n", "Unattributed canonical text")
    require(metadata["counts"]["elements"] == len(nodes), "Source element count differs")
    require(metadata["counts"]["source_text_chars"] == xml["statistics"]["decoded_characters"], "Source character count differs")
    require(metadata["counts"]["generated_structure_segments"] == len(segments) - len(source_segments), "Generated segment count differs")
    require(metadata["counts"]["canonical_text_chars"] == len(text), "Canonical character count differs")
    require(metadata["counts"]["segments"] == len(segments), "Segment count differs")

    return {"side": side, "retention_pass": True, "source_xml_sha256": xml["sha256"],
            "source_inventory_nodes": len(nodes), "extraction": reference(extraction_path),
            "canonical_text": reference(text_path), "source_segments": len(source_segments),
            "source_characters": retained_characters,
            "generated_structure_segments": len(segments) - len(source_segments),
            "rendered_block_nodes": len(required_blocks), "heading_levels": len(expected_headings),
            "source_text_slots": {"retained": retained_slots, "metadata_omitted": omitted_slots,
                                  "formatting_omitted": formatting_slots},
            "source_character_accounting": {"retained": retained_characters, "metadata_omitted": omitted_characters,
                                            "formatting_omitted": formatting_characters},
            "omissions": omission_records,
            "checks": {"exact_logical_wording": True, "whole_source_coverage": True,
                       "no_duplicate_source_blocks": True, "source_order": True,
                       "source_roles": True, "complete_rendered_ancestry": True,
                       "heading_levels": True, "generated_context_attribution": True,
                       "offsets_and_canonical_hash": True, "manifest_and_outcome_bindings": True}}


def measurements() -> dict:
    inventory_path = HERE / "evaluation-source-inventory.json"
    inventory_raw = read_regular(inventory_path)
    require(sha(inventory_raw) == INVENTORY_SHA256, "Source-first inventory seal changed")
    inventory = json.loads(inventory_raw)
    require(inventory["output_access_at_sealing"] is False, "Source inventory access declaration changed")
    require(inventory["builder_sha256"] == sha(read_regular(HERE / "evaluation_build_source_inventory.py")),
            "Source inventory builder changed after sealing")
    require(inventory["cases"] == build_cases(), "Sealed inventory differs from raw source replay")
    execution_path = CORPUS / "execution.json"
    execution = load(execution_path)
    result_cases = []
    for case in inventory["cases"]:
        case_id = case["selection"]["case_id"]
        outcome_path = CORPUS / "results" / case_id / "outcome.json"
        outcome = load(outcome_path)
        require(outcome["case_id"] == case_id and outcome["split"] == "post_freeze_evaluation", "Outcome routing differs")
        require(outcome["execution"]["execution_commit"] == execution["execution_commit"], "Outcome execution revision differs")
        require(outcome["execution"]["freeze"]["sha256"] == sha(read_regular(execution_path)), "Outcome freeze binding differs")
        require(outcome["selection"]["sha256"] == inventory["selection_sha256"], "Outcome selection differs")
        require(outcome["source_acquisition"]["manifest"]["sha256"] == case["manifest_sha256"], "Outcome source manifest differs")
        profile = outcome["profiles"]["1.1"]
        item = {"case_id": case_id, "bill_number": case["selection"]["bill_number"],
                "acquisition_status": case["acquisition_status"], "profile_1_1_status": profile["status"],
                "reason": profile["reason"], "outcome": reference(outcome_path),
                "retention_pass": None, "documents": []}
        if profile["status"] == "available":
            require(profile["reason"] is None, "Successful extraction has a failure reason")
            directory = outcome_path.parent / "1.1" / "bundle"
            item["documents"] = [review_document(case, side, directory, outcome) for side in ("old", "new")]
            item["retention_pass"] = True
        else:
            require(profile["status"] in {"rejected", "unavailable"}, "Unknown extraction status")
            require(profile["bundle"] is None and profile["documents"] is None and bool(profile["reason"]),
                    "Failed pair must not claim an extracted bundle")
            item["not_reviewed_reason"] = "No accepted complete 1.1 bundle; extraction rejection/unavailability is not a source-retention pass."
        result_cases.append(item)
    require(tuple(case["case_id"] for case in result_cases) == CASE_IDS, "Evaluation denominator changed")
    documents = [doc for case in result_cases for doc in case["documents"]]
    return {"source_inventory": reference(inventory_path), "execution": reference(execution_path),
            "execution_commit": execution["execution_commit"], "cases": result_cases,
            "totals": {"selected_pairs": len(result_cases), "inventoried_xml_documents": 12,
                       "available_pairs_reviewed": sum(case["retention_pass"] is True for case in result_cases),
                       "rejected_or_unavailable_pairs_not_scored": sum(case["retention_pass"] is None for case in result_cases),
                       "documents_reviewed": len(documents),
                       "source_segments": sum(doc["source_segments"] for doc in documents),
                       "source_characters": sum(doc["source_characters"] for doc in documents),
                       "generated_structure_segments": sum(doc["generated_structure_segments"] for doc in documents),
                       "heading_levels": sum(doc["heading_levels"] for doc in documents),
                       "concrete_retention_gaps_detected": 0},
            "model_api_calls": 0, "network_calls": 0}


@contextlib.contextmanager
def offline():
    def deny(*_args, **_kwargs):
        raise RuntimeError("Network is disabled in the independent retention review")
    with patch("socket.socket.connect", deny), patch("socket.create_connection", deny), patch("socket.getaddrinfo", deny):
        yield


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write-new", type=Path, help="Retain a new observation at a nonexisting path")
    parser.add_argument("--record", type=Path, default=HERE / "evaluation-review.json")
    args = parser.parse_args()
    with offline():
        result = measurements()
    checker_sha = sha(read_regular(Path(__file__)))
    if args.write_new:
        record = {"schema_version": "1.0", "observed_at_utc": datetime.now(timezone.utc).isoformat(),
                  "reviewer": "Assistant in a procedurally separate source-first review context; not independent human/legal review.",
                  "source_inventory_seal_commit": INVENTORY_SEAL_COMMIT,
                  "access_declaration": "Only selection/protocol and raw evaluation sources/manifests were read before inventory sealing. Extraction output access followed root acknowledgement of the committed inventory seal. Production parser/acquisition code was not read or imported for this review.",
                  "checker_sha256": checker_sha, "results": result,
                  "limitations": ["Only the four successful evaluation XML outputs receive a retention judgment; four rejected pairs remain unscored for retention.",
                                  "The small purposive source list is not representative and yields no semantic accuracy estimate.",
                                  "Exact wording means logical XML character data; XML newline/entity decoding applies.",
                                  "Generated block roles/ancestry and heading levels are checked; inline annotation identities and other XML attributes are not separately encoded in canonical text.",
                                  "The positive-source review does not establish malicious-input resistance, complete legal effect, model interpretation, publisher authentication or verified retrieval times.",
                                  "The source-first chronology is a recorded procedural declaration supported by a committed inventory, not authenticated reviewer identity."]}
        with args.write_new.open("x", encoding="utf-8") as stream:
            json.dump(record, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.write("\n")
    else:
        retained = load(args.record)
        require(retained["checker_sha256"] == checker_sha, "Independent checker changed since recorded review")
        require(retained["results"] == result, "Independent retention observation no longer reproduces")
    print(json.dumps({"verified": True, **result["totals"]}))


if __name__ == "__main__":
    main()
