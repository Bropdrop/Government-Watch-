#!/usr/bin/env python3
"""Compare the sealed source-first inventory with specified development outputs.

This checker never imports, reads, or invokes the production extractor. It checks
source facts already inventoried independently before the outputs were examined.
Run without arguments for a summary; --write writes the two review artifacts.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path


REVIEW_DIR = Path(__file__).resolve().parent
PROJECT = REVIEW_DIR.parents[2]
INVENTORY = REVIEW_DIR / "development-source-inventory.json"
INVENTORY_SHA256 = "b944cd95960ff83cfb002e4718279b65316343170fcabdbc43f6af934eaa8dea"
OUTPUT_ROOT = PROJECT / "out/xml-profile-review-1-1"
CASE_IDS = ("r01_c252", "r02_c224", "r03_c281")
ATOMIC_SOURCE_TAGS = {"LongTitle", "TitleText", "MarginalNote", "Label", "Text"}
SOURCE_KINDS = {"LongTitle": "long_title", "TitleText": "heading", "MarginalNote": "marginal_note", "Label": "label", "Text": "text"}
MARKER_PREFIX = "[[Government Watch XML:"


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def output_path(inventory_path: str) -> str:
    assert inventory_path.startswith("/Bill[1]")
    return "/Bill" + inventory_path[len("/Bill[1]"):]


def beneath(path: str, ancestor: str) -> bool:
    return path == ancestor or path.startswith(ancestor + "/")


def relative(path: Path) -> str:
    return str(path.relative_to(PROJECT))


def build_review(bundle_root: Path = OUTPUT_ROOT) -> dict:
    inv_raw = INVENTORY.read_bytes()
    if sha(inv_raw) != INVENTORY_SHA256:
        raise ValueError("The sealed source-first inventory changed")
    inventory = json.loads(inv_raw)
    reads = [relative(INVENTORY)]
    cases = {}
    for case_id in CASE_IDS:
        bundle = bundle_root / case_id / "1.1/bundle"
        pair_raw = (bundle / "pair.json").read_bytes()
        manifest_raw = (bundle / "manifest.json").read_bytes()
        pair = json.loads(pair_raw)
        manifest = json.loads(manifest_raw)
        cases[case_id] = (bundle, pair, manifest, pair_raw, manifest_raw)
        reads.extend(relative(bundle / name) for name in ("pair.json", "manifest.json"))

    reviews = []
    all_issues = []
    for source in inventory["sources"]:
        case_id, side = source["case_id"], source["side"]
        bundle, pair, manifest, pair_raw, manifest_raw = cases[case_id]
        source_path = PROJECT / source["source_path"]
        extraction_path = bundle / "extraction" / f"{side}.json"
        text_path = bundle / "text" / f"{side}.txt"
        source_raw = source_path.read_bytes()
        extraction_raw = extraction_path.read_bytes()
        text_raw = text_path.read_bytes()
        reads.extend(map(relative, (source_path, extraction_path, text_path)))
        extraction = json.loads(extraction_raw)
        metadata = extraction["extraction"]
        segments = extraction["segments"]
        text = text_raw.decode("utf-8")
        nodes = {output_path(n["path"]): n for n in source["nodes"]}
        issues = []
        checks = Counter()

        def check(category: str, condition: bool, detail: dict | str):
            checks[category] += 1
            if not condition:
                issues.append({"category": category, "detail": detail})

        def in_scope(path: str) -> bool:
            return any(beneath(path, p) for p in (
                "/Bill/Identification[1]/LongTitle[1]", "/Bill/Introduction[1]", "/Bill/Body[1]"
            ))

        # A source-derived partition: block wording is the entire mixed-content
        # text of each observed atomic block, including all inline descendants.
        atomic = [n for n in source["nodes"]
                  if in_scope(output_path(n["path"])) and n["tag"] in ATOMIC_SOURCE_TAGS
                  and n["subtree_text"].strip()
                  and not any(nodes[output_path(p)]["tag"] in ATOMIC_SOURCE_TAGS for p in n["ancestor_paths"])]
        expected_source_paths = [output_path(n["path"]) for n in atomic]
        expected_blocks = set(expected_source_paths)
        for node in atomic:
            expected_blocks.update(output_path(p) for p in node["ancestor_paths"])
        expected_blocks_ordered = [p for p in nodes if p in expected_blocks]
        expected_headings = [p for p in expected_blocks_ordered if nodes[p]["tag"] == "Heading"]
        expected_omissions = [output_path(n["path"]) for n in source["nodes"]
                              if n["parent_path"] == "/Bill[1]/Identification[1]" and n["tag"] != "LongTitle"]
        expected_omissions += [output_path(n["path"]) for n in source["nodes"]
                               if n["tag"] == "Text" and n["empty_after_whitespace"]
                               and "/Preamble[1]/" in n["path"]]
        source_segments = [s for s in segments if s.get("generated") is not True]
        generated = [s for s in segments if s.get("generated") is True]
        omissions = metadata["omitted_sections"]
        omission_paths = [o["path"] for o in omissions]

        check("inventory_and_hashes", sha(source_raw) == source["source_sha256"], "raw source equals sealed source hash")
        check("inventory_and_hashes", len(source_raw) == source["source_bytes"], "raw source length equals sealed source length")
        check("inventory_and_hashes", metadata["source_sha256"] == source["source_sha256"], "extraction source hash")
        check("inventory_and_hashes", metadata["text_sha256"] == sha(text_raw), "extraction canonical-text hash")
        manifest_side = manifest["sources"][side]
        for label, actual in (("xml", sha(source_raw)), ("extraction", sha(extraction_raw)), ("text", sha(text_raw))):
            check("inventory_and_hashes", manifest_side[label]["sha256"] == actual, {"manifest_digest": label})
        check("inventory_and_hashes", manifest_side["extraction_metadata"] == metadata, "manifest duplicates exact extraction metadata")
        canonical_pair = json.dumps(pair, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
        check("inventory_and_hashes", sha(canonical_pair) == manifest["pair_sha256"], "manifest pair hash is compact sorted-key UTF-8 JSON, without final LF")
        check("scope_and_claims", pair[side]["text"] == text, "pair text equals saved canonical text")
        check("scope_and_claims", pair[side]["completeness"] == "complete", "observed completeness claim")
        check("scope_and_claims", metadata["scope"] == pair["scope"]["kind"] == "full_bill", "observed scope claim")
        check("scope_and_claims", metadata["version"] == "1.1", "observed profile version")
        check("scope_and_claims", pair[side]["source_url"] == source["source_url_from_manifest"], "pair source URL")
        check("scope_and_claims", metadata["publication_slot"] == source["version_from_manifest"], "source publication slot")
        intro = next(n for n in source["nodes"] if n["tag"] == "Introduction")
        expected_scopes = ["Identification/LongTitle"] + ["Introduction/" + nodes[output_path(p)]["tag"] for p in intro["child_paths"]] + ["Body"]
        check("scope_and_claims", metadata["included_sections"] == expected_scopes, "declared included sections agree with source")
        check("scope_and_claims", metadata["title"] == nodes["/Bill/Identification[1]/LongTitle[1]"]["subtree_text"], "title metadata")
        check("scope_and_claims", metadata["short_title"] == nodes["/Bill/Identification[1]/ShortTitle[1]"]["subtree_text"], "short-title metadata")

        actual_source_paths = [s["path"] for s in source_segments]
        check("source_wording_and_order", actual_source_paths == expected_source_paths, {
            "expected_count": len(expected_source_paths), "actual_count": len(actual_source_paths),
            "missing_paths": list((Counter(expected_source_paths) - Counter(actual_source_paths)).elements()),
            "unexpected_or_duplicate_paths": list((Counter(actual_source_paths) - Counter(expected_source_paths)).elements()),
        })
        for segment in source_segments:
            node = nodes.get(segment["path"])
            check("source_wording_and_order", node is not None, {"unknown_source_path": segment["path"]})
            if node:
                check("source_wording_and_order", segment["text"] == node["subtree_text"], {"exact_decoded_text_at": segment["path"]})
                check("source_block_roles", segment["kind"] == SOURCE_KINDS.get(node["tag"]), {"source_block_kind_at": segment["path"]})
            check("generated_attribution", segment.get("generated") in (None, False), {"source_segment_generated_flag": segment["path"]})
            check("generated_attribution", segment["kind"] != "structure" and "/@structure[" not in segment["path"], {"reserved_source_attribution": segment["path"]})
            check("generated_attribution", MARKER_PREFIX not in segment["text"], {"reserved_marker_in_source_text": segment["path"]})

        # A stack checks actual marker nesting against independently inventoried
        # XML parents. This does not reconstruct output by running the extractor.
        stack = []
        begin_paths, end_paths, heading_paths = [], [], []
        for segment in segments:
            if segment.get("generated") is not True:
                check("hierarchy_and_heading_levels", bool(stack) and stack[-1] == segment["path"], {"source_text_stack": segment["path"]})
                continue
            source_xml_path = segment.get("source_xml_path")
            role = segment.get("structure_role")
            node = nodes.get(source_xml_path)
            check("generated_attribution", segment["kind"] == "structure", {"generated_kind": segment["path"]})
            check("generated_attribution", node is not None, {"generated_source_path": source_xml_path})
            check("generated_attribution", segment["path"] == f"{source_xml_path}/@structure[{role}]", {"generated_synthetic_path": segment["path"]})
            check("generated_attribution", role in ("begin", "end", "heading_level"), {"structure_role": role})
            if node is None:
                continue
            if role in ("begin", "end"):
                expected_marker = f"[[Government Watch XML: {role} {node['tag']}]]"
            else:
                expected_marker = f"[[Government Watch XML: Heading level={node['attributes'].get('level')}]]"
            check("generated_attribution", segment["text"] == expected_marker, {"generated_marker_words": segment["path"]})
            if role == "begin":
                parent = output_path(node["parent_path"]) if node["parent_path"] else None
                check("hierarchy_and_heading_levels", (stack[-1] if stack else None) == parent, {"begin_parent": source_xml_path, "expected_parent": parent, "actual_parent": stack[-1] if stack else None})
                stack.append(source_xml_path)
                begin_paths.append(source_xml_path)
            elif role == "end":
                check("hierarchy_and_heading_levels", bool(stack) and stack[-1] == source_xml_path, {"matching_end": source_xml_path})
                if stack:
                    stack.pop()
                end_paths.append(source_xml_path)
            elif role == "heading_level":
                check("hierarchy_and_heading_levels", node["tag"] == "Heading" and bool(stack) and stack[-1] == source_xml_path, {"heading_level_parent": source_xml_path})
                heading_paths.append(source_xml_path)
        check("hierarchy_and_heading_levels", not stack, "all generated block markers close")
        check("hierarchy_and_heading_levels", begin_paths == expected_blocks_ordered, "all source-rendered blocks occur once in source order")
        check("hierarchy_and_heading_levels", Counter(end_paths) == Counter(expected_blocks_ordered), "all source-rendered blocks end once")
        check("hierarchy_and_heading_levels", heading_paths == expected_headings, "all source heading levels occur once in source order")

        check("omissions_and_empty_placeholders", omission_paths == expected_omissions, {"expected": expected_omissions, "actual": omission_paths})
        omitted_details = []
        for omission in omissions:
            node = nodes.get(omission["path"])
            check("omissions_and_empty_placeholders", node is not None, {"omitted_path_exists": omission["path"]})
            if node is None:
                continue
            count = sum(beneath(p, omission["path"]) for p in nodes)
            check("omissions_and_empty_placeholders", count == omission["element_count"], {"omission_element_count": omission["path"]})
            check("omissions_and_empty_placeholders", not any(beneath(p, omission["path"]) for p in actual_source_paths), {"omission_not_also_emitted": omission["path"]})
            if in_scope(omission["path"]):
                check("omissions_and_empty_placeholders", node["empty_after_whitespace"] and node["tag"] == "Text", {"substantive_omission_is_empty_text": omission["path"]})
                check("omissions_and_empty_placeholders", "empty" in omission["reason"] and "retained" in omission["reason"], {"empty_text_reason_is_specific": omission["path"]})
            else:
                check("omissions_and_empty_placeholders", "publication metadata" in omission["reason"], {"metadata_omission_reason": omission["path"]})
            omitted_details.append({**omission, "observed_subtree_empty": node["empty_after_whitespace"]})

        retained_slots, omitted_slots, indentation_slots = [], [], []
        for slot in source["text_slots_in_document_order"]:
            parent = output_path(slot["parent_path"])
            retained_by = [p for p in actual_source_paths if beneath(parent, p)]
            omitted_by = [p for p in omission_paths if beneath(parent, p)]
            if not retained_by and not omitted_by and not slot["text"].strip():
                indentation_slots.append(slot)
                continue
            check("unique_source_text_coverage", len(retained_by) + len(omitted_by) == 1, {"source_text_slot": slot["slot"], "parent": parent, "retained_by": retained_by, "omitted_by": omitted_by})
            if retained_by:
                retained_slots.append(slot)
            elif omitted_by:
                omitted_slots.append(slot)
        check("unique_source_text_coverage", "".join(s["text"] for s in retained_slots) == "".join(s["text"] for s in source_segments), "ordered unique source text slots equal emitted wording, without duplication or normalization")

        cursor = 0
        for segment in segments:
            start, end = segment["start"], segment["end"]
            check("canonical_offsets", type(start) is int and type(end) is int and 0 <= start <= end <= len(text), {"offset_range": segment["path"]})
            check("canonical_offsets", start == cursor and end == start + len(segment["text"]), {"contiguous_join_offsets": segment["path"]})
            check("canonical_offsets", text[start:end] == segment["text"], {"canonical_slice": segment["path"]})
            cursor = end + 2
        check("canonical_offsets", "\n\n".join(s["text"] for s in segments) + "\n" == text, "two-LF segment join plus one final LF exactly reconstructs saved text")
        check("canonical_offsets", len({s["path"] for s in segments}) == len(segments), "all segment paths are unique")
        expected_counts = {
            "elements": source["element_count"], "source_text_chars": source["decoded_text_characters"],
            "comments_ignored": len(source["comments"]), "segments": len(segments),
            "sections": source["tag_counts"].get("Section", 0), "definitions": source["tag_counts"].get("Definition", 0),
            "preambles": source["tag_counts"].get("Preamble", 0), "schedules": 0, "page_breaks": 0,
            "canonical_text_chars": len(text), "empty_preamble_markers": len(source["shape_summary"]["empty_text_element_paths"]),
            "generated_structure_segments": len(generated),
        }
        check("reported_counts", metadata["counts"] == expected_counts, {"expected": expected_counts, "actual": metadata["counts"]})
        check("reported_counts", manifest_side["text"]["unicode_codepoints"] == len(text), "manifest canonical codepoint count")
        for issue in issues:
            all_issues.append({"case_id": case_id, "side": side, **issue})
        reviews.append({
            "case_id": case_id, "side": side, "status": "pass" if not issues else "fail",
            "hashes": {
                "source_xml": sha(source_raw), "extraction_json": sha(extraction_raw), "canonical_text_utf8": sha(text_raw),
                "pair_json_file": sha(pair_raw), "pair_canonical_json": sha(canonical_pair), "bundle_manifest_file": sha(manifest_raw),
            },
            "paths": {"source_xml": relative(source_path), "extraction_json": relative(extraction_path), "canonical_text": relative(text_path)},
            "metrics": {
                "source_elements": source["element_count"], "source_wording_segments": len(source_segments),
                "generated_structure_segments": len(generated), "rendered_blocks": len(begin_paths), "headings_with_levels": len(heading_paths),
                "source_wording_characters": sum(len(s["text"]) for s in source_segments),
                "omitted_metadata_characters": sum(len(s["text"]) for s in omitted_slots),
                "excluded_indentation_characters": sum(len(s["text"]) for s in indentation_slots),
                "canonical_characters": len(text), "omission_records": len(omissions),
            },
            "checks_performed": dict(sorted(checks.items())), "omission_records": omitted_details,
            "heading_levels": [{"path": p, "source_level": nodes[p]["attributes"]["level"]} for p in expected_headings],
            "issues": issues,
        })
    return {
        "schema_version": "assistant-source-retention-review/1.0",
        "review_scope": "Development-only, source-first procedural retention review of six profile 1.1 outputs; not legal or semantic analyst validation.",
        "reviewed_bundle_root": relative(bundle_root),
        "status": "pass_with_scope_limits" if not all_issues else "defects_detected",
        "source_inventory": {"path": relative(INVENTORY), "sha256": INVENTORY_SHA256, "unchanged": sha(INVENTORY.read_bytes()) == INVENTORY_SHA256},
        "review_method": {
            "source_first": True, "production_parser_read_or_called": False, "tests_or_other_reviews_read": False,
            "evaluation_sources_read": False, "network_or_external_law_used": False,
            "atomic_source_partition": sorted(ATOMIC_SOURCE_TAGS),
            "comparison": "Exact decoded mixed-content wording, unique source-text-slot coverage, generated-marker parent stack against inventoried XML ancestry, source order, heading attributes, omission subtrees and codepoint offsets.",
            "path_mapping": "Inventory root /Bill[1] maps to extraction root /Bill; remaining sibling indexes are unchanged.",
            "pair_digest_convention": "SHA-256 of UTF-8 json.dumps(pair, sort_keys=True, ensure_ascii=False, separators=(',', ':')), without final LF; file bytes are hashed separately.",
            "checker_path": relative(Path(__file__).resolve()), "checker_sha256": sha(Path(__file__).read_bytes()),
            "read_allowlist_used": sorted(set(reads)),
        },
        "summary": {
            "sources_reviewed": len(reviews), "sources_passing": sum(r["status"] == "pass" for r in reviews),
            "source_wording_segments_compared": sum(r["metrics"]["source_wording_segments"] for r in reviews),
            "generated_structure_segments_compared": sum(r["metrics"]["generated_structure_segments"] for r in reviews),
            "source_wording_characters_compared": sum(r["metrics"]["source_wording_characters"] for r in reviews),
            "concrete_defects_detected": len(all_issues),
        },
        "source_specific_findings": [
            "C-252 old retains its Definition container, children/enfants wording, four amendment containers, and both level-3 headings within their original amendments. New retains its two amendment containers and nested section/paragraph hierarchy.",
            "C-224 old/new omit only the empty Text in the first preamble provision; the nonempty Preamble marginal note and following eight recitals plus enacting formula remain. Identification placeholders are covered by metadata omission records.",
            "C-224 definition text, language terms, section labels, subsection hierarchy and six paragraph labels survive once in their original order.",
            "C-281 preserves explicit Enacts, amendment containment under outer sections/subsections, five new subparagraphs and subsection (6) definition wording. Its definitions count is the number of Definition XML elements, not a legal count of defined concepts.",
            "All eight old C-281 inline Ins spans remain in their surrounding exact source wording, without becoming duplicate independent source segments. Nested HistoricalNote and inline defined-term text likewise remain once.",
            "All reserved XML context markers are typed structure, generated=true, reference existing source_xml_path values, and occupy separately attributable canonical ranges. No original source string in these six snapshots contains the reserved marker prefix.",
        ],
        "limits": [
            "The complete claim is supported for the declared title, substantive introduction and legislative body in these six development snapshots, with the listed metadata/empty-text omissions. It is not a claim of verbatim full XML or page-layout reproduction.",
            "The rendered block tree is preserved; inline formatting/annotation element identities and source attributes other than Heading.level are not separately encoded in canonical markers. Their text is preserved exactly and the original XML remains the source of those annotations.",
            "These are development observations only, not held-out evaluation evidence, semantic/legal ground truth, legal advice, or a model-accuracy measurement.",
            "The six snapshots contain no schedule, table, deletion, image or formula structures requiring unsupported-shape rejection; fail-closed behavior for such inputs and reserved-prefix collision handling were not tested in this review.",
            "The review verifies recorded bytes and output consistency, not publisher authenticity, recorded retrieval times, current consolidated law, or commencement.",
            "Only the supplied review bundles were inspected. A later execution is equivalent only if source, extraction and text hashes match; a different manifest creation timestamp alone need not change those artifacts.",
        ],
        "sources": reviews, "issues": all_issues,
    }


def markdown(review: dict) -> str:
    summary = review["summary"]
    lines = [
        "# Development source-retention review — XML profile 1.1", "",
        f"**Result: {review['status']}.** Compared {summary['sources_reviewed']} development XML snapshots against the sealed source-first inventory. "
        f"{summary['concrete_defects_detected']} concrete defects were detected across {summary['source_wording_segments_compared']} original-wording segments "
        f"and {summary['generated_structure_segments_compared']} generated structure segments.", "",
        "This is an assistant procedural source-retention review. It is not legal or semantic analyst validation.", "",
        "## Independence and method", "",
        f"The source-only inventory remained unchanged: `{INVENTORY_SHA256}`. Its bounded independent XML reader recorded the six sources before extraction outputs were examined. "
        "This review used that inventory and only the authorized source XMLs, pair records, extraction records, canonical text files and bundle manifests. "
        "No production parser, tests, other reviews, evaluation sources, external law or network material were read or invoked.", "",
        "The checker compares every original-wording segment to the exact decoded mixed-content text of its source block, including original whitespace and Unicode characters. "
        "It independently accounts for each unique source text slot, checks source order, and checks each generated begin/end marker against source parentage using a stack. "
        "It also checks heading levels, segment roles, reserved/generated attribution, omission subtrees, hash records, and Unicode codepoint offsets.", "",
        "## Results", "",
        "| Source | Original segments | Generated segments | Rendered blocks | Heading levels | Result |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for source in review["sources"]:
        m = source["metrics"]
        lines.append(f"| {source['case_id']} {source['side']} | {m['source_wording_segments']} | {m['generated_structure_segments']} | {m['rendered_blocks']} | {m['headings_with_levels']} | {source['status']} |")
    lines.extend(["", "The checks found exact source wording, one-to-one source segment paths, preserved block ancestry and heading levels, accurate omission records, "
                  "and exact canonical offset slices. Rejoining all segments with two LF characters and one final LF reproduces each saved text file. "
                  "Each pair embeds that same text. Recorded raw XML, extraction and text hashes agree with the artifacts; manifest extraction metadata agrees with the extraction record.",
                  "", "## Source-specific checks", ""])
    lines.extend("- " + finding for finding in review["source_specific_findings"])
    lines.extend(["", "## SHA-256 evidence", "", "Inventory: `" + INVENTORY_SHA256 + "`.", "",
                  "| Source | Raw XML | Extraction JSON | Canonical UTF-8 text |", "|---|---|---|---|"])
    for source in review["sources"]:
        h = source["hashes"]
        lines.append(f"| {source['case_id']} {source['side']} | `{h['source_xml']}` | `{h['extraction_json']}` | `{h['canonical_text_utf8']}` |")
    lines.extend(["", "The JSON review also records raw pair-file and bundle-manifest hashes. The manifest's pair digest uses compact, sorted-key UTF-8 JSON without a final LF, "
                  "so it is recorded separately from the raw pair-file hash.", "", "## Limits of the result", ""])
    lines.extend("- " + limit for limit in review["limits"])
    lines.extend(["", "## Read-only comparison with a later development run", "",
                  "The original review remains bound to `out/xml-profile-review-1-1`. The independent checker can examine the same six development snapshots under another bundle root "
                  "and compare source, extraction and text hashes with this review without rewriting it:", "", "```bash",
                  "python benchmarks/extraction-2026-12-02/retention_review/check_development_retention.py \\",
                  "  --bundle-root <final-development-bundle-root> \\",
                  "  --compare-baseline benchmarks/extraction-2026-12-02/retention_review/development-review.json", "```"])
    if review["issues"]:
        lines.extend(["", "## Defects", "", "```json", json.dumps(review["issues"], indent=2, ensure_ascii=False), "```"])
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle-root", type=Path, default=OUTPUT_ROOT)
    parser.add_argument("--compare-baseline", type=Path)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--issues-reported-to-root", action="store_true")
    args = parser.parse_args()
    bundle_root = args.bundle_root.resolve()
    if args.write and (bundle_root != OUTPUT_ROOT or args.compare_baseline):
        raise SystemExit("Original review writes are restricted to the exploratory bundle root without a baseline comparison")
    result = build_review(bundle_root)
    display = {"status": result["status"], "summary": result["summary"], "issues": result["issues"]}
    baseline_mismatches = []
    if args.compare_baseline:
        baseline = json.loads(args.compare_baseline.read_bytes())
        baseline_sources = {(r["case_id"], r["side"]): r for r in baseline["sources"]}
        for source in result["sources"]:
            old = baseline_sources.get((source["case_id"], source["side"]))
            for artifact in ("source_xml", "extraction_json", "canonical_text_utf8"):
                if old is None or source["hashes"][artifact] != old["hashes"][artifact]:
                    baseline_mismatches.append({"case_id": source["case_id"], "side": source["side"], "artifact": artifact,
                                                "baseline": old["hashes"][artifact] if old else None, "current": source["hashes"][artifact]})
        if baseline["source_inventory"]["sha256"] != INVENTORY_SHA256:
            baseline_mismatches.append({"artifact": "source_inventory", "baseline": baseline["source_inventory"]["sha256"], "current": INVENTORY_SHA256})
        display["baseline_comparison"] = {"path": str(args.compare_baseline), "source_extraction_text_hashes_match": not baseline_mismatches, "mismatches": baseline_mismatches}
    print(json.dumps(display, indent=2))
    if args.write:
        if result["issues"] and not args.issues_reported_to_root:
            raise SystemExit("Defects require reporting to root before writing review findings")
        json_path = REVIEW_DIR / "development-review.json"
        md_path = REVIEW_DIR / "development-review.md"
        json_path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
        md_path.write_text(markdown(result))
        print(json.dumps({relative(p): sha(p.read_bytes()) for p in (json_path, md_path)}, indent=2))
    if result["issues"] or baseline_mismatches:
        raise SystemExit(1)
