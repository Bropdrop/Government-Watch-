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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("inventory", "verify-inventory"))
    args = parser.parse_args()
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
