#!/usr/bin/env python3
"""Independent source inventory: stdlib only; never imports the production extractor."""
import argparse
from collections import Counter
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

PROVISIONS = {"Section", "Subsection", "Paragraph", "Subparagraph", "Clause", "Subclause"}
INLINE = {"DefinedTermEn", "DefinedTermFr", "DefinitionRef", "XRefExternal", "Ins", "Del", "Keep", "Emphasis"}
READING = INLINE | {"Text", "Label", "LongTitle", "RunningHead", "TitleText", "MarginalNote", "HistoricalNote"}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def display(value):
    # Display comparison only. The inventory always retains original Unicode values.
    return re.sub(r"\s+", " ", value.replace("\u00ad", "")).strip()


def attr_name(name):
    return name.replace("{http://www.w3.org/XML/1998/namespace}", "xml:")


def inventory_xml(raw):
    root = ET.fromstring(raw)
    nodes, slots, paths, parents = [], [], {}, {}

    def walk(el, path, parent, position):
        paths[el], parents[el] = path, parent
        node = {
            "path": path, "tag": el.tag, "parent_path": paths.get(parent),
            "document_order": len(nodes) + 1, "position_in_parent": position,
            "attributes": {attr_name(k): v for k, v in el.attrib.items()},
            "children": [], "text_raw": el.text, "tail_raw": el.tail,
        }
        nodes.append(node)

        def slot(value, kind, anchor, owner):
            if value is None:
                return
            slots.append({
                "slot_id": paths[anchor] + "/" + kind + "()",
                "document_order": len(slots) + 1, "kind": kind,
                "anchor_path": paths[anchor], "owner_path": paths.get(owner),
                "value_raw": value, "value_display": display(value),
                "non_whitespace": bool(value.strip()), "utf8_sha256": sha(value.encode()),
            })

        slot(el.text, "text", el, el)
        counts = Counter()
        for i, child in enumerate(el, 1):
            counts[child.tag] += 1
            child_path = f"{path}/{child.tag}[{counts[child.tag]}]"
            node["children"].append(child_path)
            walk(child, child_path, el, i)
            slot(child.tail, "tail", child, el)

    walk(root, f"/{root.tag}[1]", None, 1)
    by_path = {n["path"]: n for n in nodes}

    def ancestors(el):
        result = []
        while parents[el] is not None:
            el = parents[el]
            result.append(el)
        return result[::-1]

    def value(el):
        return "".join(el.itertext())

    def own_child_text(el, tag):
        return [value(ch) for ch in el if ch.tag == tag]

    def context(el):
        return [{
            "path": paths[a], "tag": a.tag,
            "labels_raw": own_child_text(a, "Label"),
            "own_text_raw": own_child_text(a, "Text"),
        } for a in ancestors(el) if a.tag in PROVISIONS]

    readings, notes, inline, amendments, numbered = [], [], [], [], []
    for el in root.iter():
        path = paths[el]
        if el.tag in READING:
            readings.append({
                "path": path, "tag": el.tag, "value_raw": value(el),
                "value_display": display(value(el)),
                "ordered_slot_ids": [s["slot_id"] for s in slots if s["anchor_path"] == path and s["kind"] == "text" or s["anchor_path"].startswith(path + "/")],
            })
        if el.tag == "MarginalNote":
            parent = parents[el]
            siblings = list(parent)
            labels = [ch for ch in siblings if ch.tag == "Label"]
            notes.append({
                "path": path, "value_raw": value(el), "owner_path": paths[parent],
                "owner_tag": parent.tag, "owner_labels_raw": [value(ch) for ch in labels],
                "position_in_owner": siblings.index(el) + 1,
                "precedes_owner_label": bool(labels) and siblings.index(el) < siblings.index(labels[0]),
                "provision_ancestors": context(el),
            })
        if el.tag in INLINE:
            inline.append({
                "path": path, "tag": el.tag, "value_raw": value(el),
                "parent_path": paths.get(parents[el]),
                "parent_tag": parents[el].tag if parents[el] is not None else None,
                "ancestor_paths": [paths[a] for a in ancestors(el)],
                "attributes": by_path[path]["attributes"],
                "children": by_path[path]["children"],
                "provision_ancestors": context(el),
            })
        if el.tag == "AmendedText":
            ctx = context(el)
            amendments.append({
                "path": path, "parent_path": paths[parents[el]], "parent_tag": parents[el].tag,
                "attributes": by_path[path]["attributes"], "children": by_path[path]["children"],
                "provision_ancestors": ctx,
                "conditional_ancestors": [a for a in ctx if any(display(t).startswith("If ") for t in a["own_text_raw"])],
                "descendant_provisions": [{"path": paths[d], "tag": d.tag, "labels_raw": own_child_text(d, "Label")} for d in el.iter() if d.tag in PROVISIONS],
            })
        if el.tag in PROVISIONS:
            numbered.append({"path": path, "tag": el.tag, "parent_path": paths.get(parents[el]), "labels_raw": own_child_text(el, "Label"), "provision_ancestors": context(el)})
    headings = []
    for body in root.iter("Body"):
        current = None
        for child in body:
            if child.tag == "Heading":
                current = {"path": paths[child], "attributes": by_path[paths[child]]["attributes"], "titles_raw": own_child_text(child, "TitleText"), "following_sibling_provisions": []}
                headings.append(current)
            elif child.tag in PROVISIONS and current:
                current["following_sibling_provisions"].append(paths[child])
    return {
        "root_path": paths[root],
        "counts": {"elements": len(nodes), "direct_text_slots": len(slots), "non_whitespace_direct_text_slots": sum(s["non_whitespace"] for s in slots), "attributes": sum(len(n["attributes"]) for n in nodes), "tags": dict(sorted(Counter(n["tag"] for n in nodes).items()))},
        "long_title_raw": value(root.find("./Identification/LongTitle")),
        "elements": nodes, "direct_text_slots": slots, "reading_containers": readings,
        "associations": {"marginal_notes": notes, "semantic_inline": inline, "amended_text": amendments, "numbered_provisions": numbered, "heading_scopes": headings},
    }


