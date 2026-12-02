#!/usr/bin/env python3
"""Independent, offline retention replay for the six fixed evaluation cases.

The expected rendered events are constructed from the source-first sealed XML
inventory, not by importing Government Watch or its tests. This narrow review
checks the successful observed publications; it does not implement a replacement
general extractor. Default operation is read-only and verifies both reports.
--write-review creates the initial JSON/Markdown reports exclusively.
"""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
from evaluation_build_source_inventory import (  # noqa: E402
    CORPUS, EXPECTED, HERE, ROOT, build_source_facts, code_bindings,
    digest, metadata_normalize, read_regular,
)


INVENTORY = HERE / "evaluation-source-inventory.json"
INVENTORY_SHA256 = "b24125989c849fb741c6fb382b713a8c92496521963d0ec6aba233ef73fcd53d"
SEAL_COMMIT_AS_REPORTED = "7f8bd36733f6fd5c57cb6591b5f2c871d1905c79"
REPORT = HERE / "evaluation-review.json"
MARKDOWN = HERE / "evaluation-review.md"
LEAF_ROLES = {"LongTitle": "long_title", "TitleText": "heading", "Text": "text",
              "MarginalNote": "marginal_note", "Label": "label"}
CONTAINERS = {"Bill", "Identification", "Introduction", "Summary", "Provision", "Enacts",
              "Body", "Heading", "Section", "AmendedText", "Subsection", "Paragraph", "Definition"}
