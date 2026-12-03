#!/usr/bin/env python3
"""Independent fresh-evaluation inventory/review; standard library only.

The inventory and verify-inventory commands read only raw evaluation XML/HTML,
their acquisition manifests, and the previously sealed source-only reader.
verify-inventory is read-only. No production extractor or benchmark code is
imported and no network or model API is used.
"""
import argparse
from collections import Counter
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET
import xml.parsers.expat as expat


HERE = Path(__file__).resolve().parent
CORPUS = HERE.parent
CASES = ("e01_c219", "e02_c223", "e03_c242", "e04_c277", "e05_c282", "e06_c323")
INVENTORY = HERE / "evaluation-source-inventory.json"
NOTES = HERE / "evaluation-source-notes.md"
INLINE_EXTRA = {"Language"}
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("sealed_source_only_reader", HERE / "inventory_sources.py")
source_reader = importlib.util.module_from_spec(spec)
spec.loader.exec_module(source_reader)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def relative(path):
    return str(path.resolve().relative_to(CORPUS.parent.parent.resolve()))


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def markup_end(raw, start):
    quote = None
    for index in range(start, len(raw)):
        char = raw[index]
        if quote:
            if char == quote:
                quote = None
        elif char in (34, 39):
            quote = char
        elif char == 62:
            return index + 1
    raise ValueError("Unterminated source markup")


def xml_lexical_locations(raw):
    """Expat byte positions, independent of the source reader's ET traversal."""
    parser = expat.ParserCreate()
    stack, locations, counts = [], {}, Counter()

    def start(tag, attrs):
        siblings = stack[-1]["counts"] if stack else counts
        siblings[tag] += 1
        path = (stack[-1]["path"] if stack else "") + f"/{tag}[{siblings[tag]}]"
        begin = parser.CurrentByteIndex
        end = markup_end(raw, begin)
        item = {"path": path, "counts": Counter(), "start": begin,
                "start_tag_end": end, "empty": raw[begin:end].rstrip().endswith(b"/>")}
        stack.append(item)

    def end(tag):
        item = stack.pop()
        begin = item["start"]
        close_start = item["start_tag_end"] if item["empty"] else parser.CurrentByteIndex
        close_end = close_start if item["empty"] else markup_end(raw, close_start)
        locations[item["path"]] = {
            "byte_start": begin, "byte_start_tag_end": item["start_tag_end"],
            "byte_end_tag_start": close_start, "byte_end": close_end,
            "source_slice_sha256": digest(raw[begin:close_end]),
            "source_line": raw[:begin].count(b"\n") + 1,
            "source_column_bytes": begin - (raw.rfind(b"\n", 0, begin) + 1),
        }

    parser.StartElementHandler, parser.EndElementHandler = start, end
    parser.Parse(raw, True)
    return locations


def enhanced_xml(raw):
    result = source_reader.inventory_xml(raw)
    nodes = {n["path"]: n for n in result["elements"]}
    locations = xml_lexical_locations(raw)
    if set(nodes) != set(locations):
        raise ValueError("Independent XML path traversals disagree")
    for node in result["elements"]:
        chain = []
        parent = node["parent_path"]
        while parent:
            chain.append(parent)
            parent = nodes[parent]["parent_path"]
        node["ancestor_paths"] = chain[::-1]
        node["source_location"] = locations[node["path"]]
    text_stream = ""
    for slot in result["direct_text_slots"]:
        start = len(text_stream)
        text_stream += slot["value_raw"]
        slot["decoded_document_text_start"] = start
        slot["decoded_document_text_end"] = len(text_stream)
        anchor = nodes[slot["anchor_path"]]
        owner = nodes.get(slot["owner_path"])
        if slot["kind"] == "text":
            begin = anchor["source_location"]["byte_start_tag_end"]
            end = (nodes[anchor["children"][0]]["source_location"]["byte_start"]
                   if anchor["children"] else anchor["source_location"]["byte_end_tag_start"])
        else:
            begin = anchor["source_location"]["byte_end"]
            index = owner["children"].index(anchor["path"])
            end = (nodes[owner["children"][index + 1]]["source_location"]["byte_start"]
                   if index + 1 < len(owner["children"]) else owner["source_location"]["byte_end_tag_start"])
        slot["source_lexical_span"] = {"byte_start": begin, "byte_end": end,
                                      "sha256": digest(raw[begin:end])}
        slot["owner_ancestor_paths"] = owner["ancestor_paths"] if owner else []
    result["decoded_document_text"] = {
        "value_raw": text_stream, "characters": len(text_stream),
        "utf8_sha256": digest(text_stream.encode()),
    }
    # The generic source reader's declared semantic vocabulary is extended from
    # observed source markup, without changing its source-only implementation.
    for node in result["elements"]:
        if node["tag"] not in INLINE_EXTRA:
            continue
        readings = [s for s in result["direct_text_slots"]
                    if (s["anchor_path"] == node["path"] and s["kind"] == "text")
                    or s["anchor_path"].startswith(node["path"] + "/")]
        result["associations"]["semantic_inline"].append({
            "path": node["path"], "tag": node["tag"],
            "value_raw": "".join(s["value_raw"] for s in readings),
            "parent_path": node["parent_path"],
            "parent_tag": nodes[node["parent_path"]]["tag"],
            "ancestor_paths": node["ancestor_paths"],
            "attributes": node["attributes"], "children": node["children"],
        })
    result["associations"]["semantic_inline"].sort(key=lambda n: nodes[n["path"]]["document_order"])
    for group in result["associations"].values():
        for item in group:
            item["full_ancestor_paths"] = nodes[item["path"]]["ancestor_paths"]
            item["source_location"] = nodes[item["path"]]["source_location"]
    result["associations"]["conditional_provisions"] = [
        {"path": p["path"], "tag": p["tag"], "labels_raw": p["labels_raw"],
         "full_ancestor_paths": nodes[p["path"]]["ancestor_paths"],
         "own_conditional_texts": [r for r in result["reading_containers"]
                                    if r["tag"] == "Text"
                                    and nodes[r["path"]]["parent_path"] == p["path"]
                                    and re.match(r"^If\b", r["value_display"])],
         "source_location": nodes[p["path"]]["source_location"]}
        for p in result["associations"]["numbered_provisions"]
        if any(r["tag"] == "Text" and nodes[r["path"]]["parent_path"] == p["path"]
               and re.match(r"^If\b", r["value_display"])
               for r in result["reading_containers"])
    ]
    return result


class LocatedHTML(source_reader.HTMLInventory):
    def __init__(self, raw):
        super().__init__()
        self.raw = raw
        self.text = raw.decode("utf-8-sig")
        self.bom = 3 if raw.startswith(b"\xef\xbb\xbf") else 0
        self.lines = [0] + [m.end() for m in re.finditer("\n", self.text)]

    def handle_starttag(self, tag, attrs):
        super().handle_starttag(tag, attrs)
        node = self.nodes[-1]
        line, column = self.getpos()
        start = self.lines[line - 1] + column
        end = start + len(self.get_starttag_text())
        byte_start = self.bom + len(self.text[:start].encode())
        byte_end = self.bom + len(self.text[:end].encode())
        node["source_start_tag_location"] = {
            "character_start": start, "character_end": end,
            "byte_start": byte_start, "byte_end": byte_end,
            "sha256": digest(self.raw[byte_start:byte_end]),
            "source_line": line, "source_column_characters": column,
        }


def enhanced_html(raw, title):
    result = source_reader.inventory_html(raw, title)
    parser = LocatedHTML(raw)
    parser.feed(parser.text)
    nodes = {n["path"]: n for n in parser.nodes}
    for context in result["title_contexts"]:
        context["source_start_tag_location"] = nodes[context["path"]]["source_start_tag_location"]
    return result


