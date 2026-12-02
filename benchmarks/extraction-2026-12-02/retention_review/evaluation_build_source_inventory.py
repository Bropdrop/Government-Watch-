#!/usr/bin/env python3
"""Independent, source-only XML inventory for the fixed six evaluation pairs.

No Government Watch production modules, extraction outputs, or network clients
are imported. Each element is stored once; ordered direct text and child slots
avoid repeating complete ancestor text. Text is the XML-decoded character data
reported by Expat, including whitespace and ordinary XML newline handling.
"""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import stat
from xml.parsers import expat


HERE = Path(__file__).resolve().parent
CORPUS = HERE.parent
CASE_IDS = ("e01_c226", "e02_c228", "e03_c244", "e04_c284", "e05_c295", "e06_c321")
MAX_BYTES = 2_000_000
MAX_NODES = 50_000
MAX_DEPTH = 128


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def read_regular(path: Path) -> bytes:
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_BYTES:
        raise ValueError("Inventory requires a bounded regular source file")
    raw = path.read_bytes()
    if len(raw) > MAX_BYTES:
        raise ValueError("Source exceeded inventory byte bound")
    return raw


def parse_nodes(raw: bytes) -> dict:
    if len(raw) > MAX_BYTES:
        raise ValueError("XML exceeds inventory bound")
    nodes = []
    stack = []
    counts = []
    outside_text = []
    comments = []
    parser = expat.ParserCreate()
    parser.buffer_text = True

    def forbidden(*_args):
        raise ValueError("DTD, entity declarations, external entities and processing instructions are forbidden")

    def start(name, attributes):
        if len(nodes) >= MAX_NODES or len(stack) >= MAX_DEPTH:
            raise ValueError("XML exceeds inventory shape bound")
        if stack:
            counts[-1][name] += 1
            parent = stack[-1]
            path = parent["path"] + "/" + name + "[" + str(counts[-1][name]) + "]"
            parent["content"].append({"child": path})
        else:
            if nodes:
                raise ValueError("Multiple XML roots")
            parent = None
            path = "/" + name
        node = {"order": len(nodes), "path": path, "name": name,
                "attributes": dict(sorted(attributes.items())),
                "parent": parent["path"] if parent else None, "content": []}
        nodes.append(node)
        stack.append(node)
        counts.append(Counter())

    def end(name):
        if not stack or stack[-1]["name"] != name:
            raise ValueError("Unbalanced XML inventory")
        stack.pop()
        counts.pop()

    def text(value):
        if not stack:
            if value.strip():
                raise ValueError("Unexpected XML text outside root")
            outside_text.append(value)
            return
        content = stack[-1]["content"]
        if content and "text" in content[-1]:
            content[-1]["text"] += value
        else:
            content.append({"text": value})

    def comment(value):
        comments.append({"parent": stack[-1]["path"] if stack else None,
                         "preceding_content_slots": len(stack[-1]["content"]) if stack else 0,
                         "text": value})

    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.CharacterDataHandler = text
    parser.CommentHandler = comment
    parser.StartDoctypeDeclHandler = forbidden
    parser.EntityDeclHandler = forbidden
    parser.ExternalEntityRefHandler = forbidden
    parser.ProcessingInstructionHandler = forbidden
    parser.SetParamEntityParsing(expat.XML_PARAM_ENTITY_PARSING_NEVER)
    parser.Parse(raw, True)
    if stack or not nodes:
        raise ValueError("Incomplete XML inventory")
    by_path = {node["path"]: node for node in nodes}

    def subtree_text(path):
        return "".join(slot["text"] if "text" in slot else subtree_text(slot["child"])
                       for slot in by_path[path]["content"])

    all_text = subtree_text(nodes[0]["path"])
    slots = [slot["text"] for node in nodes for slot in node["content"] if "text" in slot]
    return {"nodes": nodes, "comments": comments, "outside_text": "".join(outside_text),
            "statistics": {"elements": len(nodes), "direct_text_slots": len(slots),
                           "non_whitespace_direct_text_slots": sum(bool(x.strip()) for x in slots),
                           "decoded_characters": len(all_text),
                           "decoded_root_text_sha256": sha(all_text.encode("utf-8")),
                           "tag_counts": dict(sorted(Counter(node["name"] for node in nodes).items()))}}