INLINE = {"XRefExternal", "Keep", "Ins", "HistoricalNote", "DefinedTermEn", "DefinedTermFr"}
OMIT_IDENTIFICATION = {"BillNumber", "Parliament", "ShortTitle", "RunningHead",
                       "BillHistory", "BillSponsor", "BillRefNumber"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_json(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, f"Duplicate JSON key in {path.name}")
            result[key] = value
        return result
    return json.loads(read_regular(path), object_pairs_hook=unique)


def binding(path):
    raw = read_regular(path)
    return {"file": path.relative_to(ROOT).as_posix(), "sha256": digest(raw), "bytes": len(raw)}


def object_hash(value):
    return digest(json.dumps(value, ensure_ascii=False, sort_keys=True,
                             separators=(",", ":"), allow_nan=False).encode("utf-8"))


def logical(by_path, path, exclude=None):
    if path == exclude:
        return ""
    return "".join(slot["text"] if "text" in slot else logical(by_path, slot["child"], exclude)
                   for slot in by_path[path]["content"])


def child_paths(node):
    return [slot["child"] for slot in node["content"] if "child" in slot]


def expected_rendering(xml):
    nodes = xml["nodes"]
    by_path = {node["path"]: node for node in nodes}
    accounted = {}
    expected, omitted, source_paths = [], [], []

    def account(path, disposition):
        require(path not in accounted, "An XML node is accounted more than once")
        accounted[path] = disposition

    def subtree(path, disposition):
        account(path, disposition)
        for child in child_paths(by_path[path]):
            subtree(child, disposition)

    def generated(node, role, text):
        expected.append({"path": node["path"] + "/@structure[" + role + "]",
                         "kind": "structure", "text": text, "generated": True,
                         "source_xml_path": node["path"], "structure_role": role})

    def inline(path):
        node = by_path[path]
        require(node["name"] in INLINE, "Unreviewed inline form in successful source: " + path)
        account(path, "inline_in_exact_source_segment")
        for child in child_paths(node):
            inline(child)

    def visit(path):
        node = by_path[path]
        name = node["name"]
        if node["parent"] == "/Bill/Identification[1]" and name in OMIT_IDENTIFICATION:
            subtree(path, "explicit_publication_metadata_omission")
            members = [item for item in nodes if item["path"] == path or item["path"].startswith(path + "/")]
            omitted.append({"path": path, "element_count": len(members),
                            "decoded_characters": len(logical(by_path, path)),
                            "logical_text_sha256": digest(logical(by_path, path).encode("utf-8"))})
            return
        require(name in CONTAINERS or name in LEAF_ROLES, "Unreviewed block in successful source: " + path)
        account(path, "rendered_source_block" if name in LEAF_ROLES else "rendered_container")
        generated(node, "begin", f"[[Government Watch XML: begin {name}]]")
        if name == "Heading":
            level = node["attributes"].get("level")
            require(level in {"1", "2", "3", "4", "5", "6"}, "Unreviewed heading level")
            generated(node, "heading_level", f"[[Government Watch XML: Heading level={level}]]")
        if name in LEAF_ROLES:
            for child in child_paths(node):
                inline(child)
            text = logical(by_path, path)
            require(bool(text.strip()), "Unreviewed empty source leaf")
            require("[[Government Watch XML:" not in text, "Source marker impersonation in reviewed sample")
            expected.append({"path": path, "kind": LEAF_ROLES[name], "text": text})
            source_paths.append(path)
        else:
            for slot in node["content"]:
                if "text" in slot:
                    require(not slot["text"].strip(), "Substantive container text would be omitted")
                else:
                    visit(slot["child"])
        generated(node, "end", f"[[Government Watch XML: end {name}]]")

    visit("/Bill")
    require(set(accounted) == set(by_path), "XML whole-source accounting is incomplete")
    offset = 0
    for index, segment in enumerate(expected):
        if index:
            offset += 2
        segment["start"] = offset
        offset += len(segment["text"])
        segment["end"] = offset
    canonical = "\n\n".join(segment["text"] for segment in expected) + "\n"
    return expected, canonical, omitted, {
        "xml_elements": len(nodes), "node_dispositions": dict(sorted(Counter(accounted.values()).items())),
        "source_segments": len(source_paths),
        "source_text_codepoints": sum(len(segment["text"]) for segment in expected if not segment.get("generated")),
        "generated_structure_segments": sum(segment.get("generated", False) for segment in expected),
        "rendered_blocks": sum(segment.get("structure_role") == "begin" for segment in expected),
        "heading_levels": sum(segment.get("structure_role") == "heading_level" for segment in expected),
        "all_segments": len(expected), "canonical_codepoints": len(canonical),
        "non_whitespace_direct_text_slots_accounted": xml["statistics"]["non_whitespace_direct_text_slots"],
    }


def nearest(by_path, path, tag):
    while path is not None:
        if by_path[path]["tag"] == tag:
            return path
        path = by_path[path]["parent"]
    raise ValueError("Required HTML ancestor not present")


def verify_title(source, discovery, bill):
    html = source["html"]
    by_path = {node["path"]: node for node in html["context_nodes"]}
    xml_title = html["xml_identification_long_titles"]
    require(len(xml_title) == 1, "Ambiguous XML title")
    original = source["acquisition"]["discovery"]
    added = {"discovery_profile", "display_title", "publication_title", "publication_title_evidence"}
    require({key: value for key, value in discovery.items() if key not in added} == original,
            "Legacy discovery metadata changed")
    require(discovery["discovery_profile"] == "1.2", "Wrong discovery profile")
    require(discovery["display_title"] == original["title"], "Display title not retained separately")
    evidence = discovery["publication_title_evidence"]
    require(evidence["layout"] == "named_long_titles", "Unreviewed title layout in accepted source")
    require(evidence["publication_label"] == "BILL " + bill, "Wrong bill title label")
    checked = {}
    for role, selector in (("cover", "en-LongTitle-cover-mem"), ("body", "en-LongTitle-body")):
        item = evidence[role]
        matches = [candidate for candidate in html["title_candidates"]
                   if ["ext:n", selector] in by_path[candidate["path"]]["attributes"]]
        require(len(matches) == 1 and matches[0]["path"] == item["path"], "Title selector is not unique and source-bound")
        require(item["selector"] == selector, "Title selector evidence differs")
        text = logical(by_path, item["path"])
        require(item["text"] == text, "Title evidence is not exact decoded HTML wording")
        require(metadata_normalize(text) == metadata_normalize(xml_title[0]["text"]),
                "HTML/XML publication title differs beyond whitespace/U+2019")
        ancestors = [by_path[path] for path in matches[0]["ancestor_paths"]]
        require(any(["id", "flow-content"] in node["attributes"] for node in ancestors), "Title not in publication flow")
        require(any(node["tag"] == "td" and ["lang", "en-ca"] in node["attributes"] for node in ancestors), "Title lacks English publication cell context")
        label = item["label_path"]
        require(label in by_path, "Title bill label path not source-bound")
        if role == "cover":
            require(by_path[item["path"]]["parent"] == label, "Cover title is detached from its bill label")
            require(["ext:source", "BillNumber"] in by_path[label]["attributes"], "Cover lacks BillNumber source role")
            require(metadata_normalize(logical(by_path, label, item["path"])) == "BILL " + bill,
                    "Cover bill label wording differs")
        else:
            require(metadata_normalize(logical(by_path, label)) == "BILL " + bill, "Body bill label wording differs")
            title_row, label_row = nearest(by_path, item["path"], "tr"), nearest(by_path, label, "tr")
            row_parent = by_path[title_row]["parent"]
            require(row_parent == by_path[label_row]["parent"], "Body title and bill label use different tables")
            rows = [path for path in child_paths(by_path[row_parent]) if by_path[path]["tag"] == "tr"]
            require(rows.index(title_row) == rows.index(label_row) + 1, "Body title does not immediately follow its label row")
        checked[role] = {"path": item["path"], "label_path": label,
                         "selector": selector, "exact_text_sha256": digest(text.encode("utf-8"))}
    require(evidence["title"] == evidence["cover"]["text"] == discovery["publication_title"], "Selected publication title differs from cover evidence")
    require(metadata_normalize(evidence["body"]["text"]) == metadata_normalize(discovery["publication_title"]), "Cover/body title disagreement")
    return {"pass": True, "layout": evidence["layout"], "display_title": discovery["display_title"],
            "publication_title": discovery["publication_title"], "xml_title": xml_title[0]["text"],
            "normalization": "Whitespace collapse and U+2019 to ASCII apostrophe only.", "contexts": checked}


def verify_document(case, side, folder, manifest, pair, outcome):
    source = case["sources"][side]
    xml = source["xml"]
    by_path = {node["path"]: node for node in xml["nodes"]}
    expected, canonical, omitted, metrics = expected_rendering(xml)
    extraction = read_json(folder / f"extraction/{side}.json")
    metadata = extraction["extraction"]
    require(extraction["segments"] == expected, f"Source-derived exact segments, roles, ancestry, order or offsets differ: {case['case_id']} {side}")
    raw_text = read_regular(folder / f"text/{side}.txt")
    require(raw_text == canonical.encode("utf-8"), "Canonical text/separators differ from source-derived events")
    records = manifest["sources"][side]
    for kind in ("html", "xml"):
        raw = read_regular(folder / f"sources/{side}.{kind}")
        require(digest(raw) == source[kind]["sha256"], "Bundle raw source differs from sealed snapshot")
        acquisition = next(doc for doc in source["acquisition"]["documents"] if doc["kind"] == kind)
        expected_record = {key: acquisition[key] for key in ("file", "url", "content_type", "retrieved_at_utc", "sha256", "bytes")}
        expected_record["status"] = acquisition["http_status"]
        require(records[kind] == expected_record, "Bundle source provenance differs from retained acquisition")
    require(records["text"] == {"file": f"text/{side}.txt", "sha256": digest(raw_text), "unicode_codepoints": len(canonical)}, "Manifest text binding differs")
    require(records["extraction"] == {"file": f"extraction/{side}.json", "sha256": digest(read_regular(folder / f"extraction/{side}.json"))}, "Manifest extraction binding differs")
    require(records["extraction_metadata"] == metadata, "Duplicated extraction metadata differs")
    require(metadata["version"] == "1.2" and metadata["method"] == "parliament_bill_xml" and metadata["scope"] == "full_bill", "Extraction profile/scope differs")
    require(metadata["source_sha256"] == xml["sha256"] and metadata["text_sha256"] == digest(raw_text), "Extraction source or text hash differs")
    expected_omissions = [{"path": item["path"], "element_count": item["element_count"],
                           "reason": "publication metadata, represented separately from substantive text"} for item in omitted]
    require(metadata["omitted_sections"] == expected_omissions, "Omissions do not exactly match source metadata subtrees")
    require(metadata["included_sections"] == ["Identification/LongTitle", "Introduction/Summary", "Introduction/Enacts", "Body"], "Included scope differs")
    title = logical(by_path, "/Bill/Identification[1]/LongTitle[1]")
    require(metadata["title"] == title and metadata["short_title"] == logical(by_path, "/Bill/Identification[1]/ShortTitle[1]"), "XML title metadata wording differs")
    identification = "/Bill/Identification[1]/"
    require(logical(by_path, identification + "BillNumber[1]") == case["bill_number"], "XML bill number differs")
    require(int(logical(by_path, identification + "Parliament[1]/Number[1]")) == 44 and int(logical(by_path, identification + "Parliament[1]/Session[1]")) == 1, "XML parliament/session differs")
    stage_path = identification + "BillHistory[1]/Stages[1]"
    stage = by_path[stage_path]["attributes"]["stage"]
    date = "-".join(logical(by_path, stage_path + "/Date[1]/" + part + "[1]").zfill(width)
                    for part, width in (("YYYY", 4), ("MM", 2), ("DD", 2)))
    slot = case["selected_case"][side + "_version"]
    require(stage == slot + "-house" and metadata["stage"] == stage and metadata["publication_slot"] == slot and records["requested_version"] == slot, "Publication stage/slot differs")
    require(by_path["/Bill"]["attributes"]["xml:lang"] == "en" and by_path["/Bill"]["attributes"]["bill-origin"] == "commons", "XML language/origin differs")
    require(metadata["stage_text"] is None and metadata["chapter"] is None, "Unreviewed added stage/chapter wording")
    discovery = records["discovery"]
    title_review = verify_title(source, discovery, case["bill_number"])
    require(discovery["published_at"] == date, "XML and discovery date differ")
    expected_pair_side = {"parliament": 44, "session": 1, "bill_number": case["bill_number"], "language": "en",
                          "version_label": discovery["version_label"], "published_at": date,
                          "source_url": records["xml"]["url"], "text": canonical, "completeness": "complete"}
    require(pair[side] == expected_pair_side, "Pair text or publication identity differs")
    tags = xml["statistics"]["tag_counts"]
    expected_counts = {"elements": len(by_path), "source_text_chars": xml["statistics"]["decoded_characters"],
                       "comments_ignored": len(xml["comments"]), "segments": len(expected),
                       "sections": tags.get("Section", 0), "definitions": tags.get("Definition", 0),
                       "preambles": 0, "schedules": 0, "page_breaks": 0,
                       "canonical_text_chars": len(canonical), "empty_preamble_markers": 0,
                       "generated_structure_segments": metrics["generated_structure_segments"], "clauses": 0, "continued_definitions": 0}
    require(metadata["counts"] == expected_counts, "Extraction counts differ from whole source inventory")
    expected_outcome = {"unicode_codepoints": len(canonical), "source_text_codepoints": metrics["source_text_codepoints"],
                        "segments": len(expected), "generated_structure_segments": metrics["generated_structure_segments"],
                        "source_sha256": xml["sha256"], "canonical_text_sha256": digest(raw_text)}
    require(outcome == expected_outcome, "Outcome document metrics differ")
    return {"side": side, "pass": True, "checks": {
        "exact_source_wording_and_inline_adjacency": True, "source_order_and_roles": True,
        "complete_rendered_block_ancestry": True, "generated_markers_and_heading_levels": True,
        "canonical_offsets_and_separators": True, "whole_xml_omission_accounting": True,
        "raw_source_and_publication_bindings": True, "publication_title_evidence_and_xml_agreement": True,
    }, "metrics": metrics, "source_xml_sha256": xml["sha256"], "canonical_text_sha256": digest(raw_text),
        "omitted_publication_metadata": omitted, "title_review": title_review}


def compute_review():
    require(digest(read_regular(INVENTORY)) == INVENTORY_SHA256, "Source-first inventory seal differs")
    inventory = read_json(INVENTORY)
    require(inventory["output_access_at_sealing"] is False and inventory["production_code_access_at_sealing"] is False,
            "Source-first attestation differs")
    require(inventory["code_bindings"] == code_bindings(), "Independent source builder/parser hashes differ")
    facts = build_source_facts()
    require(facts == inventory["source_facts"], "Raw sources/manifests no longer match sealed inventory")
    run = read_json(CORPUS / "run.json")
    summary = read_json(CORPUS / "summary.json")
    require(summary["run_sha256"] == object_hash(run), "Summary canonical run binding differs")
    require(run["selection"]["sha256"] == facts["selection_sha256"] == summary["selection"]["sha256"], "Run selection differs")
    require(run["execution"] == summary["execution"] and run["execution_commit"] == summary["execution_commit"], "Execution records differ")
    require(summary["semantic_accuracy_measured"] is False and summary["model_api_calls"] == 0, "Summary scope differs")
    summary_cases = {case["case_id"]: case for case in summary["case_results"]}
    reviewed = []
    files = [binding(CORPUS / name) for name in ("selection.json", "run.json", "summary.json")]
    statuses = {"1.1": {}, "1.2": {}}
    for case in facts["cases"]:
        cid = case["case_id"]
        outcome_file = CORPUS / "results" / cid / "outcome.json"
        outcome = read_json(outcome_file)
        require(outcome == summary_cases[cid], "Summary does not reproduce the retained case outcome")
        require(run["outcomes"][cid] == {"path": f"results/{cid}/outcome.json", "sha256": digest(read_regular(outcome_file))}, "Run outcome binding differs")
        files.append(binding(outcome_file))
        acquisition = outcome["source_acquisition"]
        require(acquisition["manifest"] == {"path": f"evaluation_sources/{cid}/manifest.json", "sha256": case["manifest_sha256"]}, "Outcome acquisition binding differs")
        require(acquisition["status"] == case["acquisition_status"] and acquisition["network_requests"] == case["network_requests_as_recorded"], "Outcome acquisition counts/status differ")
        require(outcome["selection"]["sha256"] == facts["selection_sha256"] and outcome["split"] == "post_freeze_evaluation", "Outcome split/selection differs")
        require(outcome["execution"]["frozen"] is True and outcome["execution"]["execution_commit"] == run["execution_commit"] and outcome["execution"]["freeze"] == run["execution"], "Outcome freeze binding differs")
        require(outcome["network_calls_during_extraction"] == 0 and outcome["model_api_calls"] == 0, "Unexpected calls recorded")
        row = {"case_id": cid, "bill_number": case["bill_number"], "acquisition_status": case["acquisition_status"],
               "profile_statuses": {}, "retention_pass": None, "documents": [], "reasons": {}}
        for profile in ("1.1", "1.2"):
            result = outcome["profiles"][profile]
            status = result["status"]
            require(status in {"available", "rejected", "unavailable"}, "Unknown extraction status")
            statuses[profile][cid] = status
            row["profile_statuses"][profile] = status
            row["reasons"][profile] = result["reason"]
            if status != "available":
                require(result["documents"] is None and result["bundle"] is None, "Unsuccessful outcome carries a successful bundle")
                require((case["acquisition_status"] != "downloaded") == (status == "unavailable"), "Unavailable source/outcome classification differs")
                continue
            require(case["acquisition_status"] == "downloaded", "Successful outcome lacks both publications")
            bundle = result["bundle"]
            require(bundle["directory"] == profile + "/bundle", "Unexpected bundle path")
            folder = outcome_file.parent / profile / "bundle"
            expected_names = {"manifest.json", "pair.json"} | {f"{prefix}/{side}.{ext}" for side in ("old", "new") for prefix, ext in (("extraction", "json"), ("text", "txt"), ("sources", "html"), ("sources", "xml"))}
            require(set(bundle["files"]) == expected_names, "Bundle file inventory differs")
            require({path.relative_to(folder).as_posix() for path in folder.rglob("*") if path.is_file()} == expected_names, "Bundle contains unrecorded or missing files")
            for name, record in sorted(bundle["files"].items()):
                entry = binding(folder / name)
                require({key: entry[key] for key in ("sha256", "bytes")} == record, "Outcome bundle file binding differs")
                files.append(entry)
            manifest, pair = read_json(folder / "manifest.json"), read_json(folder / "pair.json")
            require(object_hash(manifest) == bundle["manifest_sha256"] and object_hash(pair) == bundle["pair_sha256"] == manifest["pair_sha256"], "Canonical object hashes differ")
            if profile == "1.2":
                require(manifest["identity"] == {"parliament": 44, "session": 1, "bill_number": case["bill_number"], "language": "en"}, "Bundle identity differs")
                require(pair["scope"]["kind"] == "full_bill" and pair["comparison_type"] == "bill_versions", "Pair scope/type differs")
                row["documents"] = [verify_document(case, side, folder, manifest, pair, result["documents"][side]) for side in ("old", "new")]
                row["retention_pass"] = all(document["pass"] for document in row["documents"])
        reviewed.append(row)
    split = summary["splits"]["post_freeze_evaluation"]
    require(split["selected_pairs"] == 6 and split["complete_source_pairs"] == 5 and split["incomplete_source_pairs"] == 1 and split["missing_source_attempts"] == 0, "Evaluation acquisition denominator differs")
    coverage = {}
    for profile, cases in statuses.items():
        counts = Counter(cases.values())
        aggregate = split["profiles"][profile]
        require(aggregate["case_statuses"] == cases, "Summary case statuses differ")
        require(all(aggregate[status + "_pairs"] == counts[status] for status in ("available", "rejected", "unavailable")), "Summary profile totals differ")
        require(aggregate["pair_coverage"]["numerator"] == counts["available"] and aggregate["pair_coverage"]["denominator"] == 6, "Summary coverage denominator differs")
        coverage[profile] = {"available_pairs": counts["available"], "rejected_pairs": counts["rejected"], "unavailable_pairs": counts["unavailable"], "selected_pairs": 6}
    documents = [document for case in reviewed for document in case["documents"]]
    totals = {key: sum(doc["metrics"][key] for doc in documents) for key in documents[0]["metrics"] if key != "node_dispositions"}
    all_tags = Counter()
    for case in facts["cases"]:
        for side in case["sources"].values():
            if side["xml"]:
                all_tags.update(side["xml"]["statistics"]["tag_counts"])
    return {
        "source_inventory": binding(INVENTORY), "source_inventory_commit_as_reported": SEAL_COMMIT_AS_REPORTED,
        "source_builder_bindings": code_bindings(), "checker": binding(Path(__file__).resolve()),
        "execution_commit_as_recorded": run["execution_commit"], "execution_record_binding_as_recorded": run["execution"],
        "source_statistics": facts["statistics"], "profile_coverage": coverage,
        "reviewed_profile": "1.2", "retention_passed_pairs": sum(case["retention_pass"] is True for case in reviewed),
        "retention_unscored_pairs": sum(case["retention_pass"] is None for case in reviewed),
        "reviewed_documents": len(documents), "reviewed_document_totals": totals,
        "fresh_source_shape_counts": {"ContinuedDefinition": all_tags["ContinuedDefinition"], "Clause": all_tags["Clause"]},
        "cases": reviewed, "bound_files": files,
        "limitations": [
            "Source facts were inventoried before output access and committed before comparison; this is procedural assistant separation, not independent human qualification.",
            "The six identifiers form a small purposive sample, not a representative or randomly sampled benchmark.",
            "Only four successful profile 1.2 publications receive source-retention review. Rejected and unavailable pairs receive null, not a retention pass or a no-change conclusion.",
            "Profile 1.1 outcomes and bundle bytes are bound for denominator consistency; this review does not separately score their source retention.",
            "No ContinuedDefinition or Clause occurs in any of the eleven fresh XML sources. Neither form receives independent fresh-source qualification here.",
            "All four successful publications use named title selectors. The fresh retention passes do not qualify the legacy title-table path.",
            "Exact wording means XML-decoded logical text; publication metadata omissions are explicit. No claim is made about page layout, visual emphasis or browser visibility.",
            "The checker makes no network or model calls and imports no production code. It verifies retained consistency, not current law, legal effect, retrieval authenticity, semantic accuracy or a general adversarial resistance rate.",
            "Git commit identifiers and retrieval timestamps are recorded procedural evidence; this independent checker does not authenticate those events or re-run the protected production extractor.",
        ],
    }


def render_markdown(report):
    data = report["review"]
    lines = ["# Profile 1.2: independent evaluation retention review", "",
             "**Two of six selected pairs have successful extraction and pass this source-retention review.** Three pairs were rejected and one was unavailable; those four pairs remain unscored. Both profiles 1.1 and 1.2 extracted the same two pairs in this fresh evaluation.", "",
             "The source-only inventory was sealed before output access, then committed before comparison. This is an independently executed assistant review, not independent human qualification.", "",
             "| Bill | Profile 1.1 | Profile 1.2 | Retention review |", "|---|---|---|---|"]
    for case in data["cases"]:
        lines.append(f"| {case['bill_number']} | {case['profile_statuses']['1.1']} | {case['profile_statuses']['1.2']} | {'Pass: both publications' if case['retention_pass'] else 'Unscored'} |")
    totals = data["reviewed_document_totals"]
    lines += ["", "## What was checked", "",
              f"The four successful publications contain {totals['xml_elements']} XML elements. The comparison checks all {totals['source_segments']} source-text segments ({totals['source_text_codepoints']:,} code points), all {totals['rendered_blocks']} rendered blocks, all {totals['generated_structure_segments']} generated structural segments, and {totals['heading_levels']} heading-level markers. Expected events come from the sealed source tree. Exact event equality checks wording, inline adjacency, source roles, order, complete ancestry, generated attribution and offsets; the complete canonical text and separators are then compared byte-for-byte.", "",
              "Every source element is accounted for exactly once as a rendered block, inline content, or an explicitly listed publication-metadata omission. The checker also binds raw sources and acquisition records, bundle inventories, canonical hashes, pair text and identity, XML stage/date metadata, recorded outcomes, and the six-case summary denominator.", "",
              "Publication titles are checked against both original HTML contexts and XML Identification/LongTitle using only whitespace collapse and U+2019-to-ASCII-apostrophe normalization. Source strings remain exact. For C-280 the general display title differs from the publication long title; the two remain separately represented. All successful examples use the named cover/body title selectors.", "",
              "## Unscored cases", ""]
    for case in data["cases"]:
        if case["retention_pass"] is None:
            lines.append(f"- **{case['bill_number']}:** {case['reasons']['1.2']}")
    lines += ["", "C-318's later-publication request returned HTTP 302 and was refused without following the redirect. Its retained first-reading HTML/XML remain in the inventory; no replacement case was used.", "",
              "## Bounds of the result", ""]
    lines += ["- " + limitation for limitation in data["limitations"]]
    lines += ["", "## Reproduce without writes", "", "```sh",
              "python -B benchmarks/extraction-1.2-2026-12-02/retention_review/evaluation_verify_retention.py", "```", "",
              "Default replay rejects filesystem writes and network/process activity. It regenerates the review in memory and checks the retained JSON and Markdown; report creation requires the explicit initial `--write-review` option and exclusive new-file creation.", "",
              f"Source inventory SHA-256: `{INVENTORY_SHA256}`.", "",
              f"Inventory commit as reported before output authorization: `{SEAL_COMMIT_AS_REPORTED}`.", "",
              f"Review recorded at: `{report['recorded_at_utc']}`.", ""]
    return "\n".join(lines)


def install_io_guard(allow_report_creation):
    permitted = {str(REPORT), str(MARKDOWN)} if allow_report_creation else set()
    write_flags = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND

    def audit(event, args):
        if event.startswith(("socket.", "urllib.")) or event in {"subprocess.Popen", "os.system", "os.exec", "os.posix_spawn"}:
            raise PermissionError("Independent retention replay forbids network/process activity")
        if event == "open":
            path, mode, flags = args
            writable = bool((flags or 0) & write_flags) or (isinstance(mode, str) and any(char in mode for char in "wax+"))
            if writable and str(path) not in permitted:
                raise PermissionError("Independent retention replay is read-only")
        if event in {"os.remove", "os.rename", "os.mkdir", "os.rmdir", "os.link", "os.symlink", "os.chmod", "os.truncate", "os.utime"}:
            raise PermissionError("Independent retention replay forbids filesystem mutation")
    sys.addaudithook(audit)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write-review", action="store_true")
    args = parser.parse_args()
    install_io_guard(args.write_review)
    computed = compute_review()
    if args.write_review:
        require(not REPORT.exists() and not MARKDOWN.exists(), "Review files already exist; no overwrite is permitted")
        report = {"schema_version": "1.0", "kind": "independent_evaluation_retention_review",
                  "recorded_at_utc": datetime.now(timezone.utc).isoformat(), "review": computed}
        markdown = render_markdown(report).encode("utf-8")
        report["markdown_sha256"] = digest(markdown)
        with MARKDOWN.open("xb") as stream:
            stream.write(markdown)
        with REPORT.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.write("\n")
    else:
        report = read_json(REPORT)
        require(report["kind"] == "independent_evaluation_retention_review" and report["review"] == computed,
                "Retained review differs from independent replay")
        markdown = read_regular(MARKDOWN)
        require(markdown == render_markdown(report).encode("utf-8") and digest(markdown) == report["markdown_sha256"],
                "Retained Markdown report differs")
    print(json.dumps({"verified": True, "mode": "initial_report_creation" if args.write_review else "read_only",
                      "inventory_sha256": INVENTORY_SHA256, "report_sha256": digest(read_regular(REPORT)),
                      "markdown_sha256": digest(read_regular(MARKDOWN)), "reviewed_pairs": computed["retention_passed_pairs"],
                      "unscored_pairs": computed["retention_unscored_pairs"], "reviewed_documents": computed["reviewed_documents"],
                      "profile_coverage": computed["profile_coverage"], "metrics": computed["reviewed_document_totals"]}))


if __name__ == "__main__":
    main()
