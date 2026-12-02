#!/usr/bin/env python3
"""Independent source-only inventory for the four profile 1.2 development pairs.

Only the eight retained XML/HTML source snapshots and their original acquisition
manifests are read. No Government Watch code, extraction outputs, tests or earlier
retention reviews are imported. Element records contain ordered direct character
data and child references; complete ancestor text is not duplicated.
"""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import stat
from xml.parsers import expat


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OLD_CORPUS = ROOT / "benchmarks/extraction-2026-12-02"
CASES = (
    ("r01_c226", "e01_c226", "C-226"),
    ("r02_c228", "e02_c228", "C-228"),
    ("r03_c295", "e05_c295", "C-295"),
    ("r04_c321", "e06_c321", "C-321"),
)
MAX_BYTES = 8_000_000
MAX_XML_BYTES = 2_000_000
MAX_NODES = 50_000
MAX_DEPTH = 128
VOID_HTML = {"area", "base", "br", "col", "embed", "hr", "img", "input",
             "link", "meta", "param", "source", "track", "wbr"}


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def read_regular(path: Path) -> bytes:
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_BYTES:
        raise ValueError("Inventory inputs must be bounded regular files")
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("Inventory byte limit exceeded")
    return raw


def parse_xml(raw: bytes) -> dict:
    if len(raw) > MAX_XML_BYTES:
        raise ValueError("XML inventory byte limit exceeded")
    parser = expat.ParserCreate()
    parser.buffer_text = True
    nodes, stack, counts, comments, outside_text = [], [], [], [], []

    def forbidden(*_args):
        raise ValueError("DTD, entity declarations, external entities and processing instructions are forbidden")

    def start(name, attributes):
        if len(nodes) >= MAX_NODES or len(stack) >= MAX_DEPTH:
            raise ValueError("XML inventory shape limit exceeded")
        if stack:
            counts[-1][name] += 1
            parent = stack[-1]
            path = parent["path"] + "/" + name + "[" + str(counts[-1][name]) + "]"
            parent["content"].append({"child": path})
        else:
            if nodes:
                raise ValueError("Multiple XML roots")
            parent, path = None, "/" + name
        node = {"order": len(nodes), "path": path, "name": name,
                "attributes": dict(sorted(attributes.items())),
                "parent": parent["path"] if parent else None, "content": []}
        nodes.append(node)
        stack.append(node)
        counts.append(Counter())

    def end(name):
        if not stack or stack[-1]["name"] != name:
            raise ValueError("XML inventory nesting mismatch")
        stack.pop()
        counts.pop()

    def data(value):
        if not stack:
            if value.strip():
                raise ValueError("Substantive text outside XML root")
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
    parser.CharacterDataHandler = data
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

    def logical(path):
        return "".join(slot["text"] if "text" in slot else logical(slot["child"])
                       for slot in by_path[path]["content"])

    continuations = []
    for node in nodes:
        if node["name"] != "ContinuedDefinition":
            continue
        siblings = [slot["child"] for slot in by_path[node["parent"]]["content"] if "child" in slot]
        position = siblings.index(node["path"])
        preceding = by_path[siblings[position - 1]] if position else None
        terms = [candidate for candidate in nodes if preceding is not None
                 and candidate["path"].startswith(preceding["path"] + "/")
                 and candidate["name"] in {"DefinedTermEn", "DefinedTermFr"}]
        continuations.append({"path": node["path"], "parent": node["parent"],
                              "preceding_sibling": preceding["path"] if preceding else None,
                              "preceding_sibling_role": preceding["name"] if preceding else None,
                              "preceding_defined_terms": [{"path": term["path"], "role": term["name"],
                                                           "text": logical(term["path"])} for term in terms],
                              "text": logical(node["path"]),
                              "basis": "Observed direct sibling order; no legal-effect interpretation."})
    clauses = [{"path": node["path"], "parent": node["parent"],
                "children": [slot["child"] for slot in node["content"] if "child" in slot]}
               for node in nodes if node["name"] == "Clause"]
    all_text = logical(nodes[0]["path"])
    slots = [slot["text"] for node in nodes for slot in node["content"] if "text" in slot]
    return {"nodes": nodes, "comments": comments, "outside_text": "".join(outside_text),
            "continued_definition_contexts": continuations, "clause_contexts": clauses,
            "statistics": {"elements": len(nodes), "direct_text_slots": len(slots),
                           "non_whitespace_direct_text_slots": sum(bool(value.strip()) for value in slots),
                           "decoded_characters": len(all_text),
                           "decoded_root_text_sha256": digest(all_text.encode("utf-8")),
                           "tag_counts": dict(sorted(Counter(node["name"] for node in nodes).items()))}}