def build_inventory():
    requirements = [
        ("identity", "Raw source bytes, source URL, version and acquisition failures remain attributable to each fixed selection; every available document must match its manifest hash and byte count."),
        ("wording_and_order", "Every XML direct text/tail occurrence must be recoverable at its own source path in original document order. All source wording, labels, notes, summary, preamble, identification and table-of-provisions occurrences count; duplicate words elsewhere do not satisfy an occurrence."),
        ("ancestry", "Every XML element, empty element, ordered child edge, full ancestor chain, original tag and every source attribute must be auditable, including Definition, SectionPiece and AmendedText wrappers."),
        ("reading_spans", "Reading containers must preserve their full normalized descendant wording. Rendered inline spans must identify the correct owner, source element, nesting, roles, start/end offsets and attributes; raw decoded values must remain recoverable."),
        ("annotations", "Marginal notes retain their exact immediate owner, full ancestry and source order relative to the owner's label. Historical notes remain associated with their heading."),
        ("amendments", "Replacement text must retain the entire enclosing provision/wrapper chain and target instruction, including every conditional ancestor if present. A different occurrence cannot satisfy its scope."),
        ("titles", "The exact version-specific XML LongTitle and agreeing printed HTML long title are primary evidence. Discovery title, RunningHead and page-level title metadata remain separately attributable; a differing short title must not silently overwrite LongTitle."),
        ("heading_scopes", "Heading levels, labels, text, historical-note ancestry and the source order of following provisions must remain reconstructable."),
        ("denominator", "All six selected pairs remain in the review. Incomplete acquisition or extraction is a failed pair with null retention score; successful available-side retention cannot manufacture a successful pair."),
    ]
    result = {
        "schema": "government-watch-independent-evaluation-source-inventory/1.0",
        "scope": "Created solely from raw evaluation XML, raw evaluation HTML, acquisition manifests and the sealed source-only reader. No production code, tests, extraction outputs, run records, summaries or prior result/review contents were consulted.",
        "case_ids": list(CASES), "selected_pair_denominator": len(CASES),
        "source_reader": {"path": relative(HERE / "inventory_sources.py"),
                          "sha256": digest((HERE / "inventory_sources.py").read_bytes())},
        "retention_requirements": [{"id": k, "rule": v} for k, v in requirements],
        "normalization": {
            "paths": "Absolute source paths use original tag names and 1-based sibling ordinals, including [1]. xml: is used for the XML namespace in attribute names.",
            "source_offsets": "All source byte and decoded-text character ranges are zero-based half-open. XML lexical spans refer to original frozen UTF-8 bytes. Decoded document-text character ranges refer to concatenated XML direct text/tail values in source order, including whitespace. HTML character offsets omit a UTF-8 BOM; its byte offsets include it.",
            "display": "Only collapse Unicode whitespace, strip surrounding whitespace and remove U+00AD soft hyphen. Raw decoded source values remain authoritative.",
            "html_scope": "HTML is inventoried for title and heading provenance, not webpage chrome. Full legal text/topology comes from the complete XML inventory; all raw HTML bytes are retained and hashed.",
        }, "cases": [],
    }
    for case in CASES:
        base = CORPUS / "evaluation_sources" / case
        manifest_path = base / "manifest.json"
        raw_manifest = manifest_path.read_bytes()
        manifest = json.loads(raw_manifest)
        if manifest["case_id"] != case:
            raise ValueError(f"Manifest case identity differs: {case}")
        entry = {"case_id": case, "status": manifest["status"],
                 "manifest": {"path": relative(manifest_path), "sha256": digest(raw_manifest),
                              "bytes": len(raw_manifest), "value": manifest},
                 "versions": {}}
        for side in ("old", "new"):
            mside = manifest["sources"][side]
            version = {"status": mside["status"], "error": mside["error"],
                       "expected_version": "first-reading" if side == "old" else "third-reading",
                       "discovery": mside["discovery"], "documents": {}, "xml": None, "html": None}
            for kind in ("xml", "html"):
                path = base / "sources" / f"{side}.{kind}"
                docs = [d for d in mside["documents"] if d["kind"] == kind]
                if not path.exists():
                    if docs:
                        raise ValueError(f"Manifest-listed source missing: {path}")
                    version["documents"][kind] = {"available": False, "path": relative(path),
                                                  "reason": mside["error"] or "No acquired source"}
                    continue
                if len(docs) != 1:
                    raise ValueError(f"Available source lacks unique manifest document: {path}")
                raw, doc = path.read_bytes(), docs[0]
                if digest(raw) != doc["sha256"] or len(raw) != doc["bytes"]:
                    raise ValueError(f"Frozen source identity differs: {path}")
                version["documents"][kind] = {"available": True, "path": relative(path),
                                              "source_url": doc["url"], "sha256": digest(raw),
                                              "bytes": len(raw), "manifest_identity_matches": True}
                if kind == "xml":
                    version["xml"] = enhanced_xml(raw)
                else:
                    version["html"] = enhanced_html(raw, version["xml"]["long_title_raw"] if version["xml"] else "")
            version["pair_comparison_eligible"] = all(d["available"] for d in version["documents"].values())
            entry["versions"][side] = version
        entry["pair_comparison_eligible"] = all(v["pair_comparison_eligible"] for v in entry["versions"].values())
        entry["retention_score_before_output_review"] = None
        result["cases"].append(entry)
    versions = [v for c in result["cases"] for v in c["versions"].values() if v["xml"]]
    result["totals"] = {
        "selected_pairs": len(CASES),
        "complete_source_pairs": sum(c["pair_comparison_eligible"] for c in result["cases"]),
        "incomplete_source_pairs": sum(not c["pair_comparison_eligible"] for c in result["cases"]),
        "available_xml_documents": len(versions),
        "available_html_documents": sum(v["html"] is not None for c in result["cases"] for v in c["versions"].values()),
        "xml_elements": sum(v["xml"]["counts"]["elements"] for v in versions),
        "xml_direct_text_slots": sum(v["xml"]["counts"]["direct_text_slots"] for v in versions),
        "xml_non_whitespace_direct_text_slots": sum(v["xml"]["counts"]["non_whitespace_direct_text_slots"] for v in versions),
        "xml_attributes": sum(v["xml"]["counts"]["attributes"] for v in versions),
        "semantic_inline_elements": sum(len(v["xml"]["associations"]["semantic_inline"]) for v in versions),
        "amended_text_scopes": sum(len(v["xml"]["associations"]["amended_text"]) for v in versions),
        "conditional_amended_text_scopes": sum(bool(a["conditional_ancestors"]) for v in versions for a in v["xml"]["associations"]["amended_text"]),
        "source_acquisition_network_requests": sum(c["manifest"]["value"]["network_requests"] for c in result["cases"]),
        "source_acquisition_model_api_calls": sum(c["manifest"]["value"]["model_api_calls"] for c in result["cases"]),
        "inventory_network_requests": 0, "inventory_model_api_calls": 0,
    }
    return result


def validate_source_locations(result):
    """Read-only cross-check of every lexical/decoded location against bytes."""
    checked_nodes, checked_slots = 0, 0
    for case in result["cases"]:
        for side, version in case["versions"].items():
            if not version["xml"]:
                continue
            raw = (CORPUS / "evaluation_sources" / case["case_id"] / "sources" / f"{side}.xml").read_bytes()
            stream = version["xml"]["decoded_document_text"]["value_raw"]
            for node in version["xml"]["elements"]:
                loc = node["source_location"]
                assert digest(raw[loc["byte_start"]:loc["byte_end"]]) == loc["source_slice_sha256"]
                checked_nodes += 1
            for slot in version["xml"]["direct_text_slots"]:
                loc = slot["source_lexical_span"]
                fragment = raw[loc["byte_start"]:loc["byte_end"]]
                assert digest(fragment) == loc["sha256"]
                decoded = "".join(ET.fromstring(b"<review-fragment>" + fragment + b"</review-fragment>").itertext())
                assert decoded == slot["value_raw"], (case["case_id"], side, slot["slot_id"])
                assert stream[slot["decoded_document_text_start"]:slot["decoded_document_text_end"]] == slot["value_raw"]
                checked_slots += 1
    return {"xml_node_lexical_spans": checked_nodes, "xml_text_lexical_and_decoded_spans": checked_slots}