def build_cases() -> list[dict]:
    selection_raw = read_regular(CORPUS / "selection.json")
    selected = json.loads(selection_raw)
    cases = [case for case in selected["cases"] if case["split"] == "post_freeze_evaluation"]
    if tuple(case["case_id"] for case in cases) != CASE_IDS:
        raise ValueError("The preselected evaluation list changed")
    output = []
    for case in cases:
        folder = CORPUS / "evaluation_sources" / case["case_id"]
        manifest_path = folder / "manifest.json"
        manifest_raw = read_regular(manifest_path)
        manifest = json.loads(manifest_raw)
        if manifest["case_id"] != case["case_id"] or manifest["split"] != case["split"]:
            raise ValueError("Source manifest routing mismatch")
        if manifest["selection_sha256"] != sha(selection_raw):
            raise ValueError("Source manifest selection mismatch")
        item = {"selection": case, "manifest_file": manifest_path.relative_to(CORPUS).as_posix(),
                "manifest_sha256": sha(manifest_raw), "acquisition_status": manifest["status"],
                "sources": {}}
        for side in ("old", "new"):
            source = manifest["sources"][side]
            result = {"acquisition_status": source["status"], "error": source["error"],
                      "discovery": source["discovery"], "documents": [], "xml": None}
            for record in source["documents"]:
                if record["file"] != f"sources/{side}.{record['kind']}" or record["kind"] not in {"html", "xml"}:
                    raise ValueError("Unexpected source path or kind")
                raw = read_regular(folder / record["file"])
                if len(raw) != record["bytes"] or sha(raw) != record["sha256"]:
                    raise ValueError("Source byte/hash mismatch")
                result["documents"].append(record)
                if record["kind"] == "xml":
                    result["xml"] = {"file": (folder / record["file"]).relative_to(CORPUS).as_posix(),
                                     "sha256": sha(raw), "bytes": len(raw), **parse_nodes(raw)}
            item["sources"][side] = result
        output.append(item)
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=HERE / "evaluation-source-inventory.json")
    parser.add_argument("--verify", type=Path, help="Check a sealed inventory without rewriting it")
    args = parser.parse_args()
    cases = build_cases()
    if args.verify:
        retained = json.loads(read_regular(args.verify))
        if retained["cases"] != cases:
            raise ValueError("Sealed source inventory no longer matches retained sources")
        if retained["builder_sha256"] != sha(Path(__file__).read_bytes()):
            raise ValueError("Inventory builder changed since sealing")
        print(json.dumps({"verified": True, "inventory_sha256": sha(args.verify.read_bytes()),
                          "cases": len(cases), "xml_documents": sum(s["xml"] is not None for c in cases for s in c["sources"].values())}))
        return
    record = {"schema_version": "1.0", "created_at_utc": datetime.now(timezone.utc).isoformat(),
              "method": "Independent source-only Expat inventory, sealed before extraction-output access. Unique elements and ordered direct text/child slots; no production parser imports.",
              "selection_sha256": sha(read_regular(CORPUS / "selection.json")),
              "builder_sha256": sha(Path(__file__).read_bytes()),
              "output_access_at_sealing": False, "model_api_calls": 0, "network_calls": 0,
              "limitations": ["Source inventory is assistant-authored, not independent human or legal review.",
                              "XML character data includes XML newline normalization and entity decoding, not raw-byte quotation.",
                              "Saved hashes bind retained records; they do not authenticate publisher signatures or retrieval times."],
              "cases": cases}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8") as stream:
        json.dump(record, stream, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        stream.write("\n")
    raw = args.out.read_bytes()
    print(json.dumps({"file": args.out.as_posix(), "sha256": sha(raw), "bytes": len(raw),
                      "cases": len(cases), "xml_documents": sum(s["xml"] is not None for c in cases for s in c["sources"].values())}))


if __name__ == "__main__":
    main()
