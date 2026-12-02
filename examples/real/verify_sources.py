#!/usr/bin/env python3
"""Reproduce the scoped C-234 text from the committed official HTML snapshots.

This is an offline example check, not a general parliamentary HTML parser or
network authenticity verifier. It intentionally fails if the expected source
structure changes. No network access or model calls occur.
"""

from __future__ import annotations

import hashlib
import json
from html.parser import HTMLParser
from pathlib import Path


class Node:
    def __init__(self, tag: str, attrs: dict[str, str | None]):
        self.tag = tag
        self.attrs = attrs
        self.children: list[Node | str] = []

    def text(self) -> str:
        return "".join(c.text() if isinstance(c, Node) else c for c in self.children)


class SnapshotParser(HTMLParser):
    VOID = frozenset(
        "area base br col embed hr img input link meta param source track wbr".split()
    )

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Node("document", {})
        self.stack = [self.root]
        self.nodes: list[Node] = []

    def handle_starttag(self, tag, attrs):
        node = Node(tag, dict(attrs))
        self.stack[-1].children.append(node)
        self.nodes.append(node)
        if tag not in self.VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in self.VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                return

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def extract_clause(snapshot: bytes, version: str) -> str:
    """Join the amendment instruction and proposed paragraph with two newlines.

    Decode UTF-8 and HTML entities. Keep all text characters inside the selected
    source elements, including EN SPACE and ZERO WIDTH JOINER. Discard markup,
    surrounding navigation and insertion-decoration announcements by selecting
    only the two substantive elements. Add a final LF. Do not normalize words,
    typography, spaces, or Unicode.
    """
    if version not in {"first", "third"}:
        raise ValueError("Expected first or third reading snapshot")
    parser = SnapshotParser()
    parser.feed(snapshot.decode("utf-8"))
    parser.close()
    lead_prefix = "1\u2002(1)\u2002The definition eligible farming machinery"
    paragraph_prefix = "(b.\u200d1)\u2002property used for the purpose"
    lead_tag, paragraph_tag = ("div", "div") if version == "first" else ("h4", "p")

    def select(tag: str, prefix: str) -> str:
        matches = [
            n.text()
            for n in parser.nodes
            if n.tag == tag
            and (version != "first" or n.attrs.get("lang") == "en-ca")
            and n.text().startswith(prefix)
        ]
        if len(matches) != 1:
            raise ValueError(f"Expected one {version} {tag} element; got {len(matches)}")
        return matches[0]

    return select(lead_tag, lead_prefix) + "\n\n" + select(paragraph_tag, paragraph_prefix) + "\n"


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def canonical_hash(value) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return sha256(raw.encode("utf-8"))


def verify(directory: Path) -> None:
    manifest = json.loads((directory / "source_manifest.json").read_text(encoding="utf-8"))
    pair = json.loads((directory / "pair.json").read_text(encoding="utf-8"))
    candidates = json.loads((directory / "candidates.json").read_text(encoding="utf-8"))
    audits = json.loads((directory / "audits.json").read_text(encoding="utf-8"))
    for side, version in (("old", "first"), ("new", "third")):
        source = manifest["sources"][side]
        snapshot = (directory / source["snapshot_file"]).read_bytes()
        if sha256(snapshot) != source["snapshot_sha256"]:
            raise ValueError(f"{side} snapshot hash differs from manifest")
        extracted = extract_clause(snapshot, version)
        saved = (directory / source["extracted_text_file"]).read_bytes()
        if extracted.encode("utf-8") != saved:
            raise ValueError(f"{side} saved excerpt does not reproduce from snapshot")
        if sha256(saved) != source["extracted_text_sha256"]:
            raise ValueError(f"{side} excerpt hash differs from manifest")
        if pair[side]["text"] != extracted:
            raise ValueError(f"{side} pair text differs from extracted source scope")
        if pair[side]["source_url"] != source["url"]:
            raise ValueError(f"{side} URL metadata differs from source manifest")
    if canonical_hash(pair) != audits["pair_sha256"]:
        raise ValueError("Audit envelope is not bound to the current pair")
    for finding in candidates["findings"]:
        finding_id = finding["finding_id"]
        if canonical_hash(finding) != audits["finding_sha256"][finding_id]:
            raise ValueError(f"Audit envelope is not bound to finding {finding_id}")
        for side in ("old", "new"):
            quote = finding[f"{side}_quote"]
            if quote is not None and pair[side]["text"].count(quote) != 1:
                raise ValueError(f"{finding_id} {side} quote is missing or ambiguous")
        for context in finding["context_quotes"]:
            if pair[context["side"]]["text"].count(context["quote"]) != 1:
                raise ValueError(f"{finding_id} context quote is missing or ambiguous")


if __name__ == "__main__":
    verify(Path(__file__).resolve().parent)
    print("PASS: source snapshots reproduce both scoped texts; quotes and replay bindings match.")
    print("Limits: offline snapshot integrity only; no current-law or independent-review claim.")