class HTMLInventory(HTMLParser):
    VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.nodes, self.root_counts = [], [], Counter()

    def handle_starttag(self, tag, attrs):
        parent = self.stack[-1] if self.stack else None
        counts = parent["counts"] if parent else self.root_counts
        counts[tag] += 1
        path = (parent["path"] if parent else "") + f"/{tag}[{counts[tag]}]"
        node = {"path": path, "tag": tag, "attrs": dict(attrs), "parts": [], "counts": Counter(), "children": [], "line": self.getpos()[0], "start_tag": self.get_starttag_text()}
        if parent:
            parent["children"].append(node)
        self.nodes.append(node)
        if tag not in self.VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in self.VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i]["tag"] == tag:
                self.stack = self.stack[:i]
                return

    def handle_data(self, text):
        for node in self.stack:
            node["parts"].append(text)


def inventory_html(raw, long_title):
    parser = HTMLInventory()
    parser.feed(raw.decode("utf-8-sig"))
    rows = []
    for node in parser.nodes:
        tag, attrs = node["tag"], node["attrs"]
        text = "".join(node["parts"])
        roles = []
        if tag == "title":
            roles.append("page_title")
        if tag == "meta" and (attrs.get("name", "").lower() in {"description", "documenttitle"} or attrs.get("property", "") in {"og:title", "og:description"}):
            roles.append("page_title_metadata")
            text = attrs.get("content", "")
        if "longtitle" in attrs.get("class", "").lower():
            roles.append("printed_long_title")
        if display(text) == display(long_title) and not any(display("".join(ch["parts"])) == display(long_title) for ch in node["children"]):
            roles.append("matches_xml_long_title")
        if tag in {"h1", "h2"}:
            roles.append("heading_context")
        if roles:
            rows.append({"path": node["path"], "tag": tag, "attributes": attrs, "source_line": node["line"], "start_tag_raw": node["start_tag"], "roles": roles, "value_raw": text, "value_display": display(text)})
    return {"title_contexts": rows}