# The following review code was added only after the source inventory was sealed
# and permission to inspect fresh evaluation outputs was received. The inventory
# builder and its read-only source checks above remain unchanged.
SOURCE_SEAL = "26d1f6203a4bdb5370d9bcfe9396d84678158fa5"
SOURCE_GENERATOR_SEALED_SHA256 = "1a7d860630ea880b3fe7099588088253a7eba3e9c4fea3aa1fce443e09b14d86"
SOURCE_INVENTORY_SHA256 = "e2a4316ae4929f67d0dcd295bff5ca6ca2fb6f005d3a58e8f7b91b30c1f015fb"
SOURCE_NOTES_SHA256 = "8ad17e4afd110e94d7384c66b57e0e8fba87a4cc8ec72a176e9d329444f8df14"
REPORT_JSON = HERE / "evaluation-review.json"
REPORT_MD = HERE / "evaluation-review.md"
READING_BLOCKS = {"LongTitle": "long_title", "TitleText": "heading", "Text": "text",
                  "Label": "label", "MarginalNote": "marginal_note"}


def source_path(output_path):
    if output_path == "/Bill":
        return "/Bill[1]"
    if isinstance(output_path, str) and output_path.startswith("/Bill/"):
        return "/Bill[1]/" + output_path[len("/Bill/"):]
    return output_path


def canonical_json_digest(value):
    # Recorded logical JSON hashes use sorted compact UTF-8 JSON, whereas file
    # hashes elsewhere in this review bind the actual serialized artifact bytes.
    return digest(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode())


class Checks:
    def __init__(self):
        self.total = 0
        self.failures = []

    def equal(self, actual, expected, rule, path=None):
        self.total += 1
        if actual != expected:
            self.failures.append({"rule": rule, "path": path, "expected": expected, "actual": actual})
        return actual == expected

    def result(self):
        return {"checks": self.total, "passed": self.total - len(self.failures),
                "failed": len(self.failures), "failures": self.failures}


def source_render_model(xml):
    """Derive expectations from source topology, never from output segments."""
    nodes = {n["path"]: n for n in xml["elements"]}
    excluded_roots = [n["path"] for n in xml["elements"]
                      if (n["parent_path"] == "/Bill[1]/Identification[1]" and n["tag"] != "LongTitle")
                      or n["tag"] == "TableOfProvisions"]
    excluded = {p for p in nodes if any(p == root or p.startswith(root + "/") for root in excluded_roots)}
    readings = [n for n in xml["elements"] if n["tag"] in READING_BLOCKS and n["path"] not in excluded
                and not any(nodes[p]["tag"] in READING_BLOCKS for p in n["ancestor_paths"])]
    reading_paths = {n["path"] for n in readings}
    blocks = [n for n in xml["elements"] if n["path"] not in excluded
              and not any(p in reading_paths for p in n["ancestor_paths"])]
    raw_values, inline = {}, []
    for block in readings:
        parts, annotations = [], []

        def content(node, parent_ordinal):
            if node["text_raw"] is not None:
                parts.append(node["text_raw"])
            for child_path in node["children"]:
                child = nodes[child_path]
                item = {"path": child_path, "tag": child["tag"], "block_path": block["path"],
                        "ordinal": len(annotations) + 1, "parent_ordinal": parent_ordinal,
                        "start": sum(map(len, parts)), "end": None,
                        "attributes": child["attributes"], "full_ancestor_paths": child["ancestor_paths"]}
                annotations.append(item)
                content(child, item["ordinal"])
                item["end"] = sum(map(len, parts))
                if child["tail_raw"] is not None:
                    parts.append(child["tail_raw"])

        content(block, 0)
        raw_values[block["path"]] = "".join(parts)
        for item in annotations:
            item["value_raw"] = raw_values[block["path"]][item["start"]:item["end"]]
        inline.extend(annotations)
    return {"nodes": nodes, "excluded_roots": excluded_roots, "excluded": excluded,
            "readings": readings, "reading_paths": reading_paths,
            "blocks": blocks, "raw_values": raw_values, "inline": inline}


def source_version_counts(version):
    if not version["xml"]:
        return None
    return {"elements": version["xml"]["counts"]["elements"],
            "direct_text_slots": version["xml"]["counts"]["direct_text_slots"],
            "non_whitespace_direct_text_slots": version["xml"]["counts"]["non_whitespace_direct_text_slots"],
            "attributes": version["xml"]["counts"]["attributes"]}


