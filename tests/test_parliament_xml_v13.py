"""Profile 1.3 uses retained failures as development cases, not fresh evidence."""

from __future__ import annotations

import copy
import json
from pathlib import Path
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

from government_watch import parliament_xml
from government_watch.contracts import ContractError
from government_watch.parliament_xml import parse_bill_xml


ROOT = Path(__file__).resolve().parents[1]
PREVIOUS = ROOT / "benchmarks/extraction-1.2-2026-12-02"
CASES = ("e01_c241", "e04_c291", "e06_c320")


class XmlProfile13Tests(unittest.TestCase):
    def source(self, case="e01_c241", side="old"):
        folder = PREVIOUS / "evaluation_sources" / case
        manifest = json.loads((folder / "manifest.json").read_bytes())
        discovery = manifest["sources"][side]["discovery"]
        request = {key: discovery[key] for key in ("parliament", "session", "bill_number", "language")}
        request.update(source_url=discovery["xml_url"], expected_version=discovery["version"])
        return (folder / "sources" / f"{side}.xml").read_bytes(), request

    def parse(self, case="e01_c241", side="old", *, root=None, raw=None, **options):
        original, request = self.source(case, side)
        if root is not None:
            raw = ET.tostring(root, encoding="utf-8")
        return parse_bill_xml(original if raw is None else raw, **request,
                              **{"extraction_version": "1.3", **options})

    def tree(self, case="e01_c241", side="old"):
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
                value = "".join(node.itertext())
                if value:
                    blocks.append(value)
                return
            for child in node:
                visit(child)

        visit(root.find("Identification/LongTitle"))
        for node in root.find("Introduction"):
            if node.tag != "TableOfProvisions":
                visit(node)
        visit(root.find("Body"))
        return blocks

    def simple_tree(self):
        root = self.tree()
        body = root.find("Body")
        body.clear()
        section = ET.SubElement(body, "Section")
        ET.SubElement(section, "Label").text = "1"
        ET.SubElement(section, "Text").text = "Supported wording."
        return root

    def test_six_development_documents_preserve_wording_offsets_and_full_block_order(self):
        for case in CASES:
            for side in ("old", "new"):
                with self.subTest(case=case, side=side):
                    output = self.parse(case, side)
                    self.assertEqual(output["extraction"]["version"], "1.3")
                    self.assertEqual(self.wording(output), self.independent_blocks(self.tree(case, side)))
                    text = output["document"]["text"]
                    self.assertEqual(text, "\n\n".join(s["text"] for s in output["segments"]) + "\n")
                    self.assertEqual(len({s["path"] for s in output["segments"]}), len(output["segments"]))
                    for segment in output["segments"]:
                        self.assertEqual(text[segment["start"]:segment["end"]], segment["text"])
                    self.assertTrue(all(s.get("generated") is True for s in output["segments"]
                                        if s["kind"] == "structure"))

    def test_all_retained_profile_12_bundles_reconstruct_exactly(self):
        bundles = sorted((PREVIOUS / "results").glob("*/1.2/bundle"))
        self.assertEqual(len(bundles), 6)
        for bundle in bundles:
            manifest = json.loads((bundle / "manifest.json").read_bytes())
            pair = json.loads((bundle / "pair.json").read_bytes())
            for side in ("old", "new"):
                with self.subTest(bundle=bundle.parent.parent.name, side=side):
                    record = manifest["sources"][side]
                    output = parse_bill_xml(
                        (bundle / "sources" / f"{side}.xml").read_bytes(),
                        **manifest["identity"], source_url=record["xml"]["url"],
                        expected_version=record["requested_version"], extraction_version="1.2")
                    retained = json.loads((bundle / "extraction" / f"{side}.json").read_bytes())
                    self.assertEqual({key: output[key] for key in retained}, retained)
                    self.assertEqual(output["document"], pair[side])

    def test_profile_12_keeps_the_three_original_first_rejections(self):
        for case in CASES:
            outcome = json.loads((PREVIOUS / "results" / case / "outcome.json").read_bytes())
            with self.subTest(case=case), self.assertRaises(ContractError) as caught:
                self.parse(case, extraction_version="1.2")
            self.assertEqual(str(caught.exception), outcome["profiles"]["1.2"]["reason"])

    def test_single_leading_paragraph_note_keeps_its_role_and_ancestry(self):
        output = self.parse()
        notes = [s for s in output["segments"] if s["kind"] == "marginal_note"
                 and "/Paragraph[" in s["path"]]
        self.assertEqual(len(notes), 1)
        self.assertEqual(notes[0]["text"], "Tradesperson’s travel expenses")
        self.assertTrue(notes[0]["path"].endswith("/Paragraph[1]/MarginalNote[1]"))
        index = output["segments"].index(notes[0])
        self.assertEqual(output["segments"][index - 1]["text"], "[[Government Watch XML: begin MarginalNote]]")
        self.assertEqual(output["segments"][index + 1]["text"], "[[Government Watch XML: end MarginalNote]]")

    def test_duplicate_or_misplaced_paragraph_notes_and_labels_reject(self):
        for mutation in ("duplicate_note", "note_after_label", "note_after_text", "duplicate_label", "missing_label"):
            root = self.tree()
            paragraph = next(n for n in root.iter("Paragraph") if n.find("MarginalNote") is not None)
            note = paragraph.find("MarginalNote")
            if mutation == "duplicate_note":
                paragraph.insert(1, copy.deepcopy(note))
            elif mutation.startswith("note_after_"):
                paragraph.remove(note)
                paragraph.insert(1 if mutation == "note_after_label" else 2, note)
            elif mutation == "duplicate_label":
                paragraph.insert(2, copy.deepcopy(paragraph.find("Label")))
            else:
                paragraph.remove(paragraph.find("Label"))
            with self.subTest(mutation=mutation), self.assertRaises(ContractError):
                self.parse(root=root)

    def test_annotation_spans_preserve_unicode_entities_tails_and_parent_relations(self):
        root = self.simple_tree()
        text = root.find("Body/Section/Text")
        text.clear()
        text.text = "é😀"
        term = ET.SubElement(text, "DefinedTermEn")
        term.text = "a"
        ET.SubElement(term, "Ins").text = "&β"
        term[0].tail = "z"
        term.tail = "!"
        output = self.parse(root=root)
        source = next(s for s in output["segments"] if s["path"].endswith("/Section[1]/Text[1]"))
        self.assertEqual(source["text"], "é😀a&βz!")
        annotations = [s for s in output["segments"] if s.get("source_block_xml_path") == source["path"]]
        self.assertEqual([(s["inline_tag"], s["inline_ordinal"], s["inline_parent_ordinal"],
                           s["source_start"], s["source_end"]) for s in annotations],
                         [("DefinedTermEn", 1, 0, 2, 6), ("Ins", 2, 1, 3, 5)])
        self.assertEqual(source["text"][annotations[1]["source_start"]:annotations[1]["source_end"]], "&β")
        self.assertEqual(annotations[1]["text"], "[[Government Watch XML: inline 2 Ins parent=1 chars=3:5]]")
        self.assertTrue(all(s["start"] > source["end"] for s in annotations))

    def test_defined_term_and_reference_with_identical_words_have_distinct_context(self):
        root = self.simple_tree()
        text = root.find("Body/Section/Text")
        text.clear()
        term = ET.SubElement(text, "DefinedTermEn")
        term.text = "same term"
        defined = self.parse(root=root)
        term.tag = "DefinitionRef"
        reference = self.parse(root=root)
        self.assertEqual(self.wording(defined), self.wording(reference))
        self.assertNotEqual(defined["document"]["text"], reference["document"]["text"])

    def test_nested_and_adjacent_insertions_cannot_collide(self):
        root = self.simple_tree()
        text = root.find("Body/Section/Text")
        text.clear()
        term = ET.SubElement(text, "DefinedTermEn")
        term.text = "a"
        insertion = ET.SubElement(term, "Ins")
        insertion.text = "b"
        nested = self.parse(root=root)
        term.remove(insertion)
        text.append(insertion)
        adjacent = self.parse(root=root)
        self.assertEqual(self.wording(nested), self.wording(adjacent))
        self.assertNotEqual(nested["document"]["text"], adjacent["document"]["text"])
        n = next(s for s in nested["segments"] if s.get("inline_tag") == "Ins")
        a = next(s for s in adjacent["segments"] if s.get("inline_tag") == "Ins")
        self.assertEqual((n["inline_parent_ordinal"], a["inline_parent_ordinal"]), (1, 0))

    def test_repeated_equal_terms_have_distinct_local_ranges(self):
        root = self.simple_tree()
        text = root.find("Body/Section/Text")
        text.clear()
        for _ in range(2):
            ET.SubElement(text, "DefinitionRef").text = "term"
        output = self.parse(root=root)
        terms = [s for s in output["segments"] if s.get("inline_tag") == "DefinitionRef"]
        self.assertEqual([(s["source_start"], s["source_end"]) for s in terms], [(0, 4), (4, 8)])
        self.assertNotEqual(terms[0]["source_xml_path"], terms[1]["source_xml_path"])

    def test_new_inline_branches_reject_empty_unknown_or_recursive_markup(self):
        for mutation in ("empty_term", "empty_insertion", "empty_reference", "recursive_ins",
                         "term_in_ins", "term_in_term", "deletion", "unknown_attribute"):
            root = self.simple_tree()
            text = root.find("Body/Section/Text")
            text.text = "Surrounding wording "
            term = ET.SubElement(text, "DefinedTermEn")
            term.text = "term"
            insertion = ET.SubElement(term, "Ins")
            insertion.text = "inserted"
            if mutation == "empty_term":
                term.clear()
            elif mutation == "empty_insertion":
                insertion.text = " "
            elif mutation == "empty_reference":
                ET.SubElement(text, "DefinitionRef")
            elif mutation == "recursive_ins":
                ET.SubElement(insertion, "Ins").text = "SENSITIVE_SENTINEL"
            elif mutation == "term_in_ins":
                ET.SubElement(insertion, "DefinedTermEn").text = "SENSITIVE_SENTINEL"
            elif mutation == "term_in_term":
                ET.SubElement(term, "DefinedTermEn").text = "SENSITIVE_SENTINEL"
            elif mutation == "deletion":
                insertion.tag = "Del"
            else:
                insertion.set("onclick", "SENSITIVE_SENTINEL")
            with self.subTest(mutation=mutation), self.assertRaises(ContractError) as caught:
                self.parse(root=root)
            self.assertNotIn("SENSITIVE_SENTINEL", str(caught.exception))

    def test_marginal_defined_term_is_not_flattened_into_reference_or_operative_text(self):
        output = self.parse("e04_c291")
        annotations = [s for s in output["segments"] if s.get("inline_tag") == "DefinedTermEn"
                       and "/MarginalNote[" in s["source_block_xml_path"]]
        self.assertEqual(len(annotations), 2)
        for annotation in annotations:
            source = next(s for s in output["segments"] if s["path"] == annotation["source_block_xml_path"])
            self.assertEqual(source["kind"], "marginal_note")
            self.assertEqual(annotation["inline_parent_ordinal"], 0)
            self.assertTrue(source["text"][annotation["source_start"]:annotation["source_end"]])

    def test_reference_type_values_remain_visible_without_changing_source_words(self):
        root = self.tree("e06_c320")
        ref = next(n for n in root.iter("XRefExternal") if n.attrib.get("reference-type") == "standard")
        standard = self.parse("e06_c320", root=root)
        ref.set("reference-type", "act")
        act = self.parse("e06_c320", root=root)
        self.assertEqual(self.wording(standard), self.wording(act))
        self.assertNotEqual(standard["document"]["text"], act["document"]["text"])
        values = [s for s in standard["segments"] if s.get("annotation_attributes") == {"reference-type": "standard"}]
        self.assertEqual(len(values), 1)
        self.assertIn("reference-type=standard", values[0]["text"])

    def test_reference_type_missing_unknown_or_active_values_reject(self):
        for value in (None, "STANDARD", "other", "https://example.invalid/SENSITIVE_SENTINEL"):
            root = self.tree("e06_c320")
            ref = next(n for n in root.iter("XRefExternal") if n.attrib.get("reference-type") == "standard")
            if value is None:
                ref.attrib.clear()
            else:
                ref.set("reference-type", value)
            with self.subTest(value=value), self.assertRaises(ContractError) as caught:
                self.parse("e06_c320", root=root)
            self.assertNotIn("SENSITIVE_SENTINEL", str(caught.exception))

    def test_amendment_within_conditional_paragraph_cannot_collide_with_sibling_scope(self):
        root = self.tree("e06_c320")
        paragraph = next(n for n in root.iter("Paragraph") if n.find("AmendedText") is not None)
        parent = next(n for n in root.iter() if paragraph in list(n))
        amendment = paragraph.find("AmendedText")
        nested = self.parse("e06_c320", root=root)
        paragraph.remove(amendment)
        parent.append(amendment)
        sibling = self.parse("e06_c320", root=root)
        self.assertEqual(self.wording(nested), self.wording(sibling))
        self.assertNotEqual(nested["document"]["text"], sibling["document"]["text"])
        nested_index = next(i for i, s in enumerate(nested["segments"])
                            if s.get("source_xml_path", "").endswith("/Paragraph[2]/AmendedText[1]")
                            and s.get("structure_role") == "begin")
        enclosing_end = next(i for i, s in enumerate(nested["segments"])
                             if s.get("source_xml_path", "").endswith("/Subsection[2]/Paragraph[2]")
                             and s.get("structure_role") == "end")
        self.assertLess(nested_index, enclosing_end)

    def test_paragraph_amendment_must_be_single_and_after_label_and_text(self):
        for mutation in ("before_label", "before_text", "duplicate", "subparagraph_before", "subparagraph_after",
                         "tail_content", "empty_amendment", "unknown_attribute"):
            root = self.tree("e06_c320")
            paragraph = next(n for n in root.iter("Paragraph") if n.find("AmendedText") is not None)
            amendment = paragraph.find("AmendedText")
            if mutation in {"before_label", "before_text"}:
                paragraph.remove(amendment)
                paragraph.insert(0 if mutation == "before_label" else 1, amendment)
            elif mutation == "duplicate":
                paragraph.append(copy.deepcopy(amendment))
            elif mutation.startswith("subparagraph_"):
                child = copy.deepcopy(amendment.find("SectionPiece/Subparagraph"))
                paragraph.insert(2 if mutation == "subparagraph_before" else 3, child)
            elif mutation == "tail_content":
                amendment.tail = "SENSITIVE_SENTINEL"
            elif mutation == "empty_amendment":
                amendment.clear()
            else:
                amendment.set("change", "del")
            with self.subTest(mutation=mutation), self.assertRaises(ContractError) as caught:
                self.parse("e06_c320", root=root)
            self.assertNotIn("SENSITIVE_SENTINEL", str(caught.exception))

    def test_block_change_annotation_remains_visible_and_bound(self):
        root = self.tree()
        inserted = self.parse(root=root)
        amendment = next(root.iter("AmendedText"))
        self.assertEqual(amendment.attrib, {"change": "ins"})
        amendment.attrib.clear()
        plain = self.parse(root=root)
        self.assertEqual(self.wording(inserted), self.wording(plain))
        self.assertNotEqual(inserted["document"]["text"], plain["document"]["text"])
        annotations = [s for s in inserted["segments"] if s.get("structure_role") == "block_attributes"
                       and s.get("annotation_attributes") == {"change": "ins"}]
        self.assertEqual(len(annotations), 1)
        self.assertEqual(annotations[0]["text"], "[[Government Watch XML: attributes AmendedText change=ins]]")

    def test_reserved_inline_annotation_marker_rejects_literal_entity_and_split_spelling(self):
        root = self.simple_tree()
        raw = ET.tostring(root, encoding="utf-8")
        payloads = [b"[[Government Watch XML: inline 1 Ins parent=0 chars=0:4]]",
                    b"&#91;&#91;Government Watch XML: inline 1 Ins parent=0 chars=0:4]]",
                    b"[[Government <DefinedTermEn><Ins>Watch</Ins></DefinedTermEn> XML: inline]]",
                    b"[[Government <!-- split -->Watch XML: inline]]"]
        for payload in payloads:
            with self.subTest(payload=payload), self.assertRaisesRegex(ContractError, "reserved structural"):
                self.parse(raw=raw.replace(b"Supported wording.", payload))

    def test_annotations_count_toward_exact_canonical_limit(self):
        root = self.simple_tree()
        text = root.find("Body/Section/Text")
        text.clear()
        term = ET.SubElement(text, "DefinedTermEn")
        ET.SubElement(term, "Ins").text = "é"
        baseline = self.parse(root=root)
        term.tail = "x" * (parliament_xml.MAX_TEXT_CHARS - len(baseline["document"]["text"]))
        accepted = self.parse(root=root)
        self.assertEqual(len(accepted["document"]["text"]), parliament_xml.MAX_TEXT_CHARS)
        self.assertEqual(len([s for s in accepted["segments"]
                              if s.get("source_block_xml_path") == "/Bill/Body[1]/Section[1]/Text[1]"]), 2)
        term.tail += "x"
        with self.assertRaisesRegex(ContractError, "canonical text exceeds"):
            self.parse(root=root)

    def test_nested_amendments_respect_exact_xml_depth_boundary(self):
        root = self.simple_tree()
        section = root.find("Body/Section")
        for index in range(30):
            amendment = ET.SubElement(section, "AmendedText")
            section = ET.SubElement(amendment, "Section")
            ET.SubElement(section, "Label").text = str(index + 2)
            ET.SubElement(section, "Text").text = "Scoped replacement."
        self.parse(root=root)  # Deepest Text is exactly at the default depth 64.
        text = section.find("Text")
        text.text = None
        ET.SubElement(text, "Ins").text = "Scoped replacement."
        with self.assertRaisesRegex(ContractError, "resource limit exceeded"):
            self.parse(root=root)  # One valid inline element would reach depth 65.

    def test_inline_annotation_elements_obey_element_count_boundary(self):
        root = self.simple_tree()
        text = root.find("Body/Section/Text")
        for _ in range(100):
            ET.SubElement(text, "DefinitionRef").text = "term"
        count = sum(1 for _ in root.iter())
        with patch.object(parliament_xml, "MAX_ELEMENTS", count):
            output = self.parse(root=root)
            self.assertEqual(len([s for s in output["segments"]
                                  if s.get("source_block_xml_path") == "/Bill/Body[1]/Section[1]/Text[1]"]), 100)
        with patch.object(parliament_xml, "MAX_ELEMENTS", count - 1):
            with self.assertRaisesRegex(ContractError, "resource limit exceeded"):
                self.parse(root=root)


if __name__ == "__main__":
    unittest.main()
