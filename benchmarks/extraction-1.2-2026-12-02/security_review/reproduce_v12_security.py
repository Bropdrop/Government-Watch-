#!/usr/bin/env python3
"""Bounded independent profile 1.2 probes; no network or model calls.

The archived intermediate parser is review evidence, never a production module.
Wall-clock observations are descriptive only; the continuation-complexity gate
uses deterministic text-visit counts rather than a machine-speed threshold.
"""

from __future__ import annotations

import argparse
import contextlib
import copy
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys
from time import perf_counter
from unittest.mock import patch
from xml.etree import ElementTree as ET


ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from government_watch.contracts import ContractError
from government_watch.acquisition import _crosscheck
from government_watch import parliament_xml as current_xml
from government_watch.parliament_http import ParliamentHTTPError, discover_document


BEFORE_SHA = "80b356764bbe0399c77ccbb9cb81639f168aa17978916c104f21236053db4c89"
SOURCE_ROOT = ROOT / "benchmarks/extraction-2026-12-02/evaluation_sources"
DEVELOPMENT_CASES = ("e01_c226", "e02_c228", "e05_c295", "e06_c321")


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def source(case: str, side: str = "old", kind: str = "xml") -> tuple[bytes, dict]:
    require(case in DEVELOPMENT_CASES and side in {"old", "new"}, "Only authorized development sources may be used")
    folder = SOURCE_ROOT / case
    manifest = json.loads((folder / "manifest.json").read_bytes())
    record = manifest["sources"][side]
    raw = (folder / "sources" / f"{side}.{kind}").read_bytes()
    saved = [item for item in record["documents"] if item["kind"] == kind]
    require(len(saved) == 1 and saved[0]["sha256"] == sha(raw)
            and saved[0]["bytes"] == len(raw), "Retained development source changed")
    return raw, record["discovery"]


def parse(raw: bytes, discovery: dict, module=current_xml) -> dict:
    return module.parse_bill_xml(
        raw, **{key: discovery[key] for key in ("parliament", "session", "bill_number", "language")},
        source_url=discovery["xml_url"], expected_version=discovery["version"], extraction_version="1.2")


def xml_observation(raw: bytes, discovery: dict, module=current_xml) -> dict:
    try:
        output = parse(raw, discovery, module)
    except ContractError as exc:
        return {"status": "rejected", "reason": str(exc)}
    wording = [segment["text"] for segment in output["segments"] if not segment.get("generated", False)]
    return {"status": "available", "canonical_sha256": sha(output["document"]["text"].encode()),
            "source_sequence_sha256": sha(json.dumps(wording, ensure_ascii=False).encode()),
            "source_segments": len(wording)}


def continuation_fragment(count: int) -> tuple[bytes, dict]:
    raw, discovery = source("e05_c295")
    root = ET.fromstring(raw)
    piece = root.find("Body/Section/AmendedText/SectionPiece")
    piece.clear()
    for index in range(count):
        definition = ET.SubElement(piece, "Definition", {"change": "ins"})
        head = ET.SubElement(definition, "Text")
        term = ET.SubElement(head, "DefinedTermEn")
        term.text, term.tail = f"term{index}", " means"
        paragraph = ET.SubElement(definition, "Paragraph")
        ET.SubElement(paragraph, "Label").text = "(a)"
        ET.SubElement(paragraph, "Text").text = "item;"
        continuation = ET.SubElement(piece, "ContinuedDefinition", {"change": "ins"})
        body = ET.SubElement(continuation, "Text")
        body.text = "It does not include item. ("
        term = ET.SubElement(body, "DefinedTermFr")
        term.text, term.tail = f"fr{index}", ")"
    return ET.tostring(root, encoding="utf-8"), discovery