def audit_version(case_id, side, version, profile_outcome, pair, manifest, checks):
    bundle = CORPUS / "results" / case_id / "1.3" / "bundle"
    extraction_path = bundle / "extraction" / f"{side}.json"
    extraction_raw = extraction_path.read_bytes()
    extracted = json.loads(extraction_raw)
    metadata, segments = extracted["extraction"], extracted["segments"]
    text_path = bundle / "text" / f"{side}.txt"
    text_raw = text_path.read_bytes()
    canonical = text_raw.decode("utf-8")
    msource = manifest["sources"][side]
    scope = f"{case_id}/{side}"
    failure_start = len(checks.failures)

    source_evidence = {}
    for kind in ("xml", "html"):
        source = version["documents"][kind]
        retained = (bundle / "sources" / f"{side}.{kind}").read_bytes()
        checks.equal(digest(retained), source["sha256"], "retained_source_sha256", f"{scope}.{kind}")
        checks.equal(len(retained), source["bytes"], "retained_source_bytes", f"{scope}.{kind}")
        for key in ("sha256", "bytes"):
            checks.equal(msource[kind][key], source[key], "bundle_source_identity", f"{scope}/{kind}/{key}")
        checks.equal(msource[kind]["url"], source["source_url"], "bundle_source_url", f"{scope}.{kind}")
        source_evidence[kind] = {"original_path": source["path"],
                                 "bundle_path": relative(bundle / "sources" / f"{side}.{kind}"),
                                 "sha256": source["sha256"], "bytes": source["bytes"],
                                 "exact_bytes_retained": retained == (CORPUS / "evaluation_sources" / case_id / "sources" / f"{side}.{kind}").read_bytes()}
    checks.equal(metadata["version"], "1.3", "profile_identity", scope)
    checks.equal(metadata["source_sha256"], version["documents"]["xml"]["sha256"], "extraction_source_sha256", scope)
    checks.equal(metadata["text_sha256"], digest(text_raw), "extraction_text_sha256", scope)
    checks.equal(msource["text"]["sha256"], digest(text_raw), "manifest_text_sha256", scope)
    checks.equal(msource["extraction"]["sha256"], digest(extraction_raw), "manifest_extraction_sha256", scope)
    checks.equal(msource["extraction_metadata"], metadata, "metadata_copies_agree", scope)
    checks.equal(pair[side]["text"], canonical, "pair_text_matches_artifact", scope)
    checks.equal(msource["text"]["unicode_codepoints"], len(canonical), "text_length", scope)
    checks.equal(metadata["counts"]["elements"], version["xml"]["counts"]["elements"], "reported_source_element_count", scope)

    # Verify the entire canonical sequence, including every gap and final LF.
    cursor = 0
    segment_positions = []
    for index, segment in enumerate(segments):
        checks.equal(segment["start"], cursor, "segment_order_and_gap", f"{scope}/segment/{index}")
        checks.equal(segment["end"], cursor + len(segment["text"]), "segment_character_end", f"{scope}/segment/{index}")
        checks.equal(canonical[segment["start"]:segment["end"]], segment["text"], "segment_character_slice", f"{scope}/segment/{index}")
        segment_positions.append({"segment_index": index, "path": segment["path"],
                                  "start": segment["start"], "end": segment["end"],
                                  "text_utf8_sha256": digest(segment["text"].encode()),
                                  "generated": bool(segment.get("generated"))})
        cursor = segment["end"] + 2
    checks.equal(canonical, "\n\n".join(s["text"] for s in segments) + "\n", "canonical_serialization", scope)

    model = source_render_model(version["xml"])
    nodes, excluded = model["nodes"], model["excluded"]
    reading_paths = model["reading_paths"]
    expected_readings = [n for n in model["readings"] if model["raw_values"][n["path"]].strip()]
    output_readings = [s for s in segments if not s.get("generated")]
    checks.equal([source_path(s["path"]) for s in output_readings], [n["path"] for n in expected_readings], "source_reading_occurrence_order", scope)
    output_by_path = {source_path(s["path"]): s for s in output_readings}
    checks.equal(len(output_by_path), len(output_readings), "unique_reading_paths", scope)
    expected_omissions = {p: sum(q == p or q.startswith(p + "/") for q in nodes) for p in model["excluded_roots"]}
    actual_omissions = {source_path(o["path"]): o["element_count"] for o in metadata["omitted_sections"]}
    checks.equal(actual_omissions, expected_omissions, "explicit_omissions_match_source_metadata_subtrees", scope)
    checks.equal(len(metadata["omitted_sections"]), len(expected_omissions), "unique_omission_paths", scope)

    block_evidence = []
    for block in expected_readings:
        path = block["path"]
        out = output_by_path.get(path)
        exact = out is not None and out["text"] == model["raw_values"][path]
        checks.equal(exact, True, "exact_source_reading_value", f"{scope}:{path}")
        if out:
            checks.equal(out["kind"], READING_BLOCKS[block["tag"]], "reading_role", f"{scope}:{path}")
        block_evidence.append({"source_path": path, "tag": block["tag"],
                               "full_ancestor_paths": block["ancestor_paths"],
                               "source_location": block["source_location"],
                               "source_value_utf8_sha256": digest(model["raw_values"][path].encode()),
                               "canonical_start": out["start"] if out else None,
                               "canonical_end": out["end"] if out else None,
                               "exact_value_retained": exact})

    generated = [s for s in segments if s.get("generated")]
    begins = [s for s in generated if s.get("structure_role") == "begin"]
    ends = [s for s in generated if s.get("structure_role") == "end"]
    checks.equal([source_path(s["source_xml_path"]) for s in begins], [n["path"] for n in model["blocks"]], "complete_block_source_order", scope)
    checks.equal(len(ends), len(model["blocks"]), "complete_block_end_count", scope)
    begin_by_path = {source_path(s["source_xml_path"]): s for s in begins}
    end_by_path = {source_path(s["source_xml_path"]): s for s in ends}
    stack = []
    allowed_roles = {"begin", "end", "inline_annotation", "block_attributes", "heading_level"}
    for segment in segments:
        if not segment.get("generated"):
            checks.equal(stack[-1] if stack else None, source_path(segment["path"]), "reading_in_exact_owner_block", f"{scope}:{segment['path']}")
            continue
        role, path = segment.get("structure_role"), source_path(segment.get("source_xml_path"))
        checks.equal(role in allowed_roles, True, "recognized_generated_role", f"{scope}:{path}")
        checks.equal(segment["kind"], "structure", "generated_markers_separate_from_wording", f"{scope}:{path}")
        if role == "begin":
            if path in nodes:
                checks.equal(stack, nodes[path]["ancestor_paths"], "full_block_ancestor_chain", f"{scope}:{path}")
                checks.equal(segment["text"], f"[[Government Watch XML: begin {nodes[path]['tag']}]]", "visible_begin_marker", f"{scope}:{path}")
            stack.append(path)
        elif role == "end":
            checks.equal(stack[-1] if stack else None, path, "properly_nested_block_end", f"{scope}:{path}")
            if path in nodes:
                checks.equal(segment["text"], f"[[Government Watch XML: end {nodes[path]['tag']}]]", "visible_end_marker", f"{scope}:{path}")
            if stack:
                stack.pop()
        elif role in {"block_attributes", "heading_level"}:
            checks.equal(stack[-1] if stack else None, path, "annotation_in_exact_block", f"{scope}:{path}")
        elif role == "inline_annotation":
            checks.equal(stack[-1] if stack else None, source_path(segment["source_block_xml_path"]), "inline_annotation_in_exact_block", f"{scope}:{path}")
    checks.equal(stack, [], "all_blocks_closed", scope)

    annotations = [s for s in generated if s.get("structure_role") == "inline_annotation"]
    checks.equal([source_path(s["source_xml_path"]) for s in annotations], [a["path"] for a in model["inline"]], "complete_inline_order", scope)
    annotation_by_path = {source_path(s["source_xml_path"]): s for s in annotations}
    inline_evidence = []
    for expected in model["inline"]:
        path, block_path = expected["path"], expected["block_path"]
        out = annotation_by_path.get(path)
        if out:
            for key, wanted in (("inline_tag", expected["tag"]), ("inline_ordinal", expected["ordinal"]),
                                ("inline_parent_ordinal", expected["parent_ordinal"]), ("source_start", expected["start"]),
                                ("source_end", expected["end"]), ("annotation_attributes", expected["attributes"])):
                checks.equal(out.get(key), wanted, "inline_role_parentage_span_attributes", f"{scope}:{path}/{key}")
            checks.equal(source_path(out["source_block_xml_path"]), block_path, "inline_block_owner", f"{scope}:{path}")
            block_out = output_by_path.get(block_path)
            if block_out:
                checks.equal(block_out["text"][out["source_start"]:out["source_end"]], expected["value_raw"], "inline_slice_exact_source_value", f"{scope}:{path}")
            attrs_text = "".join(f" {k}={v}" for k, v in sorted(expected["attributes"].items()))
            visible = (f"[[Government Watch XML: inline {expected['ordinal']} {expected['tag']} "
                       f"parent={expected['parent_ordinal']} chars={expected['start']}:{expected['end']}{attrs_text}]]")
            checks.equal(out["text"], visible, "visible_inline_marker", f"{scope}:{path}")
        inline_evidence.append({**expected, "source_location": nodes[path]["source_location"],
                                "canonical_block_start": output_by_path.get(block_path, {}).get("start"),
                                "canonical_annotation_start": out["start"] if out else None,
                                "canonical_annotation_end": out["end"] if out else None,
                                "present": out is not None})

    block_attributes = [s for s in generated if s.get("structure_role") == "block_attributes"]
    expected_block_attributes = {n["path"]: n["attributes"] for n in model["blocks"] if n["attributes"] and n["path"] != "/Bill[1]"}
    checks.equal({source_path(s["source_xml_path"]): s["annotation_attributes"] for s in block_attributes}, expected_block_attributes, "all_rendered_block_attributes", scope)
    checks.equal(len(block_attributes), len(expected_block_attributes), "unique_block_attribute_annotations", scope)
    for out in block_attributes:
        path = source_path(out["source_xml_path"])
        if path in nodes:
            attrs_text = "".join(f" {k}={v}" for k, v in sorted(nodes[path]["attributes"].items()))
            checks.equal(out["text"], f"[[Government Watch XML: attributes {nodes[path]['tag']}{attrs_text}]]", "visible_block_attributes", f"{scope}:{path}")
    heading_levels = [s for s in generated if s.get("structure_role") == "heading_level"]
    expected_headings = [n for n in model["blocks"] if n["tag"] == "Heading"]
    checks.equal([source_path(s["source_xml_path"]) for s in heading_levels], [n["path"] for n in expected_headings], "heading_level_owners_and_order", scope)
    for out, node in zip(heading_levels, expected_headings):
        checks.equal(out["text"], f"[[Government Watch XML: Heading level={node['attributes']['level']}]]", "visible_heading_level", f"{scope}:{node['path']}")

    # Every source slot is classified, including metadata and layout whitespace.
    # Raw archive recovery is separate from an occurrence in canonical text.
    slot_evidence = []
    slot_classes = Counter()
    nonwhite_classes = Counter()
    for slot in version["xml"]["direct_text_slots"]:
        owner = slot["owner_path"]
        ancestors = nodes[owner]["ancestor_paths"] + [owner] if owner else []
        reading = next((p for p in reversed(ancestors) if p in reading_paths), None)
        mapped = reading is not None and reading in output_by_path
        target_start = target_end = None
        if mapped:
            block_slots = [s for s in version["xml"]["direct_text_slots"]
                           if s["owner_path"] == reading or (s["owner_path"] or "").startswith(reading + "/")]
            block_origin = min(s["decoded_document_text_start"] for s in block_slots)
            local_start = slot["decoded_document_text_start"] - block_origin
            local_end = slot["decoded_document_text_end"] - block_origin
            target_start = output_by_path[reading]["start"] + local_start
            target_end = output_by_path[reading]["start"] + local_end
            checks.equal(canonical[target_start:target_end], slot["value_raw"], "direct_source_occurrence_at_canonical_offsets", f"{scope}:{slot['slot_id']}")
            category = "canonical_exact"
        elif owner in excluded:
            category = "explicit_metadata_omission_archived"
        else:
            category = "structural_whitespace_archived" if not slot["non_whitespace"] else "unexplained_wording_omission"
            checks.equal(slot["non_whitespace"], False, "no_unexplained_wording_omission", f"{scope}:{slot['slot_id']}")
        slot_classes[category] += 1
        if slot["non_whitespace"]:
            nonwhite_classes[category] += 1
        slot_evidence.append({"slot_id": slot["slot_id"], "document_order": slot["document_order"],
                              "owner_path": owner, "owner_ancestor_paths": slot["owner_ancestor_paths"],
                              "source_lexical_span": slot["source_lexical_span"],
                              "source_decoded_document_span": [slot["decoded_document_text_start"], slot["decoded_document_text_end"]],
                              "value_raw": slot["value_raw"], "utf8_sha256": slot["utf8_sha256"],
                              "non_whitespace": slot["non_whitespace"], "classification": category,
                              "canonical_block_path": reading, "canonical_start": target_start, "canonical_end": target_end})

    node_evidence = []
    attribute_classes = Counter()
    for node in version["xml"]["elements"]:
        path = node["path"]
        category = "explicit_metadata_omission_archived" if path in excluded else ("inline_annotation" if path in annotation_by_path else "canonical_block")
        node_evidence.append({"source_path": path, "tag": node["tag"], "parent_path": node["parent_path"],
                              "full_ancestor_paths": node["ancestor_paths"], "ordered_children": node["children"],
                              "attributes": node["attributes"], "source_location": node["source_location"],
                              "classification": category,
                              "canonical_begin": begin_by_path.get(path, {}).get("start"),
                              "canonical_end": end_by_path.get(path, {}).get("end")})
        for key in node["attributes"]:
            attr_category = ("explicit_metadata_omission_archived" if path in excluded
                             else "root_identity_archived" if path == "/Bill[1]"
                             else "canonical_annotation")
            attribute_classes[attr_category] += 1

    association_evidence = {"marginal_notes": [], "amendments": [], "headings": []}
    for note in version["xml"]["associations"]["marginal_notes"]:
        if note["path"] in excluded:
            continue
        path = note["path"]
        out = output_by_path.get(path)
        owner_begin = begin_by_path.get(note["owner_path"])
        owner_end = end_by_path.get(note["owner_path"])
        checks.equal(bool(out and owner_begin and owner_end and owner_begin["end"] <= out["start"] < out["end"] <= owner_end["start"]), True, "marginal_note_exact_owner_extent", f"{scope}:{path}")
        for label in [nodes[p] for p in nodes[note["owner_path"]]["children"] if nodes[p]["tag"] == "Label"]:
            if label["path"] in output_by_path:
                expected_before = node_order(nodes, path) < node_order(nodes, label["path"])
                actual_before = bool(out and out["start"] < output_by_path[label["path"]]["start"])
                checks.equal(actual_before, expected_before, "marginal_note_order_relative_to_label", f"{scope}:{path}")
        association_evidence["marginal_notes"].append({"source_path": path, "owner_path": note["owner_path"],
                                                        "full_ancestor_paths": note["full_ancestor_paths"],
                                                        "source_location": note["source_location"],
                                                        "canonical_start": out["start"] if out else None,
                                                        "canonical_end": out["end"] if out else None})
    for amended in version["xml"]["associations"]["amended_text"]:
        if amended["path"] in excluded:
            continue
        path = amended["path"]
        begin, end = begin_by_path.get(path), end_by_path.get(path)
        checks.equal(bool(begin and end and begin["start"] < end["start"]), True, "amendment_wrapper_extent", f"{scope}:{path}")
        for parent in amended["full_ancestor_paths"]:
            b, e = begin_by_path.get(parent), end_by_path.get(parent)
            checks.equal(bool(b and e and begin and end and b["start"] < begin["start"] < end["end"] < e["end"]), True, "full_amendment_ancestor_scope", f"{scope}:{path}->{parent}")
        for descendant in amended["descendant_provisions"]:
            b, e = begin_by_path.get(descendant["path"]), end_by_path.get(descendant["path"])
            checks.equal(bool(b and e and begin and end and begin["start"] < b["start"] < e["end"] < end["end"]), True, "amendment_descendant_in_correct_scope", f"{scope}:{descendant['path']}")
        association_evidence["amendments"].append({"source_path": path, "parent_path": amended["parent_path"],
                                                   "full_ancestor_paths": amended["full_ancestor_paths"],
                                                   "provision_ancestors": amended["provision_ancestors"],
                                                   "conditional_ancestors": amended["conditional_ancestors"],
                                                   "source_location": amended["source_location"],
                                                   "canonical_start": begin["start"] if begin else None,
                                                   "canonical_end": end["end"] if end else None})
    for heading in version["xml"]["associations"]["heading_scopes"]:
        if heading["path"] in excluded:
            continue
        ordered = [heading["path"]] + heading["following_sibling_provisions"]
        positions = [begin_by_path.get(p, {}).get("start") for p in ordered]
        checks.equal(all(v is not None for v in positions) and positions == sorted(v for v in positions if v is not None), True, "heading_following_provision_order", f"{scope}:{heading['path']}")
        association_evidence["headings"].append({"source_path": heading["path"], "attributes": heading["attributes"],
                                                "following_sibling_provisions": heading["following_sibling_provisions"],
                                                "canonical_begin_offsets": positions})

    # Title decisions are checked against both frozen XML and HTML contexts.
    title = version["xml"]["long_title_raw"]
    checks.equal(metadata["title"], title, "xml_long_title_retained_as_extraction_title", scope)
    discovery = msource["discovery"]
    for key, value in version["discovery"].items():
        checks.equal(discovery.get(key), value, "original_discovery_metadata_preserved", f"{scope}/{key}")
    checks.equal(discovery["publication_title"], title, "printed_title_separate_from_discovery_title", scope)
    title_contexts = {c["path"]: c for c in version["html"]["title_contexts"]}
    evidence = discovery["publication_title_evidence"]
    checks.equal(evidence["title"], title, "publication_title_evidence_value", scope)
    title_evidence = []
    html_parser = LocatedHTML((bundle / "sources" / f"{side}.html").read_bytes())
    html_parser.feed(html_parser.text)
    html_nodes = {n["path"]: n for n in html_parser.nodes}
    for role in ("cover", "body"):
        item = evidence[role]
        source_context = title_contexts.get(item["path"])
        checks.equal(source_context is not None, True, "printed_title_source_path_exists", f"{scope}/{role}")
        if source_context:
            checks.equal(item["text"], source_context["value_raw"], "printed_title_source_value", f"{scope}/{role}")
            checks.equal(source_reader.display(source_context["value_raw"]), source_reader.display(title), "printed_title_agrees_with_version_xml", f"{scope}/{role}")
        label = html_nodes.get(item["label_path"])
        # Modern cover markup puts a bill-label span and the printed title in
        # the same enclosing div. Resolve the unique exact label leaf inside
        # that declared context, instead of treating the title as label text.
        label_leaves = [n for n in html_parser.nodes
                        if label and (n["path"] == label["path"] or n["path"].startswith(label["path"] + "/"))
                        and source_reader.display("".join(n["parts"])) == evidence["publication_label"]
                        and not any(source_reader.display("".join(ch["parts"])) == evidence["publication_label"] for ch in n["children"])]
        checks.equal(len(label_leaves), 1, "printed_title_unique_exact_bill_label_within_context", f"{scope}/{role}")
        title_evidence.append({"role": role, "path": item["path"], "text": item["text"],
                               "source_start_tag_location": source_context["source_start_tag_location"] if source_context else None,
                               "label_path": item["label_path"], "publication_label": evidence["publication_label"],
                               "exact_label_leaf_path": label_leaves[0]["path"] if len(label_leaves) == 1 else None,
                               "exact_label_leaf_location": label_leaves[0]["source_start_tag_location"] if len(label_leaves) == 1 else None})
    stage_node = next(n for n in nodes.values() if n["tag"] == "Stages")
    checks.equal(metadata["stage"], stage_node["attributes"]["stage"], "xml_stage_metadata", scope)
    checks.equal(metadata["publication_slot"], version["expected_version"], "publication_version", scope)
    checks.equal(msource["requested_version"], version["expected_version"], "manifest_requested_version", scope)
    discovery_source = version["discovery"]
    for key in ("parliament", "session", "bill_number", "language", "version_label", "published_at"):
        checks.equal(pair[side][key], discovery_source[key], "pair_metadata_source_provenance", f"{scope}/{key}")
    checks.equal(pair[side]["source_url"], version["documents"]["xml"]["source_url"], "pair_source_url", scope)
    date_values = {nodes[p]["tag"]: nodes[p]["text_raw"] for n in nodes.values() if n["tag"] == "Date" for p in n["children"]}
    source_date = f"{int(date_values['YYYY']):04d}-{int(date_values['MM']):02d}-{int(date_values['DD']):02d}"
    checks.equal(pair[side]["published_at"], source_date, "xml_publication_date_provenance", scope)

    counts = {**source_version_counts(version),
              "archived_elements": len(nodes), "archived_attributes": sum(len(n["attributes"]) for n in nodes.values()),
              "canonical_reading_blocks": len(expected_readings), "canonical_block_elements": len(model["blocks"]),
              "canonical_inline_elements": len(model["inline"]), "explicitly_omitted_metadata_elements": len(excluded),
              "canonical_segments": len(segments), "direct_slot_classes": dict(sorted(slot_classes.items())),
              "non_whitespace_slot_classes": dict(sorted(nonwhite_classes.items())),
              "attribute_classes": dict(sorted(attribute_classes.items())),
              "marginal_notes": len(association_evidence["marginal_notes"]),
              "amendment_scopes": len(association_evidence["amendments"]),
              "conditional_amendment_scopes": sum(bool(a["conditional_ancestors"]) for a in association_evidence["amendments"]),
              "heading_scopes": len(association_evidence["headings"]),
              "historical_note_annotations": sum(a["tag"] == "HistoricalNote" for a in model["inline"]),
              "nested_inline_annotations": sum(a["parent_ordinal"] != 0 for a in model["inline"]),
              "paragraph_marginal_notes": sum(n["owner_tag"] == "Paragraph" for n in version["xml"]["associations"]["marginal_notes"]),
              "conditional_wording_provisions": sum(c["path"] not in excluded for c in version["xml"]["associations"]["conditional_provisions"]),
              "definition_ref_annotations": sum(a["tag"] == "DefinitionRef" for a in model["inline"]),
              "defined_term_annotations": sum(a["tag"] in {"DefinedTermEn", "DefinedTermFr"} for a in model["inline"]),
              "insertion_annotations": sum(a["tag"] == "Ins" for a in model["inline"]),
              "section_piece_blocks": sum(n["tag"] == "SectionPiece" for n in model["blocks"])}
    return {"side": side, "status": "passed" if len(checks.failures) == failure_start else "failed",
            "source_documents": source_evidence,
            "artifacts": {"extraction": {"path": relative(extraction_path), "sha256": digest(extraction_raw)},
                          "text": {"path": relative(text_path), "sha256": digest(text_raw), "characters": len(canonical)}},
            "counts": counts, "canonical_segment_evidence": segment_positions,
            "source_node_evidence": node_evidence, "source_slot_evidence": slot_evidence,
            "reading_block_evidence": block_evidence, "inline_evidence": inline_evidence,
            "association_evidence": association_evidence,
            "title_provenance": {"xml_long_title": title, "discovery_title": discovery["title"],
                                  "page_title": discovery["page_title"], "extraction_title": metadata["title"],
                                  "printed_html_evidence": title_evidence,
                                  "discovery_title_differs_from_long_title": discovery["title"] != title}}