class TitleContextParser(HTMLParser):
    """Record lexical HTML title context without implementing a browser DOM."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.nodes, self.stack, self.nesting_observations = [], [], []
        self.counts = [Counter()]

    def handle_starttag(self, tag, attributes):
        if len(self.nodes) >= MAX_NODES or len(self.stack) >= MAX_DEPTH:
            raise ValueError("HTML inventory shape limit exceeded")
        self.counts[-1][tag] += 1
        parent = self.stack[-1] if self.stack else None
        path = (parent["path"] if parent else "") + "/" + tag + "[" + str(self.counts[-1][tag]) + "]"
        node = {"order": len(self.nodes), "path": path, "tag": tag,
                "attributes": [[key, value] for key, value in attributes],
                "parent": parent["path"] if parent else None, "content": []}
        if parent is not None:
            parent["content"].append({"child": path})
        self.nodes.append(node)
        if tag not in VOID_HTML:
            self.stack.append(node)
            self.counts.append(Counter())

    def handle_startendtag(self, tag, attributes):
        self.handle_starttag(tag, attributes)
        if tag not in VOID_HTML:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        found = next((i for i in range(len(self.stack) - 1, -1, -1) if self.stack[i]["tag"] == tag), None)
        if found is None:
            if tag not in VOID_HTML:
                self.nesting_observations.append({"unmatched_end_tag": tag})
            return
        if found != len(self.stack) - 1:
            self.nesting_observations.append({"end_tag": tag,
                                              "lexically_open_children": [node["path"] for node in self.stack[found + 1:]]})
        del self.stack[found:]
        del self.counts[found + 1:]

    def handle_data(self, value):
        if self.stack:
            content = self.stack[-1]["content"]
            if content and "text" in content[-1]:
                content[-1]["text"] += value
            else:
                content.append({"text": value})

    def result(self):
        by_path = {node["path"]: node for node in self.nodes}

        def logical(path):
            return "".join(slot["text"] if "text" in slot else logical(slot["child"])
                           for slot in by_path[path]["content"])

        matches = [node for node in self.nodes
                   if any(key == "ext:n" and value is not None and "LongTitle" in value
                          for key, value in node["attributes"])]
        observations = []
        for node in matches:
            ancestors, parent = [], node["parent"]
            while parent:
                item = by_path[parent]
                ancestors.append({key: item[key] for key in ("path", "tag", "attributes")})
                parent = item["parent"]
            descendants = [item for item in self.nodes if item["path"].startswith(node["path"] + "/")]
            observations.append({"node": node, "decoded_text": logical(node["path"]),
                                 "normalized_text": " ".join(logical(node["path"]).split()),
                                 "ancestors": list(reversed(ancestors)), "descendants": descendants})
        headings = [{key: node[key] for key in ("path", "tag", "attributes")}
                    for node in self.nodes if any(key == "id" and value == "TableofContent"
                                                 for key, value in node["attributes"])]
        return {"convention": "Python HTMLParser lexical nesting and decoded character data; not browser DOM or visibility proof.",
                "title_nodes": observations, "document_headers": headings,
                "nesting_observations": self.nesting_observations,
                "unclosed_tags": [node["path"] for node in self.stack]}


def parse_html(raw: bytes) -> dict:
    reader = TitleContextParser()
    reader.feed(raw.decode("utf-8-sig"))
    reader.close()
    return reader.result()


def build_cases() -> list[dict]:
    cases = []
    for case_id, old_id, bill in CASES:
        folder = OLD_CORPUS / "evaluation_sources" / old_id
        manifest_path = folder / "manifest.json"
        manifest_raw = read_regular(manifest_path)
        manifest = json.loads(manifest_raw)
        if manifest["case_id"] != old_id or manifest["status"] != "downloaded":
            raise ValueError("Original source manifest identity or completeness differs")
        item = {"case_id": case_id, "bill_number": bill, "prior_case_id": old_id,
                "manifest_file": manifest_path.relative_to(ROOT).as_posix(),
                "manifest_sha256": digest(manifest_raw), "sources": {}}
        for side in ("old", "new"):
            source = manifest["sources"][side]
            if source["status"] != "downloaded" or source["discovery"]["bill_number"] != bill:
                raise ValueError("Source publication status or bill identity differs")
            record = {"discovery": source["discovery"], "documents": []}
            for document in source["documents"]:
                kind = document["kind"]
                if kind not in {"xml", "html"} or document["file"] != f"sources/{side}.{kind}":
                    raise ValueError("Unexpected source file path")
                path = folder / document["file"]
                raw = read_regular(path)
                if len(raw) != document["bytes"] or digest(raw) != document["sha256"]:
                    raise ValueError("Original source byte/hash binding differs")
                record["documents"].append(document)
                record[kind] = {"file": path.relative_to(ROOT).as_posix(), "sha256": digest(raw),
                                "bytes": len(raw), **(parse_xml(raw) if kind == "xml" else parse_html(raw))}
            if {document["kind"] for document in record["documents"]} != {"xml", "html"}:
                raise ValueError("Missing source kind")
            item["sources"][side] = record
        cases.append(item)
    return cases


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=HERE / "development-source-inventory.json")
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()
    cases = build_cases()
    script_sha = digest(read_regular(Path(__file__)))
    if args.verify:
        retained = json.loads(read_regular(args.verify))
        if retained["cases"] != cases or retained["builder_sha256"] != script_sha:
            raise ValueError("Sealed inventory or builder differs")
        print(json.dumps({"verified": True, "pairs": len(cases), "xml_documents": 8,
                          "inventory_sha256": digest(read_regular(args.verify))}))
        return
    inventory = {"schema_version": "1.0", "kind": "independent_development_source_inventory",
                 "recorded_at_utc": datetime.now(timezone.utc).isoformat(),
                 "output_access_at_sealing": False,
                 "production_code_access_at_sealing": False,
                 "builder_sha256": script_sha,
                 "source_scope": "Eight original XML and HTML snapshots and their acquisition manifests only.",
                 "cases": cases,
                 "limits": ["Procedurally separate assistant inventory, not independent human or legal review.",
                            "The inventory preserves source facts; it does not assert current law or legal effect.",
                            "HTML ancestry is lexical parser context, not a browser visibility or rendering claim."]}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8") as stream:
        json.dump(inventory, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")
    raw = read_regular(args.out)
    print(json.dumps({"file": str(args.out), "sha256": digest(raw), "bytes": len(raw),
                      "pairs": len(cases), "xml_documents": 8,
                      "xml_elements": sum(side["xml"]["statistics"]["elements"] for case in cases for side in case["sources"].values()),
                      "html_title_nodes": sum(len(side["html"]["title_nodes"]) for case in cases for side in case["sources"].values())}))


if __name__ == "__main__":
    main()