def build(source_root, cases):
    result = {
        "schema": "government-watch-independent-source-inventory/1.0",
        "source_first_scope": "Only frozen source XML, source HTML and source manifests were read to create this inventory. Production code, tests, extracted outputs and result reports were not consulted.",
        "retention_requirements": [
            {"id": "source_identity", "rule": "Each reviewed representation must identify the exact source document by its raw SHA-256, version and source URL; the source bytes must match the frozen manifest."},
            {"id": "direct_slots", "rule": "Every non-whitespace direct text and tail occurrence must remain recoverable with its exact raw value, anchor, owner and document order. Aggregate presence of the same words elsewhere is insufficient."},
            {"id": "source_topology", "rule": "Every XML element, parent-child edge, ordered child list, source tag and source attribute must remain auditable. Empty elements, wrappers, repeated labels and absent versus present attributes remain distinct."},
            {"id": "reading_containers", "rule": "Each inventoried reading container must retain its ordered descendant text. A display representation may apply the documented display normalization; it must not silently drop an annotation or attach it to the wrong occurrence."},
            {"id": "annotation_ownership", "rule": "Marginal notes must retain their immediate provision or heading owner and order relative to the owner's label, including a note before a Paragraph label."},
            {"id": "inline_semantics", "rule": "Defined terms, definition references, external references, insertions and formatting wrappers must retain their separate roles, exact values, parent nesting and attributes. Nested Ins within DefinedTermEn or DefinitionRef must remain demonstrable."},
            {"id": "amendment_scope", "rule": "Each AmendedText occurrence must remain associated with its complete enclosing provision chain, target text and conditional ancestors. Repeated replacement text in a different conditional branch cannot satisfy an occurrence."},
            {"id": "title_provenance", "rule": "Version-specific XML LongTitle and matching printed HTML title contexts must remain distinguishable from HTML page-level metadata or discovery titles. A conflict must not silently replace a version-specific source title."},
            {"id": "heading_scope", "rule": "Heading level, title, historical note and ordered following provision scope must remain auditable, including new headings and sections that occur in only one version."},
        ],
        "normalization": {"paths": "Absolute XML paths use tag-name sibling ordinals, including [1]; attributes use original names, with the XML namespace represented as xml:.", "text_slots": "All non-null XML .text and .tail values, in document reading order. A tail is anchored to its preceding child but owned by that child's parent. Raw decoded Unicode is authoritative.", "display": "Collapse Unicode whitespace to one ASCII space, strip surrounding whitespace, remove U+00AD soft hyphen. No other character replacement or token joining is applied.", "html": "HTML title contexts are decoded with HTMLParser; source line and original start tag identify source evidence. HTML page metadata is contextual, not a substitute for the version-specific XML LongTitle."},
        "source_root": str(source_root), "case_ids": cases, "cases": [],
    }
    for case in cases:
        base = source_root / case
        manifest_raw = (base / "manifest.json").read_bytes()
        manifest = json.loads(manifest_raw)
        item = {"case_id": case, "manifest": {"path": str(base / "manifest.json"), "sha256": sha(manifest_raw), "bytes": len(manifest_raw)}, "versions": {}}
        for side in ("old", "new"):
            source = manifest["sources"][side]
            entry = {"discovery": source["discovery"], "documents": {}}
            for kind in ("xml", "html"):
                path = base / "sources" / f"{side}.{kind}"
                raw = path.read_bytes()
                mdoc = next(d for d in source["documents"] if d["kind"] == kind)
                if sha(raw) != mdoc["sha256"] or len(raw) != mdoc["bytes"]:
                    raise ValueError(f"Manifest identity mismatch: {path}")
                entry["documents"][kind] = {"path": str(path), "sha256": sha(raw), "bytes": len(raw), "manifest_identity_matches": True, "source_url": mdoc["url"]}
                if kind == "xml":
                    entry["xml"] = inventory_xml(raw)
                else:
                    entry["html"] = inventory_html(raw, entry["xml"]["long_title_raw"])
            item["versions"][side] = entry
        result["cases"].append(item)
    versions = [v for c in result["cases"] for v in c["versions"].values()]
    result["totals"] = {"cases": len(cases), "xml_documents": len(versions), "html_documents": len(versions), "xml_elements": sum(v["xml"]["counts"]["elements"] for v in versions), "xml_direct_text_slots": sum(v["xml"]["counts"]["direct_text_slots"] for v in versions), "xml_attributes": sum(v["xml"]["counts"]["attributes"] for v in versions)}
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-root", type=Path, required=True)
    p.add_argument("--cases", nargs="+", required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    result = build(args.source_root, args.cases)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"output": str(args.output), "sha256": sha(args.output.read_bytes()), "totals": result["totals"]}, sort_keys=True))


if __name__ == "__main__":
    main()
