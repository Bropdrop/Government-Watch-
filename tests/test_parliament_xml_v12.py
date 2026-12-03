"""Profile 1.2 development coverage and adversarial structure regressions.

These are the four retained failures from the preceding evaluation. They are
development inputs for this profile, not its fresh-source evaluation set.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

from government_watch.contracts import ContractError
from government_watch import parliament_xml
from government_watch.parliament_xml import parse_bill_xml


ROOT = Path(__file__).resolve().parents[1]
PREVIOUS = ROOT / "benchmarks/extraction-2026-12-02"
CASES = ("e01_c226", "e02_c228", "e05_c295", "e06_c321")


class XmlProfile12Tests(unittest.TestCase):
    def source(self, case="e05_c295", side="old"):
        folder = PREVIOUS / "evaluation_sources" / case
        manifest = json.loads((folder / "manifest.json").read_bytes())
        discovery = manifest["sources"][side]["discovery"]
        request = {key: discovery[key] for key in ("parliament", "session", "bill_number", "language")}
        request.update(source_url=discovery["xml_url"], expected_version=discovery["version"])
        return (folder / "sources" / f"{side}.xml").read_bytes(), request

    def parse(self, case="e05_c295", side="old", *, root=None, raw=None, **options):
        original, request = self.source(case, side)
        if root is not None:
            raw = ET.tostring(root, encoding="utf-8")
        options.setdefault("extraction_version", "1.2")
        return parse_bill_xml(original if raw is None else raw, **request, **options)

    def tree(self, case="e05_c295", side="old"):
        return ET.fromstring(self.source(case, side)[0])

    @staticmethod
    def wording(output):
        return [segment["text"] for segment in output["segments"] if not segment.get("generated")]

    @staticmethod
    def independent_blocks(root):
        leaves = {"LongTitle", "TitleText", "MarginalNote", "Label", "Text"}
        blocks = []

        def visit(node):
            if node.tag in leaves:
                text = "".join(node.itertext())
                if text:
                    blocks.append(text)
                return
            for child in node:
                visit(child)

        visit(root.find("Identification/LongTitle"))
        for node in root.find("Introduction"):
            if node.tag != "TableOfProvisions":
                visit(node)
        visit(root.find("Body"))
        return blocks

    def test_profile_12_retains_all_eight_development_xml_wording_and_offsets(self):
        for case in CASES:
            for side in ("old", "new"):
                with self.subTest(case=case, side=side):
                    output = self.parse(case, side)
                    self.assertEqual(output["extraction"]["version"], "1.2")
                    self.assertEqual(self.wording(output), self.independent_blocks(self.tree(case, side)))
                    text = output["document"]["text"]
                    self.assertEqual(text, "\n\n".join(s["text"] for s in output["segments"]) + "\n")
                    self.assertEqual(len({s["path"] for s in output["segments"]}), len(output["segments"]))
                    for segment in output["segments"]:
                        self.assertEqual(text[segment["start"]:segment["end"]], segment["text"])

    def test_historical_profile_11_bundles_remain_exact(self):
        bundles = sorted((PREVIOUS / "results").glob("*/1.1/bundle"))
        self.assertEqual(len(bundles), 5)
        for bundle in bundles:
            manifest = json.loads((bundle / "manifest.json").read_bytes())
            pair = json.loads((bundle / "pair.json").read_bytes())
            for side in ("old", "new"):
                with self.subTest(bundle=bundle.parent.parent.name, side=side):
                    record = manifest["sources"][side]
                    output = parse_bill_xml(
                        (bundle / "sources" / f"{side}.xml").read_bytes(),
                        **manifest["identity"], source_url=record["xml"]["url"],
                        expected_version=record["requested_version"], extraction_version="1.1")
                    retained = json.loads((bundle / "extraction" / f"{side}.json").read_bytes())
                    self.assertEqual({key: output[key] for key in retained}, retained)
                    self.assertEqual(output["document"], pair[side])

    def test_profile_11_keeps_the_original_first_rejections(self):
        for case in CASES[:3]:
            outcome = json.loads((PREVIOUS / "results" / case / "outcome.json").read_bytes())
            with self.subTest(case=case), self.assertRaises(ContractError) as caught:
                self.parse(case, extraction_version="1.1")
            self.assertEqual(str(caught.exception), outcome["profiles"]["1.1"]["reason"])

    def test_continuation_retains_negation_and_explicit_unique_target(self):
        output = self.parse()
        target = "/Bill/Body[1]/Section[1]/AmendedText[1]/SectionPiece[1]/Definition[2]"
        continuation = target.rsplit("/", 1)[0] + "/ContinuedDefinition[1]"
        relations = [s for s in output["segments"] if s.get("structure_role") == "definition_continuation"]
        self.assertEqual(len(relations), 1)
        relation = relations[0]
        self.assertEqual(relation["continues_xml_path"], target)
        self.assertEqual(relation["source_xml_path"], continuation)
        self.assertEqual(relation["text"], "[[Government Watch XML: continues preceding Definition]]")
        self.assertTrue(relation["generated"])
        self.assertEqual(relation["kind"], "structure")
        self.assertIn("It does not include a person who is employed on a casual basis. (gérant)", self.wording(output))
        self.assertEqual(output["extraction"]["counts"]["continued_definitions"], 1)
        self.assertEqual(self.parse(side="new")["extraction"]["counts"]["continued_definitions"], 0)

    def test_orphan_repeated_reordered_or_ambiguous_continuations_fail(self):
        cases = ("orphan", "repeated", "wrong_definition", "separated", "foreign_parent",
                 "duplicate_term", "extra_term", "missing_term", "empty_french", "extra_french",
                 "english_in_continuation", "annotation_mismatch")
        for mutation in cases:
            root = self.tree()
            piece = root.find("Body/Section/AmendedText/SectionPiece")
            target, continuation = piece[1], piece[2]
            if mutation == "orphan":
                piece.remove(continuation)
                piece.insert(0, continuation)
            elif mutation == "repeated":
                piece.append(copy.deepcopy(continuation))
            elif mutation == "wrong_definition":
                piece.remove(continuation)
                piece.insert(1, continuation)
            elif mutation == "separated":
                piece.insert(2, copy.deepcopy(target.find("Paragraph")))
            elif mutation == "foreign_parent":
                piece.remove(continuation)
                root.find("Body/Section").append(continuation)
            elif mutation == "duplicate_term":
                piece[0].find("Text/DefinedTermEn").text = "manager"
            elif mutation == "extra_term":
                ET.SubElement(target.find("Text"), "DefinedTermEn").text = "other"
            elif mutation == "missing_term":
                target.find("Text").remove(target.find("Text/DefinedTermEn"))
            elif mutation == "empty_french":
                continuation.find("Text/DefinedTermFr").text = " "
            elif mutation == "extra_french":
                ET.SubElement(continuation.find("Text"), "DefinedTermFr").text = "autre"
            elif mutation == "english_in_continuation":
                ET.SubElement(continuation.find("Text"), "DefinedTermEn").text = "other"
            else:
                continuation.attrib.clear()
            with self.subTest(mutation=mutation), self.assertRaises(ContractError):
                self.parse(root=root)

    def test_continued_definition_cannot_hide_unstructured_or_nested_content(self):
        for mutation in ("direct", "tail", "duplicate_text", "empty", "paragraph"):
            root = self.tree()
            continuation = next(root.iter("ContinuedDefinition"))
            if mutation == "direct":
                continuation.text = "SENSITIVE_SENTINEL"
            elif mutation == "tail":
                continuation[0].tail = "SENSITIVE_SENTINEL"
            elif mutation == "duplicate_text":
                ET.SubElement(continuation, "Text").text = "SENSITIVE_SENTINEL"
            elif mutation == "empty":
                continuation[0].clear()
            else:
                continuation.append(copy.deepcopy(next(root.iter("Paragraph"))))
            with self.subTest(mutation=mutation), self.assertRaises(ContractError) as caught:
                self.parse(root=root)
            self.assertNotIn("SENSITIVE_SENTINEL", str(caught.exception))

    def test_new_clause_roles_are_visible_even_with_the_same_words(self):
        original = self.parse("e02_c228")
        root = self.tree("e02_c228")
        piece = next(root.iter("SectionPiece"))
        for clause in piece:
            self.assertEqual(clause.tag, "Clause")
            clause.tag = "Subparagraph"
        changed = self.parse("e02_c228", root=root)
        self.assertEqual(self.wording(original), self.wording(changed))
        self.assertNotEqual(original["document"]["text"], changed["document"]["text"])
        self.assertEqual(original["extraction"]["counts"]["clauses"], 8)
        self.assertIn("[[Government Watch XML: begin Clause]]", original["document"]["text"])

    def test_clause_labels_and_text_cannot_be_missing_duplicated_or_reordered(self):
        for mutation in ("missing_label", "empty_label", "duplicate_label", "duplicate_text", "reversed"):
            root = self.tree("e02_c228")
            clause = next(root.iter("Clause"))
            if mutation == "missing_label":
                clause.remove(clause.find("Label"))
            elif mutation == "empty_label":
                clause.find("Label").clear()
            elif mutation == "duplicate_label":
                clause.append(copy.deepcopy(clause.find("Label")))
            elif mutation == "duplicate_text":
                clause.append(copy.deepcopy(clause.find("Text")))
            else:
                clause[:] = list(reversed(clause))
            with self.subTest(mutation=mutation), self.assertRaises(ContractError):
                self.parse("e02_c228", root=root)

    def test_definition_paragraph_order_and_fragment_families_are_checked(self):
        for mutation in ("paragraph_first", "extra_text", "mixed_fragment"):
            root = self.tree()
            piece = root.find("Body/Section/AmendedText/SectionPiece")
            definition = piece[0]
            if mutation == "paragraph_first":
                definition[:] = list(definition)[1:] + [definition[0]]
            elif mutation == "extra_text":
                ET.SubElement(definition, "Text").text = "additional text"
            else:
                piece.append(copy.deepcopy(definition.find("Paragraph")))
            with self.subTest(mutation=mutation), self.assertRaises(ContractError):
                self.parse(root=root)

    def test_new_inline_composition_preserves_adjacency(self):
        root = self.tree("e02_c228")
        text = next(root.iter("Clause")).find("Text")
        text.clear()
        text.text = "pre"
        xref = ET.SubElement(text, "XRefExternal", {"reference-type": "act"})
        keep = ET.SubElement(xref, "Keep", {"svc": "1"})
        ET.SubElement(keep, "Ins").text = "fix"
        xref.tail = "ed"
        output = self.parse("e02_c228", root=root)
        self.assertIn("prefixed", self.wording(output))
        with self.assertRaises(ContractError):
            self.parse("e02_c228", root=root, extraction_version="1.1")

    def test_new_attributes_remain_bounded_and_do_not_authorize_deletion(self):
        cases = [("e01_c226", "Provision", "pointsize", "11"),
                 ("e02_c228", "AmendedText", "change", "del"),
                 ("e05_c295", "ContinuedDefinition", "change", "del"),
                 ("e02_c228", "Heading", "type", "unknown-SENSITIVE_SENTINEL")]
        for case, tag, key, value in cases:
            root = self.tree(case)
            node = next(n for n in root.iter(tag) if key in n.attrib)
            node.set(key, value)
            with self.subTest(case=case, tag=tag), self.assertRaises(ContractError) as caught:
                self.parse(case, root=root)
            self.assertNotIn("SENSITIVE_SENTINEL", str(caught.exception))

    def test_presentation_and_transitional_attributes_are_parent_bounded(self):
        root = self.tree("e01_c226")
        root.find("Introduction/Summary/Provision").set("pointsize", "10")
        with self.assertRaises(ContractError):
            self.parse("e01_c226", root=root)
        root = self.tree("e02_c228")
        heading = next(n for n in root.iter("Heading") if n.attrib.get("type") == "transitional")
        root.find("Body").remove(heading)
        heading.set("level", "3")
        next(root.iter("AmendedText")).insert(0, heading)
        with self.assertRaises(ContractError):
            self.parse("e02_c228", root=root)

    def test_reserved_marker_cannot_be_forged_in_new_inline_or_continuation_branches(self):
        payloads = [b"[[Government Watch XML: continues preceding Definition]]",
                    b"&#91;&#91;Government Watch XML: continues preceding Definition]]",
                    b"[[Government <Keep svc=\"1\"><Ins>Watch</Ins></Keep> XML: continues preceding Definition]]",
                    b"[[Government <!-- split -->Watch XML: continues preceding Definition]]"]
        raw, _ = self.source()
        needle = b'<ContinuedDefinition change="ins"><Text>'
        self.assertIn(needle, raw)
        for payload in payloads:
            with self.subTest(payload=payload), self.assertRaises(ContractError):
                self.parse(raw=raw.replace(needle, needle + payload, 1))

    def test_continuation_term_index_work_is_linear_before_the_size_gate(self):
        original_text = parliament_xml._text
        for count in (128, 256):
            root = self.tree()
            piece = root.find("Body/Section/AmendedText/SectionPiece")
            piece.clear()
            for number in range(count):
                definition = ET.SubElement(piece, "Definition", {"change": "ins"})
                lead = ET.SubElement(definition, "Text")
                term = ET.SubElement(lead, "DefinedTermEn")
                term.text = f"term-{number}"
                term.tail = " means a person who"
                paragraph = ET.SubElement(definition, "Paragraph")
                ET.SubElement(paragraph, "Label").text = "(a)"
                ET.SubElement(paragraph, "Text").text = "provides care."
                continuation = ET.SubElement(piece, "ContinuedDefinition", {"change": "ins"})
                tail = ET.SubElement(continuation, "Text")
                tail.text = "It does not include a casual employee. ("
                french = ET.SubElement(tail, "DefinedTermFr")
                french.text = f"terme-{number}"
                french.tail = ")"
            visits = 0

            def observed_text(node):
                nonlocal visits
                if node.tag == "DefinedTermEn":
                    visits += 1
                return original_text(node)

            # The fixture fits raw-byte/element limits but its rendered context
            # exceeds the canonical bound. Rejecting at that later bound must
            # not require pairwise sibling-term scans first. This counts work,
            # rather than imposing a machine-dependent timing threshold.
            with self.subTest(count=count), patch.object(parliament_xml, "_text", observed_text):
                with self.assertRaisesRegex(ContractError, "canonical text exceeds"):
                    self.parse(root=root)
            self.assertLessEqual(visits, 4 * count)


if __name__ == "__main__":
    unittest.main()
