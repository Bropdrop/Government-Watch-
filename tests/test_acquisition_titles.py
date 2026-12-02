"""Source-backed title matching must not become a metadata bypass."""

from __future__ import annotations

import copy
from pathlib import Path
import unittest

from government_watch.acquisition import _crosscheck
from government_watch.contracts import ContractError, read_json
from government_watch.parliament_http import discover_document
from government_watch.parliament_xml import parse_bill_xml


ROOT = Path(__file__).resolve().parents[1]
DEVELOPMENT = ROOT / "benchmarks/extraction-2026-12-02/development_sources"


class PublicationTitleTests(unittest.TestCase):
    def source(self, case="r01_c252", side="old"):
        folder = DEVELOPMENT / case
        manifest = read_json(folder / "manifest.json")
        records = {row["kind"]: row for row in manifest["sources"][side]["documents"]}
        html = (folder / records["html"]["file"]).read_bytes()
        raw = (folder / records["xml"]["file"]).read_bytes()
        discovery = discover_document(html, records["html"]["url"])
        identity = {key: discovery[key] for key in ("parliament", "session", "bill_number", "language")}
        parsed = parse_bill_xml(raw, **identity, source_url=records["xml"]["url"],
                                expected_version=discovery["version"], extraction_version="1.1")
        return discovery, parsed, identity

    def test_observed_short_page_titles_match_actual_citation_clauses(self):
        for case in ("r01_c252", "r02_c224", "r03_c281"):
            for side in ("old", "new"):
                with self.subTest(case=case, side=side):
                    discovery, parsed, identity = self.source(case, side)
                    self.assertNotEqual(discovery["title"], parsed["extraction"]["title"])
                    _crosscheck(discovery, parsed, identity)

    def test_unknown_page_title_and_contradictory_xml_short_title_are_rejected(self):
        discovery, parsed, identity = self.source()
        changed = copy.deepcopy(discovery)
        changed["title"] = "Unrelated Act"
        with self.assertRaises(ContractError):
            _crosscheck(changed, parsed, identity)
        changed_xml = copy.deepcopy(parsed)
        changed_xml["extraction"]["short_title"] = "Unrelated Act"
        with self.assertRaises(ContractError):
            _crosscheck(discovery, changed_xml, identity)

    def test_title_in_quoted_amendment_or_different_section_cannot_match(self):
        discovery, parsed, identity = self.source()
        for location in ("/Bill/Body[1]/Section[1]/AmendedText[1]/Section[1]/Text[1]",
                         "/Bill/Body[1]/Section[2]/Text[1]"):
            with self.subTest(location=location):
                changed = copy.deepcopy(parsed)
                next(s for s in changed["segments"] if s["path"] == "/Bill/Body[1]/Section[1]/Text[1]")["path"] = location
                with self.assertRaises(ContractError):
                    _crosscheck(discovery, changed, identity)

    def test_duplicate_or_generated_title_evidence_is_rejected(self):
        discovery, parsed, identity = self.source()
        for variant in ("duplicate", "generated", "extra_text", "wrong_label", "wrong_heading"):
            with self.subTest(variant=variant):
                changed = copy.deepcopy(parsed)
                segment = next(s for s in changed["segments"] if s["path"] == "/Bill/Body[1]/Section[1]/Text[1]")
                if variant == "duplicate":
                    changed["segments"].append(copy.deepcopy(segment))
                elif variant == "generated":
                    segment["generated"] = True
                elif variant == "extra_text":
                    added = copy.deepcopy(segment)
                    added["path"] = "/Bill/Body[1]/Section[1]/Text[2]"
                    changed["segments"].append(added)
                elif variant == "wrong_label":
                    next(s for s in changed["segments"] if s["path"] == "/Bill/Body[1]/Section[1]/Label[1]")["text"] = "2"
                else:
                    next(s for s in changed["segments"] if s["path"] == "/Bill/Body[1]/Heading[1]/TitleText[1]")["text"] = "Other Act"
                with self.assertRaises(ContractError):
                    _crosscheck(discovery, changed, identity)

    def test_legacy_and_unknown_profiles_do_not_use_short_title_fallback(self):
        discovery, parsed, identity = self.source()
        for profile in ("1.0", "unknown"):
            with self.subTest(profile=profile):
                changed = copy.deepcopy(parsed)
                changed["extraction"]["version"] = profile
                with self.assertRaises(ContractError):
                    _crosscheck(discovery, changed, identity)

    def test_identity_date_and_stage_checks_remain_required(self):
        discovery, parsed, identity = self.source()
        for key, value in (("bill_number", "C-999"), ("published_at", "2020-01-01"),
                           ("version_label", "Royal Assent")):
            with self.subTest(key=key):
                changed = copy.deepcopy(discovery)
                changed[key] = value
                with self.assertRaises(ContractError):
                    _crosscheck(changed, parsed, identity)


if __name__ == "__main__":
    unittest.main()