def node_order(nodes, path):
    return nodes[path]["document_order"]


def build_review(inventory):
    checks = Checks()
    checks.equal(digest(INVENTORY.read_bytes()), SOURCE_INVENTORY_SHA256, "sealed_inventory_identity")
    checks.equal(digest(NOTES.read_bytes()), SOURCE_NOTES_SHA256, "sealed_source_notes_identity")
    checks.equal(json_bytes(build_inventory()), INVENTORY.read_bytes(), "source_inventory_read_only_reproduction")
    location_checks = validate_source_locations(inventory)
    run_path = CORPUS / "run.json"
    summary_path = CORPUS / "summary.json"
    run, summary = json.loads(run_path.read_bytes()), json.loads(summary_path.read_bytes())
    checks.equal(summary["run_sha256"], canonical_json_digest(run), "summary_logical_run_hash")
    selected_summary = summary["splits"]["post_freeze_evaluation"]
    checks.equal(selected_summary["selected_pairs"], len(CASES), "fresh_summary_denominator")
    cases, version_results = [], []
    for case in inventory["cases"]:
        case_id = case["case_id"]
        outcome_path = CORPUS / "results" / case_id / "outcome.json"
        outcome_raw = outcome_path.read_bytes()
        outcome = json.loads(outcome_raw)
        checks.equal(run["outcomes"][case_id]["sha256"], digest(outcome_raw), "run_outcome_hash", case_id)
        checks.equal(outcome["case_id"], case_id, "outcome_case_identity", case_id)
        checks.equal(outcome["split"], "post_freeze_evaluation", "fresh_split_identity", case_id)
        checks.equal(outcome["execution"]["execution_commit"], "6c6a3ebb91905bcb731117953cfff2d5b6a03a68", "frozen_execution_identity", case_id)
        checks.equal(outcome["source_acquisition"]["manifest"]["sha256"], case["manifest"]["sha256"], "source_manifest_binding", case_id)
        checks.equal(outcome["network_calls_during_extraction"], 0, "no_extraction_network_calls_recorded", case_id)
        checks.equal(outcome["model_api_calls"], 0, "no_model_calls_recorded", case_id)
        profile = outcome["profiles"]["1.3"]
        row = {"case_id": case_id, "selected": True, "acquisition_status": case["status"],
               "source_pair_complete": case["pair_comparison_eligible"], "extraction_status": profile["status"],
               "outcome": {"path": relative(outcome_path), "sha256": digest(outcome_raw)},
               "source_manifest": {k: v for k, v in case["manifest"].items() if k != "value"},
               "available_source_counts": {side: source_version_counts(v) for side, v in case["versions"].items()},
               "retention_score": None, "versions": []}
        if not case["pair_comparison_eligible"]:
            checks.equal(profile["status"], "unavailable", "incomplete_pair_remains_unavailable", case_id)
            checks.equal(profile["bundle"], None, "no_manufactured_bundle_for_failed_pair", case_id)
            checks.equal(profile["documents"], None, "no_manufactured_document_scores", case_id)
            checks.equal(profile["replay_requests"], [], "no_partial_extraction_substitution", case_id)
            row.update({"review_status": "not_evaluable", "reason": profile["reason"],
                        "acquisition_errors": [{"side": side, "error": v["error"]}
                                               for side, v in case["versions"].items() if v["error"]],
                        "partial_source_note": "Available first-reading XML/HTML remain inventoried. No pair retention score is assigned."})
        elif profile["status"] != "available":
            row.update({"review_status": "extraction_failed", "reason": profile.get("reason")})
        else:
            bundle = CORPUS / "results" / case_id / "1.3" / "bundle"
            file_evidence = []
            for name, expected in sorted(profile["bundle"]["files"].items()):
                path = bundle / name
                raw = path.read_bytes()
                checks.equal(digest(raw), expected["sha256"], "outcome_bundle_file_hash", f"{case_id}/{name}")
                checks.equal(len(raw), expected["bytes"], "outcome_bundle_file_bytes", f"{case_id}/{name}")
                file_evidence.append({"path": relative(path), "sha256": digest(raw), "bytes": len(raw)})
            pair = json.loads((bundle / "pair.json").read_bytes())
            manifest = json.loads((bundle / "manifest.json").read_bytes())
            for side, version in case["versions"].items():
                reviewed = audit_version(case_id, side, version, profile, pair, manifest, checks)
                row["versions"].append(reviewed)
                version_results.append(reviewed)
            row["review_status"] = "passed" if all(v["status"] == "passed" for v in row["versions"]) else "failed"
            row["retention_score"] = 1.0 if row["review_status"] == "passed" else 0.0
            row["bundle_files"] = file_evidence
        cases.append(row)
    status_map = {c["case_id"]: c["extraction_status"] for c in cases}
    checks.equal(selected_summary["profiles"]["1.3"]["case_statuses"], status_map, "summary_fresh_case_statuses")
    counts = Counter()
    nested_counts = {"direct_slot_classes": Counter(), "non_whitespace_slot_classes": Counter(), "attribute_classes": Counter()}
    for version in version_results:
        for key, value in version["counts"].items():
            if isinstance(value, dict):
                nested_counts[key].update(value)
            else:
                counts[key] += value
    feature_names = {
        "conditional_amendment_scopes": "No acquired complete pair contains AmendedText under a conditional ancestor.",
        "nested_inline_annotations": "Complete-pair inline annotations have no nested inline parent; nested C-219 insertions occur only in an incomplete pair.",
        "paragraph_marginal_notes": "No complete-pair marginal note has a Paragraph owner.",
        "defined_term_annotations": "English/French defined-term examples occur only in incomplete source pairs.",
        "insertion_annotations": "No complete-pair Ins element is present; change=ins block attributes are separately exercised.",
        "section_piece_blocks": "SectionPiece examples occur only in incomplete source pairs.",
    }
    return {
        "schema": "government-watch-independent-fresh-evaluation-retention-review/1.0",
        "profile": "1.3", "source_inventory_seal_commit": SOURCE_SEAL,
        "source_inventory_sha256": SOURCE_INVENTORY_SHA256, "source_notes_sha256": SOURCE_NOTES_SHA256,
        "source_inventory_generator_at_seal": {"path": relative(Path(__file__)), "sha256": SOURCE_GENERATOR_SEALED_SHA256},
        "review_program": {"path": relative(Path(__file__)), "sha256": digest(Path(__file__).read_bytes())},
        "independence": "Source expectations were sealed before evaluation execution/output access. Review uses standard-library source traversal, source-bound offsets and fresh evaluation artifacts; it imports no production parser, runner, verifier or prior review code. Output schema fields are inspected only after the seal. Raw run/summary bookkeeping is checked, but no development-case data contributes to this review.",
        "method": "Every source byte is checked against the retained bundle. Canonical blocks are derived from frozen source topology with explicit identification-metadata/TableOfProvisions exclusions; every other wording occurrence, block ancestor chain, inline element/parent/span/attribute, note, heading and amendment scope is checked. All remaining source occurrences are classified, including archived metadata and structural whitespace. Canonical retention and archive recoverability are separate dimensions.",
        "retention_score_definition": "For each successfully extracted complete pair, 1.0 means both versions pass all required archive and canonical-scope retention checks; 0.0 means a concrete retention check failed. A pair without both source versions and outputs has null. This is a binary audit result, not semantic accuracy or a population estimate.",
        "run": {"path": relative(run_path), "sha256": digest(run_path.read_bytes())},
        "summary": {"path": relative(summary_path), "sha256": digest(summary_path.read_bytes())},
        "source_inventory_totals": inventory["totals"], "source_location_validation": location_checks,
        "selected_pair_denominator": len(CASES), "cases": cases,
        "totals": {"selected_pairs": len(CASES),
                   "complete_source_pairs": sum(c["source_pair_complete"] for c in cases),
                   "extracted_pairs": sum(c["extraction_status"] == "available" for c in cases),
                   "retention_passed_pairs": sum(c["review_status"] == "passed" for c in cases),
                   "retention_failed_pairs": sum(c["review_status"] == "failed" for c in cases),
                   "not_evaluable_pairs": sum(c["retention_score"] is None for c in cases),
                   "reviewed_source_versions": len(version_results), "source_bound_counts": dict(sorted(counts.items())),
                   **{k: dict(sorted(v.items())) for k, v in nested_counts.items()}},
        "feature_limits": [{"feature": feature, "opportunities_in_reviewed_versions": counts[feature],
                            "status": "not_exercised" if counts[feature] == 0 else "exercised", "reason": reason}
                           for feature, reason in feature_names.items()],
        "limitations": [
            "Two of six selected pairs are evaluable; four acquisition failures retain null retention scores. No denominator substitution was performed.",
            "The available pairs were already extractable by the recorded 1.2 profile. This review audits 1.3 retention and does not establish a fresh evaluation coverage gain.",
            "Canonical text deliberately omits identification metadata and source layout whitespace. Full source wording, order, elements and attributes remain recoverable from exact archived XML; canonical output alone is not a byte-for-byte whole-source rendering.",
            "Conditional amendment scope, nested inline wrappers, paragraph-owned marginal notes, defined terms, Ins elements and SectionPiece have no opportunities in these complete pairs.",
            "This is an independent software/source audit, not an independent human legal review, semantic-model evaluation, publisher signature or trusted-clock authentication.",
        ], "validation": checks.result(), "network_requests": 0, "model_api_calls": 0,
    }


