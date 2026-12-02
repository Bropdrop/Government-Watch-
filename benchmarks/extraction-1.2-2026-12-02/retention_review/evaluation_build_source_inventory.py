#!/usr/bin/env python3
"""Seal source-only facts for the six fixed profile 1.2 evaluation selections.

Reads selection.json, the six acquisition manifests and retained raw HTML/XML
only. The generic, independently written development source parser is reused by
hash; no production module, extraction result, test, or earlier review is read.
The normal invocation creates a new inventory exclusively. --verify is read-only.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from functools import lru_cache
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
from development_build_source_inventory import (  # noqa: E402
    MAX_BYTES, MAX_DEPTH, MAX_NODES, MAX_XML_BYTES, TitleContextParser,
    digest, parse_xml, read_regular,
)


HERE = Path(__file__).resolve().parent
CORPUS = HERE.parent
ROOT = HERE.parents[2]
HELPER = HERE / "development_build_source_inventory.py"
EXPECTED = (
    ("e01_c241", "C-241"), ("e02_c275", "C-275"),
    ("e03_c280", "C-280"), ("e04_c291", "C-291"),
    ("e05_c318", "C-318"), ("e06_c320", "C-320"),
)


def metadata_normalize(value: str) -> str:
    """The sole cross-format title normalization: whitespace and U+2019."""
    return " ".join(value.replace("\u2019", "'").split())


def html_inventory(raw: bytes, xml: dict | None) -> dict:
    parser = TitleContextParser()
    parser.feed(raw.decode("utf-8-sig"))
    parser.close()
    nodes = parser.nodes
    by_path = {node["path"]: node for node in nodes}

    @lru_cache(maxsize=None)
    def logical(path):
        return "".join(slot["text"] if "text" in slot else logical(slot["child"])
                       for slot in by_path[path]["content"])

    xml_titles = []
    if xml is not None:
        xml_by_path = {node["path"]: node for node in xml["nodes"]}

        def xml_logical(path):
            return "".join(slot["text"] if "text" in slot else xml_logical(slot["child"])
                           for slot in xml_by_path[path]["content"])

        for node in xml["nodes"]:
            if node["name"] == "LongTitle" and node["parent"] == "/Bill/Identification[1]":
                value = xml_logical(node["path"])
                xml_titles.append({"path": node["path"], "text": value,
                                   "normalized_text": metadata_normalize(value)})
    normalized_titles = {item["normalized_text"] for item in xml_titles}
    candidates = []
    keep, table_paths = set(), set()
    for node in nodes:
        value = logical(node["path"])
        reasons = []
        if metadata_normalize(value) in normalized_titles:
            reasons.append("matches_xml_identification_long_title_after_only_whitespace_and_U2019")
        if any(key == "ext:n" and val is not None and "LongTitle" in val
               for key, val in node["attributes"]):
            reasons.append("source_ext_n_mentions_LongTitle")
        if not reasons:
            continue
        ancestors = []
        parent, nearest_table = node["parent"], None
        while parent is not None:
            ancestor = by_path[parent]
            ancestors.append(parent)
            keep.add(parent)
            if nearest_table is None and ancestor["tag"] == "table":
                nearest_table = parent
            parent = ancestor["parent"]
        keep.add(node["path"])
        if nearest_table is not None:
            table_paths.add(nearest_table)
        candidates.append({"path": node["path"], "order": node["order"],
                           "reasons": reasons, "decoded_text": value,
                           "normalized_text": metadata_normalize(value),
                           "ancestor_paths": list(reversed(ancestors)),
                           "nearest_table": nearest_table})

    # Retain each relevant table once, including bill/stage labels and row order.
    # This includes body-table wording where it shares the title's source table.
    subtree_roots = table_paths | {item["path"] for item in candidates}
    heading_paths = []
    for node in nodes:
        if node["tag"] == "title" or any(key == "id" and value == "TableofContent"
                                          for key, value in node["attributes"]):
            heading_paths.append(node["path"])
            subtree_roots.add(node["path"])
            parent = node["parent"]
            while parent is not None:
                keep.add(parent)
                parent = by_path[parent]["parent"]
        if any(node["path"] == path or node["path"].startswith(path + "/")
               for path in subtree_roots):
            keep.add(node["path"])
    context_nodes = [node for node in nodes if node["path"] in keep]
    return {
        "convention": "Decoded lexical HTMLParser nodes; not browser DOM or visibility proof. Context ancestors may reference omitted navigation nodes.",
        "candidate_selection": "All LongTitle ext:n markers plus all complete elements matching the raw XML Identification LongTitle after whitespace/U+2019 only; selection precedes output access.",
        "xml_identification_long_titles": xml_titles,
        "title_candidates": candidates,
        "title_table_paths": sorted(table_paths),
        "document_header_paths": heading_paths,
        "context_nodes": context_nodes,
        "nesting_observations": parser.nesting_observations,
        "unclosed_tags": [node["path"] for node in parser.stack],
        "statistics": {"all_lexical_elements": len(nodes), "retained_unique_context_elements": len(context_nodes),
                       "title_candidates": len(candidates), "title_tables": len(table_paths)},
    }


def build_source_facts() -> dict:
    selection_file = CORPUS / "selection.json"
    selection_raw = read_regular(selection_file)
    selection = json.loads(selection_raw)
    chosen = [case for case in selection["cases"] if case["split"] == "post_freeze_evaluation"]
    if [(case["case_id"], case["bill_number"]) for case in chosen] != list(EXPECTED):
        raise ValueError("Fixed six-case evaluation selection differs")
    cases = []
    for selected in chosen:
        case_id, bill = selected["case_id"], selected["bill_number"]
        folder = CORPUS / "evaluation_sources" / case_id
        manifest_file = folder / "manifest.json"
        manifest_raw = read_regular(manifest_file)
        manifest = json.loads(manifest_raw)
        if (manifest["case_id"] != case_id or manifest["split"] != selected["split"]
                or manifest["selection_sha256"] != digest(selection_raw)
                or set(manifest["sources"]) != {"old", "new"}):
            raise ValueError("Acquisition manifest identity or selection binding differs")
        item = {"case_id": case_id, "bill_number": bill, "selected_case": selected,
                "manifest_file": manifest_file.relative_to(ROOT).as_posix(),
                "manifest_sha256": digest(manifest_raw),
                "acquisition_status": manifest["status"],
                "network_requests_as_recorded": manifest["network_requests"],
                "model_api_calls_as_recorded": manifest["model_api_calls"],
                "freeze_record_as_recorded": manifest["freeze_record"], "sources": {}}
        for side in ("old", "new"):
            source = manifest["sources"][side]
            record = {"acquisition": source, "xml": None, "html": None}
            observed = {}
            for document in source["documents"]:
                kind = document["kind"]
                if kind not in {"xml", "html"} or kind in observed or document["file"] != f"sources/{side}.{kind}":
                    raise ValueError("Unexpected or duplicated raw source path/kind")
                file = folder / document["file"]
                raw = read_regular(file)
                if len(raw) != document["bytes"] or digest(raw) != document["sha256"] or document["http_status"] != 200:
                    raise ValueError("Acquisition source length, hash or success record differs")
                observed[kind] = (file, raw)
            if source["status"] == "downloaded":
                if set(observed) != {"xml", "html"} or source["discovery"]["bill_number"] != bill:
                    raise ValueError("Downloaded side is incomplete or has different identity")
                if source["discovery"]["version"] != selected[f"{side}_version"]:
                    raise ValueError("Acquired publication does not match the selected slot")
            elif source["status"] != "failed":
                raise ValueError("Unrecognized acquisition side status")
            for kind in ("xml", "html"):
                if kind not in observed:
                    continue
                file, raw = observed[kind]
                payload = parse_xml(raw) if kind == "xml" else html_inventory(raw, record["xml"])
                record[kind] = {"file": file.relative_to(ROOT).as_posix(), "sha256": digest(raw),
                                "bytes": len(raw), **payload}
            item["sources"][side] = record
        cases.append(item)
    documents = [side[kind] for case in cases for side in case["sources"].values()
                 for kind in ("xml", "html") if side[kind] is not None]
    return {
        "selection_file": selection_file.relative_to(ROOT).as_posix(),
        "selection_sha256": digest(selection_raw), "cases": cases,
        "statistics": {
            "selected_pairs": len(cases),
            "complete_source_pairs": sum(case["acquisition_status"] == "downloaded" for case in cases),
            "incomplete_source_pairs": sum(case["acquisition_status"] != "downloaded" for case in cases),
            "failed_publication_sides": sum(side["acquisition"]["status"] == "failed" for case in cases for side in case["sources"].values()),
            "source_files": len(documents),
            "xml_documents": sum(side["xml"] is not None for case in cases for side in case["sources"].values()),
            "html_documents": sum(side["html"] is not None for case in cases for side in case["sources"].values()),
            "xml_elements": sum(side["xml"]["statistics"]["elements"] for case in cases for side in case["sources"].values() if side["xml"] is not None),
            "html_title_candidates": sum(side["html"]["statistics"]["title_candidates"] for case in cases for side in case["sources"].values() if side["html"] is not None),
            "network_requests_as_recorded": sum(case["network_requests_as_recorded"] for case in cases),
            "model_api_calls_as_recorded": sum(case["model_api_calls_as_recorded"] for case in cases),
        },
    }


def code_bindings() -> dict:
    return {"builder_file": Path(__file__).resolve().relative_to(ROOT).as_posix(),
            "builder_sha256": digest(read_regular(Path(__file__))),
            "generic_source_parser_file": HELPER.relative_to(ROOT).as_posix(),
            "generic_source_parser_sha256": digest(read_regular(HELPER))}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=HERE / "evaluation-source-inventory.json")
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()
    facts, bindings = build_source_facts(), code_bindings()
    if args.verify:
        raw = read_regular(args.verify)
        retained = json.loads(raw)
        if retained["source_facts"] != facts or retained["code_bindings"] != bindings:
            raise ValueError("Sealed source inventory or independent builder differs")
        if retained["output_access_at_sealing"] is not False or retained["production_code_access_at_sealing"] is not False:
            raise ValueError("Source-first attestation differs")
        print(json.dumps({"verified": True, "inventory_sha256": digest(raw), **facts["statistics"]}))
        return
    inventory = {
        "schema_version": "1.0", "kind": "independent_evaluation_source_inventory",
        "recorded_at_utc": datetime.now(timezone.utc).isoformat(),
        "output_access_at_sealing": False, "production_code_access_at_sealing": False,
        "code_bindings": bindings, "source_facts": facts,
        "resource_bounds": {"regular_file_bytes": MAX_BYTES, "xml_bytes": MAX_XML_BYTES,
                            "nodes_per_source": MAX_NODES, "depth_per_source": MAX_DEPTH},
        "limitations": [
            "Procedurally separate assistant inventory, not independent human, browser or legal qualification.",
            "Acquisition metadata is retained as recorded, not independently authenticated.",
            "Missing publications remain explicit; no extraction outcome has been inspected.",
            "XML logical wording means decoded text slots and child order, not byte-for-byte XML markup.",
            "HTML source facts establish lexical context, not visual rendering, visibility or general spoof resistance.",
        ],
    }
    with args.out.open("x", encoding="utf-8") as stream:
        json.dump(inventory, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")
    raw = read_regular(args.out)
    print(json.dumps({"file": str(args.out), "sha256": digest(raw), "bytes": len(raw),
                      **bindings, **facts["statistics"]}))


if __name__ == "__main__":
    main()