def archived_parser():
    path = HERE / "before_continuation_index_parliament_xml.py"
    require(sha(path.read_bytes()) == BEFORE_SHA, "Archived intermediate parser changed")
    spec = importlib.util.spec_from_file_location("government_watch._v12_before_continuation_index", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def count_term_visits(module, raw, discovery):
    original = module._text
    visits = 0

    def measured(node):
        nonlocal visits
        if node.tag == "DefinedTermEn":
            visits += 1
        return original(node)

    start = perf_counter()
    with patch.object(module, "_text", measured):
        observation = xml_observation(raw, discovery, module)
    return {"defined_term_text_visits": visits, "seconds": perf_counter() - start,
            "outcome": observation}


def continuation_complexity():
    before = archived_parser()
    result = []
    for count in (100, 200, 400):
        raw, discovery = continuation_fragment(count)
        old, new = count_term_visits(before, raw, discovery), count_term_visits(current_xml, raw, discovery)
        require(old["defined_term_text_visits"] >= count * count, "Archived quadratic work was not reproduced")
        require(new["defined_term_text_visits"] <= 10 * count, "Current continuation work exceeds the linear visit bound")
        require(old["outcome"] == new["outcome"], "Continuation optimization changed extraction output or rejection")
        result.append({"definition_continuation_pairs": count, "input_bytes": len(raw),
                       "input_sha256": sha(raw), "before": old, "after": new})
    return result


def xml_controls():
    rows = []

    def reject(name, raw, discovery):
        observed = xml_observation(raw, discovery)
        require(observed["status"] == "rejected", "XML control was accepted: " + name)
        rows.append({"name": name, "input_sha256": sha(raw), "expected": "rejected", "observed": observed})

    original, discovery = source("e05_c295")
    for name in ("orphan_continuation", "repeated_continuation", "casefold_duplicate_term",
                 "completed_definition_target", "cross_parent_continuation", "split_marker_in_continuation"):
        root = ET.fromstring(original)
        piece = root.find("Body/Section/AmendedText/SectionPiece")
        definition, continuation = piece[1], piece[2]
        if name == "orphan_continuation":
            piece.remove(continuation)
            piece.insert(0, continuation)
        elif name == "repeated_continuation":
            piece.append(copy.deepcopy(continuation))
        elif name == "casefold_duplicate_term":
            piece[0].find("Text/DefinedTermEn").text = "  MANAGER\t"
        elif name == "completed_definition_target":
            ET.SubElement(definition.find("Text"), "DefinedTermFr").text = "already-complete"
        elif name == "cross_parent_continuation":
            piece.remove(continuation)
            root.find("Body/Section").append(continuation)
        else:
            text = continuation.find("Text")
            text.clear()
            text.text = "[[Government"
            inserted = ET.SubElement(text, "Ins")
            inserted.text, inserted.tail = " Watch XML:", " continues preceding Definition]] ("
            ET.SubElement(text, "DefinedTermFr").text = "gérant"
        reject(name, ET.tostring(root, encoding="utf-8"), discovery)

    # A material negative word and a changed XML role remain visible even when
    # their surrounding wording is identical. These are representation checks,
    # not model interpretation judgments.
    base = ET.fromstring(original)
    changed = copy.deepcopy(base)
    cont = changed.find("Body/Section/AmendedText/SectionPiece/ContinuedDefinition/Text")
    require("does not include" in cont.text, "Continuation negation fixture changed")
    cont.text = cont.text.replace("does not include", "does include", 1)
    a, b = xml_observation(ET.tostring(base), discovery), xml_observation(ET.tostring(changed), discovery)
    require(a["status"] == b["status"] == "available" and a["canonical_sha256"] != b["canonical_sha256"],
            "Continued-definition negation disappeared")
    rows.append({"name": "continuation_negation_distinguished", "expected": "different canonical text", "before": a, "after": b})

    raw, info = source("e02_c228")
    for name in ("reversed_clause_roles", "duplicated_clause_text", "split_marker_xref_keep_ins"):
        root = ET.fromstring(raw)
        if name == "split_marker_xref_keep_ins":
            ref = root.find(".//XRefExternal")
            attrs = dict(ref.attrib)
            ref.clear()
            ref.attrib.update(attrs)
            ref.text = "[[Government"
            keep = ET.SubElement(ref, "Keep")
            keep.text = " Watch"
            inserted = ET.SubElement(keep, "Ins")
            inserted.text = " XML: begin Section]]"
        else:
            clause = root.find(".//Clause")
            if name == "reversed_clause_roles":
                clause[:] = list(reversed(clause))
            else:
                clause.append(copy.deepcopy(clause.find("Text")))
        reject(name, ET.tostring(root, encoding="utf-8"), info)
    base = ET.fromstring(raw)
    changed = copy.deepcopy(base)
    piece = next(node for node in changed.iter("SectionPiece") if any(child.tag == "Clause" for child in node))
    for node in piece:
        node.tag = "Subparagraph"
    a, b = xml_observation(ET.tostring(base), info), xml_observation(ET.tostring(changed), info)
    require(a["status"] == b["status"] == "available"
            and a["canonical_sha256"] != b["canonical_sha256"]
            and a["source_sequence_sha256"] == b["source_sequence_sha256"],
            "Clause/subparagraph role distinction disappeared or changed source strings")
    rows.append({"name": "clause_subparagraph_role_distinguished", "expected": "same words; different canonical context",
                 "before": a, "after": b})

    raw, info = source("e01_c226")
    for name in ("unknown_preamble_pointsize", "pointsize_outside_preamble", "encoded_marker_in_marginal_note"):
        root = ET.fromstring(raw)
        if name == "unknown_preamble_pointsize":
            root.find("Introduction/Preamble/Provision[@pointsize]").set("pointsize", "999")
        elif name == "pointsize_outside_preamble":
            root.find("Introduction/Summary/Provision").set("pointsize", "10")
        else:
            root.find("Body/Section/MarginalNote").text = "[[Government Watch XML: end Section]]"
        serialized = ET.tostring(root, encoding="utf-8")
        if name == "encoded_marker_in_marginal_note":
            serialized = serialized.replace(b"[[Government Watch XML:", b"[[Government&#32;Watch&#32;XML:")
        reject(name, serialized, info)
    return rows


def html_observation(raw: bytes, info: dict) -> dict:
    try:
        result = discover_document(raw, info["url"], discovery_profile="1.2")
    except ParliamentHTTPError as exc:
        return {"status": "rejected", "reason": str(exc)}
    return {"status": "available", "publication_title": result["publication_title"],
            "display_title": result["display_title"], "layout": result["publication_title_evidence"]["layout"]}


def title_controls():
    raw, info = source("e06_c321", kind="html")
    body = re.search(rb'<p\b[^>]*ext:n="en-LongTitle-body"[^>]*>.*?</p>', raw, re.S).group()
    cover = re.search(rb'<div\b[^>]*ext:n="en-LongTitle-cover-mem"[^>]*>.*?</div>', raw, re.S).group()
    variants = {
        "modern_popover": raw.replace(body, body.replace(b"<p ", b"<p popover ", 1), 1),
        "modern_inert": raw.replace(body, body.replace(b"<p ", b"<p inert ", 1), 1),
        "modern_foreign_language": raw.replace(body, body.replace(b"<p ", b'<p lang="fr" ', 1), 1),
        "modern_unknown_namespace": raw.replace(body, body.replace(b"<p ", b'<p xmlns="urn:attacker" ', 1), 1),
        "modern_aria_label_forgery": raw.replace(body, body.replace(b"<p ", b'<p aria-label="unrelated title" ', 1), 1),
        "modern_css_escape": raw.replace(body, body.replace(b'style="', b'style="d\\69splay:none;', 1), 1),
        "modern_css_conflict": raw.replace(body, body.replace(b'style="', b'style="font-size:0rem;', 1), 1),
        "modern_duplicate_body": raw.replace(body, body + body, 1),
        "modern_missing_cover": raw.replace(cover, b"", 1),
        "modern_title_conflict": raw.replace(body, body.replace(b"health care professionals", b"other persons"), 1),
        "modern_foreign_wrapper": raw.replace(b'xmlns:ext="urn:com:bfc:xslfo:extension"', b'xmlns:ext="urn:attacker"', 1),
        "modern_hidden_flow": raw.replace(b'id="flow-content"', b'id="flow-content" hidden', 1),
        "modern_title_outside_main": raw.replace(body, b"", 1).replace(b'<main class="publication">', body + b'<main class="publication">', 1),
        "modern_title_in_template": raw.replace(body, body.replace(b">", b"><template>", 1).replace(b"</p>", b"</template></p>"), 1),
    }
    rows = []
    for name, value in variants.items():
        observed = html_observation(value, info)
        require(observed["status"] == "rejected", "HTML title control was accepted: " + name)
        rows.append({"name": name, "input_sha256": sha(value), "expected": "rejected", "observed": observed})
    baseline = html_observation(raw, info)
    require(baseline["status"] == "available" and baseline["display_title"] != baseline["publication_title"],
            "The genuine display/publication title discrepancy stopped being explicit")
    rows.append({"name": "c321_publication_title_recovered", "expected": "source-bound title; display discrepancy retained", "observed": baseline})

    forged = raw
    for node in (cover, body):
        forged = forged.replace(node, node.replace(b"health care professionals", b"other persons"), 1)
    found = discover_document(forged, info["url"], discovery_profile="1.2")
    xml, xml_info = source("e06_c321")
    try:
        _crosscheck(found, parse(xml, xml_info), {key: info[key] for key in ("parliament", "session", "bill_number", "language")})
    except ContractError as exc:
        observed = {"status": "rejected", "reason": str(exc)}
    else:
        raise RuntimeError("Coordinated forged HTML titles escaped the XML cross-check")
    rows.append({"name": "coordinated_html_title_forgery_vs_xml", "input_sha256": sha(forged), "expected": "rejected", "observed": observed})

    raw, info = source("e01_c226", kind="html")
    body = re.search(rb'<div ext:n="" lang="en-ca" style="text-align: justify; font-size:0\.80rem;[^>]*>.*?</div>', raw, re.S).group()
    for name, value in {
        "legacy_missing_body": raw.replace(body, b"", 1),
        "legacy_duplicate_body": raw.replace(body, body + body, 1),
        "legacy_popover": raw.replace(body, body.replace(b"<div ", b"<div popover ", 1), 1),
        "legacy_foreign_language": raw.replace(body, body.replace(b'lang="en-ca"', b'lang="fr"', 1), 1),
        "legacy_modern_marker_graft": raw.replace(body, body.replace(b'ext:n=""', b'ext:n="en-LongTitle-body"', 1), 1),
        "legacy_title_in_script": raw.replace(body, b"", 1).replace(b"</head>", b"<script>" + body + b"</script></head>", 1),
    }.items():
        observed = html_observation(value, info)
        require(observed["status"] == "rejected", "Legacy title control was accepted: " + name)
        rows.append({"name": name, "input_sha256": sha(value), "expected": "rejected", "observed": observed})
    require(html_observation(raw, info)["status"] == "available", "Authentic legacy title fixture rejected")
    return rows


@contextlib.contextmanager
def no_network():
    with patch("socket.socket.connect", side_effect=RuntimeError("Network forbidden during security reproduction")), \
         patch("socket.create_connection", side_effect=RuntimeError("Network forbidden during security reproduction")), \
         patch("socket.getaddrinfo", side_effect=RuntimeError("Network forbidden during security reproduction")):
        yield


def stable(value):
    if isinstance(value, dict):
        return {key: stable(item) for key, item in value.items() if key not in {"seconds", "recorded_at_utc"}}
    if isinstance(value, list):
        return [stable(item) for item in value]
    return value


def measurements():
    return {"schema_version": "1.0", "recorded_at_utc": datetime.now(timezone.utc).isoformat(),
            "kind": "bounded_assistant_adversarial_review",
            "production_sha256": {name: sha((ROOT / name).read_bytes()) for name in (
                "src/government_watch/parliament_xml.py", "src/government_watch/parliament_http.py",
                "src/government_watch/acquisition.py")},
            "reproducer_sha256": sha(Path(__file__).read_bytes()),
            "archived_intermediate_parser_sha256": BEFORE_SHA,
            "continuation_complexity": continuation_complexity(),
            "xml_controls": xml_controls(), "publication_title_controls": title_controls(),
            "network_calls": 0, "model_api_calls": 0,
            "limitations": ["Bounded synthetic probes and retained development sources are not a general attack-resistance rate.",
                            "Wall-clock measurements are descriptive; only deterministic operation counts form the complexity gate.",
                            "Source consistency does not establish independent human, legal or model interpretation accuracy."]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write-new", type=Path, help="Retain observations at a new filename only")
    args = parser.parse_args()
    with no_network():
        result = measurements()
    if args.write_new:
        with args.write_new.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.write("\n")
    else:
        saved = json.loads((HERE / "results.json").read_bytes())
        require(stable(saved) == stable(result), "Retained security measurements changed")
    print(json.dumps({"verified": True, "continuation_scaling_inputs": len(result["continuation_complexity"]),
                      "xml_controls": len(result["xml_controls"]), "publication_title_controls": len(result["publication_title_controls"]),
                      "network_calls": 0, "model_api_calls": 0}))


if __name__ == "__main__":
    main()