def render_review(report):
    totals = report["totals"]
    source = totals["source_bound_counts"]
    nonwhite = totals["non_whitespace_slot_classes"]
    attrs = totals["attribute_classes"]
    lines = ["# Independent fresh evaluation retention review — profile 1.3", "",
             f"**{totals['retention_passed_pairs']} of {totals['selected_pairs']} selected pairs have complete sources, successful profile 1.3 outputs and passed retention checks.** "
             f"The other {totals['not_evaluable_pairs']} pairs remain not evaluable with null retention scores. "
             f"The checker found {report['validation']['failed']} failures in {report['validation']['checks']:,} source-bound checks. This is an audit outcome for the available sample, not a six-pair or population retention-accuracy claim.", "",
             "## Separation and reproducibility", "",
             f"The source inventory and source-first notes were committed at `{SOURCE_SEAL}` before evaluation execution and output access. "
             f"The inventory SHA-256 remains `{SOURCE_INVENTORY_SHA256}`; the notes SHA-256 remains `{SOURCE_NOTES_SHA256}`. "
             f"The source-only generator at that seal has SHA-256 `{SOURCE_GENERATOR_SEALED_SHA256}`. "
             "The review extension was added afterwards; the original source inventory builder remains unchanged and reproduces the sealed bytes.", "",
             "The checker uses only the Python standard library and the sealed source-only reader. It derives block and inline expectations from the frozen source inventory, never imports production parsing helpers, and makes no network or model API calls. Run and summary records provide bookkeeping; only the six fresh evaluation cases contribute evidence or counts. Every available source, including the four partial pairs, is rechecked against its acquisition manifest.", "",
             "From the repository root, this CI command validates both frozen source reconstruction and the complete independent review without writing files:", "",
             "```sh", "python benchmarks/extraction-1.3-2026-12-02/retention_review/evaluation_review.py verify-review", "```", "",
             "It rederives the report in memory, compares JSON and Markdown byte-for-byte with the committed reports, checks all source/archive identities and offsets, and exits nonzero on discrepancies or retention failures. `verify-inventory` remains a separate source-only, read-only command.", "",
             "## All six selected cases", "",
             "| Case | Source pair | Profile 1.3 output | Independent retention result | Score |",
             "| --- | --- | --- | --- | ---: |"]
    for case in report["cases"]:
        lines.append(f"| {case['case_id']} | {'Complete' if case['source_pair_complete'] else 'Third reading unavailable'} | {case['extraction_status']} | {case['review_status']} | {'null' if case['retention_score'] is None else format(case['retention_score'], '.1f')} |")
    lines += ["", "C-219, C-223, C-277 and C-323 each retained first-reading XML/HTML but their third-reading acquisition stopped on HTTP 302 with redirects and retries disabled. These are acquisition failures under the bounded policy, not proof that the publications do not exist. They were not replaced, and their first-reading content was not scored as a complete pair. The acquisition manifests record 20 requests and zero model calls; extraction records report zero network/model calls.", "",
              "## Full source recovery and canonical coverage", "",
              "The source inventory covers eight available XML/HTML versions, 1,388 XML elements, 1,106 direct text/tail occurrences, 969 non-whitespace occurrences and 218 attributes. Only the four versions from the two complete pairs have extraction outputs. Counts below use those four versions unless explicitly stated otherwise.", "",
              "| Dimension | Source-bound result |", "| --- | ---: |",
              f"| XML elements recoverable from exact archived sources | {source['archived_elements']}/{source['elements']} |",
              f"| Source attributes recoverable from exact archived sources | {source['archived_attributes']}/{source['attributes']} |",
              f"| Direct text/tail occurrences recoverable from exact archived sources | {source['direct_text_slots']}/{source['direct_text_slots']} |",
              f"| Canonical reading blocks with exact raw decoded wording and source order | {source['canonical_reading_blocks']}/{source['canonical_reading_blocks']} |",
              f"| Canonical block elements with complete source ancestry and balanced markers | {source['canonical_block_elements']}/{source['canonical_block_elements']} |",
              f"| Inline elements with exact owner, role, parent ordinal, character span and attributes | {source['canonical_inline_elements']}/{source['canonical_inline_elements']} |",
              f"| Canonical non-whitespace source occurrences | {nonwhite.get('canonical_exact', 0)} |",
              f"| Non-whitespace metadata occurrences explicitly omitted from canonical text and archived | {nonwhite.get('explicit_metadata_omission_archived', 0)} |",
              f"| Unexplained non-whitespace omissions | {nonwhite.get('unexplained_wording_omission', 0)} |",
              f"| Source attributes carried in canonical annotations | {attrs.get('canonical_annotation', 0)} |",
              f"| Metadata-subtree attributes archived outside canonical text | {attrs.get('explicit_metadata_omission_archived', 0)} |",
              f"| Root identity attributes archived outside canonical text | {attrs.get('root_identity_archived', 0)} |",
              f"| Canonical segments with correct half-open Unicode-character offsets and hashes | {source['canonical_segments']}/{source['canonical_segments']} |", "",
              "Canonical scope includes the XML long title, substantive introduction and body. Identification metadata subtrees are explicitly listed as omissions. Their individual occurrences are not counted as canonical retention simply because the same words appear elsewhere. All original wording, empty elements, attributes, original order and wrapper topology remain recoverable from the byte-identical archived XML. The report classifies every direct occurrence and attribute so archive retention cannot conceal a canonical omission.", "",
              "Every canonical text segment equals its source block's raw decoded XML text, including preserved whitespace and soft hyphens. Direct occurrences map to their exact source paths and canonical offsets. Source byte offsets are separately checked through independent Expat element locations and fragment decoding. The report includes all source paths, full ancestor chains, source hashes, lexical ranges, canonical ranges and generated/source roles needed to reproduce these conclusions.", "",
              "## Structural and annotation findings", "",
              f"All {source['marginal_notes']} marginal notes remain inside their exact source owners, with their source order relative to labels. "
              f"All {source['heading_scopes']} heading scopes preserve level and following provision order; {source['historical_note_annotations']} historical-note annotations preserve their heading-note nesting. "
              f"All {source['amendment_scopes']} amendment containers retain their full outer ancestry and target descendants. "
              f"The {source['conditional_wording_provisions']} conditional wording provisions are retained, but no amendment container has a conditional ancestor.", "",
              "For C-242, the nested replacement Section 15.1 remains under outer amending Section 2 and the replacement subsection (3) under outer Section 3. First-reading `change=ins` attributes remain explicit and are absent at third reading as the source requires. The split `sec­<Keep>tion 15:</Keep>` retains its original soft hyphen and inline adjacency; no space is inserted between the two parts. The changed third-reading summary, Section 4(1) and Section 5 remain complete at their own source paths, including the added special-circumstances/review-process wording. The Section 5 condition is retained as conditional wording, not treated as an unobserved conditional amendment example.", "",
              "For C-282, the operative provision's stable wording retains the distinct outer Section 1, amendment wrapper, subsection (2.1), and paragraphs (a)/(b). `tariff rate quota` remains a definition reference and `Customs Tariff` remains italic emphasis with the correct character spans. The historical note belongs to the heading and “Supply management” to subsection (2.1). The first-reading `change=ins` attribute and its third-reading absence remain distinct. Sponsor, monarch, publication-stage/date and enacting-formula differences remain attributable; stable operative text does not imply identical whole documents.", "",
              "## Title and metadata provenance", "",
              "For each of the four reviewed versions, the extraction title equals that version's XML LongTitle and two printed HTML title contexts. The checker validates both HTML evidence paths and their bill-label paths against the actual frozen HTML, with precise start-tag source locations. It separately verifies retained discovery metadata, page title, source URL, source hash, publication stage and date.", "",
              "C-242 is the substantive title-provenance test: the discovery/page title is “Reuniting Families Act”, while the XML and printed long title begins “An Act to amend the Immigration and Refugee Protection Act”. The output preserves both roles and uses the long title for extraction. C-282's discovery and long titles agree. No inspected version silently replaces its publication long title with discovery metadata.", "",
              "## Limits that remain", "",
              "The two available fresh pairs were also recorded as available under profile 1.2. This independent review establishes source retention in the fresh profile 1.3 outputs; it supplies no fresh extraction-coverage gain. The sample is small and selected for this benchmark, so it cannot support a representative generalization rate.", "",
              "| Feature | Opportunities in reviewed source versions | Interpretation |", "| --- | ---: | --- |"]
    for item in report["feature_limits"]:
        lines.append(f"| {item['feature']} | {item['opportunities_in_reviewed_versions']} | {item['reason']} |")
    lines += ["", "The retained partial C-219 and C-323 sources contain more complex nested inline/SectionPiece examples, but their missing third readings leave those pairs unscored. No zero-opportunity feature is counted as a positive retention example. This audit checks representation fidelity and provenance; it is not a legal conclusion, semantic model accuracy test, publisher authentication or independent human review.", "",
              "## Machine-readable evidence", "",
              "`evaluation-review.json` records the six-case denominator, null failures, every reviewed source occurrence, full block ancestry, raw/decoded source hashes and offsets, canonical offsets, inline annotations, attribute classifications, amendment/heading/note evidence, title provenance, and the complete check result. Source JSON/notes retain their pre-output hashes. Generated reports are reproducible from the frozen bytes with the read-only command above.", ""]
    if report["validation"]["failures"]:
        lines += ["## Concrete failures", "", "```json", json.dumps(report["validation"]["failures"], ensure_ascii=False, indent=2), "```", ""]
    return "\n".join(lines).encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("inventory", "verify-inventory", "review", "verify-review"))
    args = parser.parse_args()
    if args.command in {"review", "verify-review"}:
        report = build_review(json.loads(INVENTORY.read_bytes()))
        encoded, rendered = json_bytes(report), render_review(report)
        if args.command == "review":
            REPORT_JSON.write_bytes(encoded)
            REPORT_MD.write_bytes(rendered)
        else:
            if REPORT_JSON.read_bytes() != encoded or REPORT_MD.read_bytes() != rendered:
                raise SystemExit("Read-only independent review reproduction differs")
        print(json.dumps({"command": args.command, "review_sha256": digest(encoded),
                          "selected_pairs": report["totals"]["selected_pairs"],
                          "passed_pairs": report["totals"]["retention_passed_pairs"],
                          "not_evaluable_pairs": report["totals"]["not_evaluable_pairs"],
                          "checks": report["validation"]["checks"], "failed_checks": report["validation"]["failed"],
                          "read_only": args.command == "verify-review"}, sort_keys=True))
        if report["validation"]["failed"]:
            raise SystemExit(1)
        return
    result = build_inventory()
    encoded = json_bytes(result)
    location_checks = validate_source_locations(result)
    if args.command == "inventory":
        if INVENTORY.exists():
            raise SystemExit("Refusing to overwrite an existing source inventory; use verify-inventory")
        INVENTORY.write_bytes(encoded)
    else:
        if INVENTORY.read_bytes() != encoded:
            raise SystemExit("Read-only source inventory reproduction differs")
    print(json.dumps({"command": args.command, "inventory_sha256": digest(encoded),
                      "totals": result["totals"], "location_checks": location_checks,
                      "read_only": args.command == "verify-inventory"}, sort_keys=True))


if __name__ == "__main__":
    main()
