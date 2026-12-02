#!/usr/bin/env python3
"""Source-only structural inventory. Does not import or invoke the extraction code.

The read allowlist is six development XML files and their three manifests. The
only additional read is this script itself for provenance. Source text is data.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path
from xml.parsers import expat


REVIEW_DIR = Path(__file__).resolve().parent
BENCHMARK_DIR = REVIEW_DIR.parent
CASE_IDS = ("r01_c252", "r02_c224", "r03_c281")
LIMITS = {"raw_bytes": 2_000_000, "elements": 50_000, "depth": 128, "decoded_text_characters": 2_000_000}
LOGICAL_TAGS = {
    "Introduction", "Summary", "Preamble", "Enacts", "Body", "Heading",
    "Section", "SectionPiece", "Subsection", "Paragraph", "Subparagraph",
    "Definition", "AmendedText", "Provision", "Text", "TitleText",
    "MarginalNote", "Label", "HistoricalNote", "DefinitionRef",
}


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def ws(text: str) -> str:
    """Display-only whitespace collapse; no punctuation/Unicode substitutions."""
    return " ".join(text.split())


def read_xml(raw: bytes) -> dict:
    if len(raw) > LIMITS["raw_bytes"]:
        raise ValueError("XML exceeds raw byte limit")
    parser = expat.ParserCreate()
    parser.SetParamEntityParsing(expat.XML_PARAM_ENTITY_PARSING_NEVER)
    stack: list[dict] = []
    nodes: list[dict] = []
    by_path: dict[str, dict] = {}
    text_slots: list[dict] = []
    comments: list[dict] = []
    decoded_chars = 0

    def reject(*_args):
        raise ValueError("DTD, entity declarations/references, and processing instructions are forbidden")

    parser.StartDoctypeDeclHandler = reject
    parser.EntityDeclHandler = reject
    parser.ExternalEntityRefHandler = reject
    parser.SkippedEntityHandler = reject
    parser.ProcessingInstructionHandler = reject

    def start(tag: str, attributes: dict):
        if len(nodes) >= LIMITS["elements"] or len(stack) >= LIMITS["depth"]:
            raise ValueError("XML exceeds structural limits")
        parent = stack[-1] if stack else None
        count = 1
        if parent:
            count = sum(by_path[p]["tag"] == tag for p in parent["child_paths"]) + 1
        path = (parent["path"] if parent else "") + f"/{tag}[{count}]"
        node = {
            "source_order": len(nodes), "path": path, "tag": tag,
            "depth": len(stack), "parent_path": parent["path"] if parent else None,
            "ancestor_paths": [n["path"] for n in stack],
            "attributes": dict(attributes), "start_tag_byte_offset": parser.CurrentByteIndex,
            "child_paths": [], "content": [],
        }
        if parent:
            parent["child_paths"].append(path)
            parent["content"].append({"child_path": path})
        nodes.append(node)
        by_path[path] = node
        stack.append(node)

    def text(value: str):
        nonlocal decoded_chars
        if not stack:
            if value.strip():
                raise ValueError("Unexpected text outside root")
            return
        decoded_chars += len(value)
        if decoded_chars > LIMITS["decoded_text_characters"]:
            raise ValueError("XML exceeds decoded text limit")
        node = stack[-1]
        if node["content"] and "text_slot" in node["content"][-1]:
            text_slots[node["content"][-1]["text_slot"]]["text"] += value
        else:
            slot_id = len(text_slots)
            node["content"].append({"text_slot": slot_id})
            text_slots.append({"slot": slot_id, "parent_path": node["path"], "text": value})

    def end(_tag: str):
        node = stack.pop()
        pieces = []
        for item in node["content"]:
            if "text_slot" in item:
                pieces.append(text_slots[item["text_slot"]]["text"])
            else:
                pieces.append(by_path[item["child_path"]]["subtree_text"])
        node["subtree_text"] = "".join(pieces)
        node["subtree_text_ws"] = ws(node["subtree_text"])
        node["own_text"] = "".join(text_slots[i["text_slot"]]["text"] for i in node["content"] if "text_slot" in i)
        node["empty_after_whitespace"] = not node["subtree_text_ws"]

    def comment(value: str):
        comments.append({"parent_path": stack[-1]["path"] if stack else None, "text": value})

    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.CharacterDataHandler = text
    parser.CommentHandler = comment
    parser.Parse(raw, True)
    if nodes[0]["subtree_text"] != "".join(slot["text"] for slot in text_slots):
        raise ValueError("Independent text-slot inventory does not reconstruct decoded document text")

    def ancestors(node):
        return [by_path[p] for p in node["ancestor_paths"]]

    def summarize_node(node):
        children = [by_path[p] for p in node["child_paths"]]
        return {
            "path": node["path"], "tag": node["tag"], "source_order": node["source_order"],
            "attributes": node["attributes"], "parent_path": node["parent_path"],
            "child_paths": node["child_paths"],
            "ancestor_tags": [a["tag"] for a in ancestors(node)],
            "amendment_ancestors": [a["path"] for a in ancestors(node) if a["tag"] == "AmendedText"],
            "label_children": [{"path": c["path"], "text": c["subtree_text"]} for c in children if c["tag"] == "Label"],
            "marginal_note_children": [{"path": c["path"], "text": c["subtree_text"]} for c in children if c["tag"] == "MarginalNote"],
            "direct_text_children": [{"path": c["path"], "text": c["subtree_text"]} for c in children if c["tag"] == "Text"],
            "subtree_text": node["subtree_text"], "empty_after_whitespace": node["empty_after_whitespace"],
        }

    tags = Counter(n["tag"] for n in nodes)
    section_label_nodes = []
    for node in nodes:
        if node["tag"] in ("Section", "SectionPiece", "Subsection", "Paragraph", "Subparagraph"):
            section_label_nodes.append(summarize_node(node))
    body = next(n for n in nodes if n["tag"] == "Body")
    body_sections = [n for n in nodes if n["tag"] == "Section" and n["parent_path"] == body["path"]]
    scope_counts = {}
    for scope in ("Identification", "Introduction", "Body"):
        selected = [n for n in nodes if n["tag"] == scope and n["depth"] == 1]
        scope_counts[scope] = sum(len(n["subtree_text"]) for n in selected)
    summary = {
        "top_level_body_section_labels": [
            [by_path[p]["subtree_text"] for p in n["child_paths"] if by_path[p]["tag"] == "Label"]
            for n in body_sections
        ],
        "heading_levels": dict(sorted(Counter(n["attributes"].get("level", "(absent)") for n in nodes if n["tag"] == "Heading").items())),
        "definition_container_count": tags["Definition"],
        "defined_term_en_count": tags["DefinedTermEn"],
        "defined_term_fr_count": tags["DefinedTermFr"],
        "definition_ref_count": tags["DefinitionRef"],
        "summary_provision_count": sum(n["tag"] == "Provision" and any(by_path[p]["tag"] == "Summary" for p in n["ancestor_paths"]) for n in nodes),
        "preamble_provision_count": sum(n["tag"] == "Provision" and any(by_path[p]["tag"] == "Preamble" for p in n["ancestor_paths"]) for n in nodes),
        "enacts_provision_count": sum(n["tag"] == "Provision" and any(by_path[p]["tag"] == "Enacts" for p in n["ancestor_paths"]) for n in nodes),
        "empty_text_element_paths": [n["path"] for n in nodes if n["tag"] == "Text" and n["empty_after_whitespace"]],
        "change_attribute_values": dict(sorted(Counter(n["attributes"]["change"] for n in nodes if "change" in n["attributes"]).items())),
        "inline_ins_count": tags["Ins"],
        "deletion_named_tag_count": sum(count for tag, count in tags.items() if tag.lower() in {"del", "deleted", "delete", "deletion"}),
        "schedule_named_tag_count": sum(count for tag, count in tags.items() if "schedule" in tag.lower()),
        "table_named_tag_count": sum(count for tag, count in tags.items() if tag.lower() in {"table", "tgroup", "tbody", "thead", "row", "entry", "tr", "td", "th"}),
        "decoded_text_characters_by_top_level_scope": scope_counts,
        "unique_text_slots_reconstruct_root_text": True,
    }
    return {
        "safety": {"limits": LIMITS, "dtd_entities_processing_instructions_rejected": True,
                   "xml_declaration_and_predefined_character_references_allowed": True,
                   "external_io_during_xml_parse": False},
        "shape_summary": summary,
        "tag_counts": dict(sorted(tags.items())), "element_count": len(nodes),
        "max_depth": max(n["depth"] for n in nodes), "decoded_text_characters": decoded_chars,
        "nodes": nodes, "text_slots_in_document_order": text_slots, "comments": comments,
        "logical_blocks": [summarize_node(n) for n in nodes if n["tag"] in LOGICAL_TAGS],
        "labels_and_containment": section_label_nodes,
        "headings": [summarize_node(n) for n in nodes if n["tag"] == "Heading"],
        "definitions": [summarize_node(n) for n in nodes if n["tag"] in ("Definition", "DefinitionRef", "DefinedTermEn", "DefinedTermFr")],
        "amendment_containers": [summarize_node(n) for n in nodes if n["tag"] == "AmendedText"],
        "introduction_and_enacting_structures": [summarize_node(n) for n in nodes if n["tag"] in ("Introduction", "Summary", "Preamble", "Enacts")],
        "empty_nodes": [{"path": n["path"], "tag": n["tag"], "attributes": n["attributes"], "child_paths": n["child_paths"]} for n in nodes if n["empty_after_whitespace"]],
        "insertion_deletion_schedule_table_nodes": [summarize_node(n) for n in nodes if n["tag"].lower() in {"ins", "del", "delete", "deleted", "deletion", "schedule", "table", "tgroup", "tbody", "thead", "row", "entry", "tr", "td", "th"}],
    }


def main():
    records = []
    manifests = []
    for case_id in CASE_IDS:
        case_dir = BENCHMARK_DIR / "development_sources" / case_id
        manifest_path = case_dir / "manifest.json"
        manifest_raw = manifest_path.read_bytes()
        manifest = json.loads(manifest_raw)
        manifests.append({"path": str(manifest_path.relative_to(BENCHMARK_DIR.parent.parent)), "sha256": digest(manifest_raw)})
        for side in ("old", "new"):
            path = case_dir / "sources" / f"{side}.xml"
            raw = path.read_bytes()
            source_meta = manifest["sources"][side]
            matching = [d for d in source_meta["documents"] if d.get("kind") == "xml" and d.get("file") == f"sources/{side}.xml"]
            if len(matching) != 1:
                raise ValueError(f"Missing or ambiguous XML manifest record for {case_id} {side}")
            declared = matching[0]
            record = {
                "case_id": case_id, "side": side,
                "source_path": str(path.relative_to(BENCHMARK_DIR.parent.parent)),
                "source_sha256": digest(raw), "source_bytes": len(raw),
                "manifest_sha256": digest(manifest_raw), "manifest_declared_source_sha256": declared["sha256"],
                "manifest_hash_matches": digest(raw) == declared["sha256"],
                "manifest_bytes_match": len(raw) == declared["bytes"],
                "source_url_from_manifest": declared["url"],
                "version_from_manifest": source_meta["discovery"]["version"],
                **read_xml(raw),
            }
            records.append(record)
    result = {
        "schema_version": "source-retention-inventory/1.0",
        "review_stage": "source_only_before_extraction_record_comparison",
        "scope": "Six development XML snapshots and three manifests; source-first procedural completeness inventory only.",
        "independence": {
            "production_extraction_code_read": False, "production_extraction_code_called": False,
            "extraction_outputs_read": False, "tests_or_prior_reviews_read": False,
            "evaluation_sources_read": False, "external_law_or_network_used": False,
            "semantic_or_legal_ground_truth_claimed": False,
        },
        "method": {
            "reader": "Independent bounded Python stdlib Expat event reader with explicit DTD/entity/PI rejection callbacks.",
            "source_paths": "Tag-specific sibling indexes; every source element and every decoded text slot is preserved.",
            "normalization": "Exact decoded text is preserved. *_ws display fields only collapse Unicode whitespace; no punctuation/case/zero-width substitutions.",
            "subtree_text_warning": "Subtree text intentionally repeats descendants for inspection; use text_slots_in_document_order to measure unique source character retention.",
            "shape_warning": "Labels, heading attributes, amendment ancestry and emptiness are XML observations, not legal interpretations.",
            "script_path": str(Path(__file__).resolve().relative_to(BENCHMARK_DIR.parent.parent)),
            "script_sha256": digest(Path(__file__).read_bytes()),
        },
        "source_manifests": manifests, "sources": records,
        "source_first_observations": [
            {"case_id": "r01_c252", "observation": "Both snapshots have a Summary followed by Preamble containing 18 Provision elements: 17 recital text blocks and a final enacting formula. The enacting formula is inside Preamble, not an Enacts element."},
            {"case_id": "r01_c252", "observation": "Old Body has outer sections 1-6, four AmendedText containers, one Definition container for children, and two level-3 Heading elements inside amendments. Three other headings are level 1. New Body has outer sections 1-4, two AmendedText containers, no Definition element and three level-1 headings. Nested amended section labels 7.1, 7.2, 7.3 are distinct from outer bill section labels."},
            {"case_id": "r01_c252", "observation": "Both Identification/ShortTitle elements are empty placeholders with status=unofficial. Their emptiness does not remove the separate, nonempty short-title section text in Body."},
            {"case_id": "r02_c224", "observation": "Both snapshots have two Summary provisions and ten Preamble provisions. The first Preamble provision contains the nonempty MarginalNote Preamble and an empty Text element. Eight recital text blocks follow; the final provision contains the enacting formula."},
            {"case_id": "r02_c224", "observation": "Both Bodies have six outer sections, five level-1 headings, two Definition containers under section 2, seven Subsection elements, and six Paragraph elements (a)-(f) under section 3 subsection (3). Definition terms are explicit DefinedTermEn/DefinedTermFr inline elements. No AmendedText containers occur."},
            {"case_id": "r02_c224", "observation": "The new Identification has Chapter metadata with an empty ConsolidatedNumber; that empty identification placeholder is separate from the empty preamble Text placeholder."},
            {"case_id": "r03_c281", "observation": "Both snapshots have three Summary provisions and an explicit Enacts/Provision/Text structure; no Preamble element occurs. Both Bodies have outer sections 1-8, six level-1 headings, eight AmendedText containers, and four SectionPiece containers. Amendments occur both directly under outer sections and under their subsections."},
            {"case_id": "r03_c281", "observation": "The new amendment in outer section 2 contains subsections (4), (5), and (6). Paragraph (b) of subsection (4) contains five Subparagraph elements (i)-(v). Subsection (6) carries DefinedTermEn in its Text and DefinitionRef in its MarginalNote, without a Definition container."},
            {"case_id": "r03_c281", "observation": "Old source has eight inline Ins elements within nonempty Text elements. These are inline text annotations, not eight independent replacement provisions. New source has no Ins elements. Neither snapshot has empty elements."},
            {"case_id": "all", "observation": "Across these six snapshots, no deletion-named, schedule-named or table-named element occurs. Insertion markup is present through change=ins attributes and, in the old C-281 source, inline Ins elements. This corpus therefore provides no real-source coverage for table, schedule or deletion-specific shapes."},
            {"case_id": "all", "observation": "HistoricalNote is nested inside MarginalNote in some headings; counting both whole subtrees as independent retained text would duplicate the same source text. The ordered text-slot inventory counts each decoded source text segment once."},
        ],
    }
    output = REVIEW_DIR / "development-source-inventory.json"
    output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({"output": str(output), "sha256": digest(output.read_bytes()), "sources": [
        {"case_id": r["case_id"], "side": r["side"], "elements": r["element_count"], "text_characters": r["decoded_text_characters"],
         "headings": len(r["headings"]), "definitions": len(r["definitions"]), "amendment_containers": len(r["amendment_containers"]),
         "empty_nodes": len(r["empty_nodes"])} for r in records]}, indent=2))


if __name__ == "__main__":
    main()
