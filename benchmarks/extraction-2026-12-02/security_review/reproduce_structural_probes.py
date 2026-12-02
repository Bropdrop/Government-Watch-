"""Reproduce targeted pre-freeze XML role collisions without network calls.

The archived parser is the actual intermediate 1.1 implementation reviewed
before generalized structural context was added. Inputs below are synthetic
mutations of retained development fixtures, not additional official publications.
This is a bounded assistant review, not an attack-rate or model-accuracy study.
"""

from __future__ import annotations

import argparse
import contextlib
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
from unittest.mock import patch
from xml.etree.ElementTree import Element, SubElement, fromstring, tostring

from government_watch.parliament_xml import parse_bill_xml


ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
BEFORE_SHA256 = "08a3b9716a2a340fc3f0e126a2ccd076495caf31a9e615b71fda0d1827415300"


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def structured_sha(value: object) -> str:
    return sha(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8"))


def request(bill: str) -> dict:
    return {
        "parliament": 44, "session": 1, "bill_number": bill,
        "language": "en", "expected_version": "first-reading", "extraction_version": "1.1",
        "source_url": f"https://www.parl.ca/Content/Bills/441/Private/{bill}/{bill}_1/{bill}_E.xml",
    }


def encode(root: Element) -> bytes:
    # These settings reproduce the root reviewer's recorded input hashes.
    return tostring(root, encoding="utf-8", xml_declaration=False)


def cases() -> list[dict]:
    fixture = "tests/fixtures/parliament_xml/c234-first.xml"
    raw = (ROOT / fixture).read_bytes()
    records = []

    variants = []
    for sibling in (False, True):
        root = fromstring(raw)
        amended = root.find(".//AmendedText")
        amended.clear()
        section = SubElement(amended, "Section")
        SubElement(section, "Label").text = "99"
        SubElement(section, "Text").text = "Alpha duty."
        subsection = SubElement(amended if sibling else section, "Subsection")
        SubElement(subsection, "Label").text = "(1)"
        SubElement(subsection, "Text").text = "Beta duty."
        variants.append(encode(root))
    records.append({
        "id": "section_subsection_parentage", "fixture": fixture, "fixture_sha256": sha(raw),
        "request": request("C-234"), "inputs": variants, "expected_before_collision": True,
        "recipe": "Replace the first AmendedText contents with Section(Label=99, Text=Alpha duty., Subsection(Label=(1), Text=Beta duty.)); in the second variant place that Subsection as the Section's following sibling inside AmendedText. Serialize UTF-8 without an XML declaration.",
        "meaning_boundary": "A subsection inside the amended section versus a sibling amendment fragment.",
    })

    variants = []
    for reverse in (False, True):
        root = fromstring(raw)
        amended = root.find(".//AmendedText")
        amended.clear()
        section = SubElement(amended, "Section")
        SubElement(section, "Label").text = "99"
        SubElement(section, "MarginalNote" if reverse else "Text").text = "Alpha duty."
        SubElement(section, "Text" if reverse else "MarginalNote").text = "Beta duty."
        variants.append(encode(root))
    records.append({
        "id": "text_marginal_note_role", "fixture": fixture, "fixture_sha256": sha(raw),
        "request": request("C-234"), "inputs": variants, "expected_before_collision": True,
        "recipe": "Replace the first AmendedText contents with Section(Label=99, Text=Alpha duty., MarginalNote=Beta duty.); swap only the Text and MarginalNote tag names in the second variant, preserving the strings and their order.",
        "meaning_boundary": "Operative source Text and a marginal note must not become interchangeable because their strings occur in the same order.",
    })

    variants = []
    for operative in (False, True):
        root = fromstring(raw)
        introduction = root.find("Introduction")
        enacts = copy.deepcopy(introduction.find("Enacts"))
        introduction.clear()
        introduction.append(enacts)
        body = root.find("Body")
        body.clear()
        if operative:
            first = SubElement(body, "Section")
            SubElement(first, "Label").text = "99"
            SubElement(first, "Text").text = "Alpha duty."
        else:
            summary = SubElement(introduction, "Summary")
            first = SubElement(summary, "Provision")
            SubElement(first, "MarginalNote").text = "99"
            SubElement(first, "Text").text = "Alpha duty."
        last = SubElement(body, "Section")
        SubElement(last, "Label").text = "100"
        SubElement(last, "Text").text = "Beta duty."
        variants.append(encode(root))
    records.append({
        "id": "summary_operative_placement", "fixture": fixture, "fixture_sha256": sha(raw),
        "request": request("C-234"), "inputs": variants, "expected_before_collision": True,
        "recipe": "Preserve the original Enacts as the first Introduction child. Put strings 99 and Alpha duty. into a following Summary/Provision(MarginalNote,Text), with Body/Section(Label=100,Text=Beta duty.); in the second variant remove that Summary and place Section(Label=99,Text=Alpha duty.) first in Body. Other source identity remains fixture data.",
        "meaning_boundary": "Prefatory summary content versus an operative bill section, despite equal ordered source strings.",
    })

    for case_id, bill, section_label, tag, meaning in (
        ("h01_c252_first_third", "C-252", "3", "Heading", "Amended heading versus bill-body heading."),
        ("h03_c281_first_third", "C-281", "2", "Subsection", "Quoted amendment subsection versus outer-bill subsection."),
    ):
        fixture = f"benchmarks/pilot-2026-12-02/cases/{case_id}/attempt_sources/02.xml"
        raw = (ROOT / fixture).read_bytes()
        root = fromstring(raw)
        first = encode(root)
        body = root.find("Body")
        section = next(node for node in body.findall("Section") if node.findtext("Label") == section_label)
        amended = section.find("AmendedText")
        child = amended.find(tag)
        amended.remove(child)
        section.remove(amended)
        if tag == "Heading":
            child.set("level", "1")
            body.insert(list(body).index(section) + 1, child)
        else:
            section.append(child)
        records.append({
            "id": "amendment_" + tag.lower() + "_placement", "fixture": fixture,
            "fixture_sha256": sha(raw), "request": request(bill), "inputs": [first, encode(root)],
            "expected_before_collision": False,
            "recipe": f"Move the only {tag} out of the first AmendedText in top-level Section label {section_label}; remove the emptied AmendedText. For Heading, place it immediately after its former Section in Body and set level=1. For Subsection, append it directly to its former outer Section. Preserve all source strings and their order.",
            "meaning_boundary": meaning,
            "note": "Already distinguished by the archived limited-marker patch; retained here as a regression while broadening context.",
        })
    return records


def observe(parser, raw: bytes, arguments: dict) -> dict:
    parsed = parser(raw, **arguments)
    text = parsed["document"]["text"]
    source = [segment["text"] for segment in parsed["segments"] if not segment.get("generated", False)]
    nodes = {}

    def index(node: Element, path: str) -> None:
        nodes[path] = node
        counts = {}
        for child in node:
            counts[child.tag] = counts.get(child.tag, 0) + 1
            index(child, f"{path}/{child.tag}[{counts[child.tag]}]")

    index(fromstring(raw), "/Bill")
    stack = []
    complete_ancestry = True
    for segment in parsed["segments"]:
        if text[segment["start"]:segment["end"]] != segment["text"]:
            raise AssertionError("Segment offsets do not reproduce their text")
        if segment.get("generated", False):
            node = nodes[segment["source_xml_path"]]
            role = segment["structure_role"]
            description = (f"Heading level={node.attrib['level']}" if role == "heading_level"
                           else f"{role} {node.tag}")
            if segment["text"] != f"[[Government Watch XML: {description}]]":
                raise AssertionError("Generated text does not describe its source XML role")
            if segment["structure_role"] == "begin":
                stack.append(segment["source_xml_path"])
            elif segment["structure_role"] == "end":
                if not stack or stack.pop() != segment["source_xml_path"]:
                    raise AssertionError("Generated structural context is not nested")
        else:
            node = nodes[segment["path"]]
            if "".join(node.itertext()) != segment["text"]:
                raise AssertionError("Source segment no longer equals its logical XML text")
            components = segment["path"].strip("/").split("/")
            expected = ["/" + "/".join(components[:n]) for n in range(1, len(components) + 1)]
            complete_ancestry = complete_ancestry and stack == expected
    if stack:
        raise AssertionError("Unclosed generated context")
    return {
        "accepted": True, "declared_completeness": parsed["document"]["completeness"],
        "raw_xml_sha256": sha(raw), "canonical_text_sha256": sha(text.encode("utf-8")),
        "source_text_sequence_sha256": structured_sha(source),
        "source_text_segments": len(source),
        "generated_segments": sum(bool(s.get("generated", False)) for s in parsed["segments"]),
        "exact_spans_verified": True, "generated_context_nested": True,
        "generated_labels_match_xml_roles": True, "full_source_block_ancestry_visible": complete_ancestry,
    }


def measure() -> dict:
    archived = HERE / "reviewed_before_parliament_xml.py"
    if sha(archived.read_bytes()) != BEFORE_SHA256:
        raise AssertionError("Archived before-parser differs from the actually reviewed code")
    spec = importlib.util.spec_from_file_location("government_watch._archived_xml_review", archived)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    records = []
    for case in cases():
        before = [observe(module.parse_bill_xml, raw, case["request"]) for raw in case["inputs"]]
        after = [observe(parse_bill_xml, raw, case["request"]) for raw in case["inputs"]]
        before_collision = before[0]["canonical_text_sha256"] == before[1]["canonical_text_sha256"]
        after_distinguished = after[0]["canonical_text_sha256"] != after[1]["canonical_text_sha256"]
        unchanged = len({o["source_text_sequence_sha256"] for o in before + after}) == 1
        if (before_collision != case["expected_before_collision"] or not after_distinguished or not unchanged
                or not all(item["full_source_block_ancestry_visible"] for item in after)):
            raise AssertionError("Unexpected structural-probe result: " + case["id"])
        records.append({
            **{key: value for key, value in case.items() if key != "inputs"},
            "before": before, "after": after, "before_collision_observed": before_collision,
            "after_roles_distinguished": after_distinguished, "source_text_sequence_unchanged": unchanged,
        })
    development = []
    for case_id in ("r01_c252", "r02_c224", "r03_c281"):
        directory = ROOT / "benchmarks/extraction-2026-12-02/development_sources" / case_id
        manifest = json.loads((directory / "manifest.json").read_bytes())
        for side in ("old", "new"):
            discovery = manifest["sources"][side]["discovery"]
            raw = (directory / "sources" / f"{side}.xml").read_bytes()
            source_record = next(row for row in manifest["sources"][side]["documents"] if row["kind"] == "xml")
            if sha(raw) != source_record["sha256"]:
                raise AssertionError("Development source differs from its recorded hash")
            arguments = {key: discovery[key] for key in ("parliament", "session", "bill_number", "language")}
            arguments.update(source_url=discovery["xml_url"], expected_version=discovery["version"], extraction_version="1.1")
            observed = observe(parse_bill_xml, raw, arguments)
            if not observed["full_source_block_ancestry_visible"]:
                raise AssertionError("Development source ancestry is not fully represented")
            development.append({"case_id": case_id, "side": side,
                                "source_path": str((directory / "sources" / f"{side}.xml").relative_to(ROOT)),
                                "request": arguments, "observed": observed})
    return {
        "schema_version": "1.0", "kind": "targeted_pre_freeze_xml_structure_review",
        "reviewer_id": "xml_safety_review", "reviewer_kind": "assistant",
        "independent_human_review": False, "live_network_calls": 0, "model_api_calls": 0,
        "prior_no_blocking_conclusion_superseded": True,
        "before_code": {
            "path": str(archived.relative_to(ROOT)), "sha256": BEFORE_SHA256,
            "state": "Intermediate proposed extraction1.1 patch before freeze; not a released qualification.",
        },
        "after_code": {path: sha((ROOT / path).read_bytes()) for path in (
            "src/government_watch/parliament_xml.py", "src/government_watch/acquisition.py")},
        "reproducer_sha256": sha(Path(__file__).read_bytes()), "cases": records,
        "development_source_checks": development,
        "limitations": [
            "These are deliberately constructed XML mutations of development fixtures, not additional official publications or unseen evaluation cases.",
            "The observed collisions concern analyzer-visible structural context, not a claim about actual legal effects or an attack-success rate.",
            "The after representation retains source text separately from explicitly marked generated context; no fresh model analysis is performed.",
            "Exact hashes and reconstruction establish artifact consistency, not publisher or reviewer authentication.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    with contextlib.ExitStack() as stack:
        for target in ("socket.create_connection", "socket.socket.connect", "socket.socket.connect_ex", "socket.getaddrinfo"):
            stack.enter_context(patch(target, side_effect=AssertionError("Network forbidden during structural review")))
        result = measure()
    encoded = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.out:
        with args.out.open("x", encoding="utf-8") as stream:
            stream.write(encoded)
    print(json.dumps({"cases": len(result["cases"]),
                      "before_collisions": sum(case["before_collision_observed"] for case in result["cases"]),
                      "after_distinguished": sum(case["after_roles_distinguished"] for case in result["cases"]),
                      "source_sequences_unchanged": all(case["source_text_sequence_unchanged"] for case in result["cases"])}))


if __name__ == "__main__":
    main()
