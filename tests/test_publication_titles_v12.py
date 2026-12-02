"""Publication titles must remain source-bound under hostile HTML mutations."""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import re
import tempfile
import unittest

from government_watch.acquisition import _crosscheck, acquire_pair, verify_bundle
from government_watch.contracts import ContractError, read_json
from government_watch.parliament_http import FetchResult, ParliamentHTTPError, discover_document
from government_watch.parliament_xml import parse_bill_xml


ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / "benchmarks/extraction-2026-12-02/evaluation_sources"
CASES = ("e01_c226", "e02_c228", "e05_c295", "e06_c321")


def source(case, side):
    folder = SOURCES / case
    manifest = read_json(folder / "manifest.json")
    records = {item["kind"]: item for item in manifest["sources"][side]["documents"]}
    return {kind: ((folder / row["file"]).read_bytes(), row) for kind, row in records.items()}


class RetainedClient:
    def __init__(self, case):
        self.records = {}
        self.calls = []
        for side in ("old", "new"):
            for kind, (raw, row) in source(case, side).items():
                self.records[(row["url"], kind)] = (raw, row)

    def fetch(self, url, *, kind):
        self.calls.append((url, kind))
        raw, row = self.records[(url, kind)]
        return FetchResult(url, raw, row["content_type"], row["retrieved_at_utc"],
                           hashlib.sha256(raw).hexdigest(), 200)


class PublicationTitleV12Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.modern, cls.row = source("e06_c321", "old")["html"]
        cls.legacy, cls.legacy_row = source("e01_c226", "old")["html"]
        cls.body = re.search(rb'<p\b[^>]*ext:n="en-LongTitle-body"[^>]*>.*?</p>', cls.modern, re.S).group()
        cls.cover = re.search(rb'<div\b[^>]*ext:n="en-LongTitle-cover-mem"[^>]*>.*?</div>', cls.modern, re.S).group()
        cls.legacy_body = re.search(
            rb'<div ext:n="" lang="en-ca" style="text-align: justify; font-size:0\.80rem;[^>]*>.*?</div>',
            cls.legacy, re.S).group()

    def discover(self, raw=None, *, legacy=False):
        return discover_document(raw if raw is not None else self.modern,
                                 self.legacy_row["url"] if legacy else self.row["url"],
                                 discovery_profile="1.2")

    def reject(self, raw, *, legacy=False):
        with self.assertRaises(ParliamentHTTPError) as caught:
            self.discover(raw, legacy=legacy)
        self.assertNotIn("SENSITIVE_SENTINEL", str(caught.exception))

    def test_all_development_publication_titles_match_the_xml_and_preserve_display_titles(self):
        for case in CASES:
            for side in ("old", "new"):
                with self.subTest(case=case, side=side):
                    records = source(case, side)
                    html, hrow = records["html"]
                    xml, xrow = records["xml"]
                    old = discover_document(html, hrow["url"])
                    retained = read_json(SOURCES / case / "manifest.json")["sources"][side]["discovery"]
                    self.assertEqual(old, retained)
                    found = discover_document(html, hrow["url"], discovery_profile="1.2")
                    self.assertEqual(found["title"], old["title"])
                    self.assertEqual(found["display_title"], old["title"])
                    self.assertEqual(found["discovery_profile"], "1.2")
                    identity = {key: found[key] for key in ("parliament", "session", "bill_number", "language")}
                    parsed = parse_bill_xml(xml, **identity, source_url=xrow["url"],
                                            expected_version=found["version"], extraction_version="1.2")
                    _crosscheck(found, parsed, identity)
                    if case == "e06_c321" and side == "old":
                        self.assertNotEqual(found["display_title"], found["publication_title"])
                    expected = "legacy_title_tables" if side == "old" and case in {"e01_c226", "e02_c228"} else "named_long_titles"
                    self.assertEqual(found["publication_title_evidence"]["layout"], expected)

    def test_c321_recovery_retains_and_reconstructs_the_new_discovery_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "bundle"
            client = RetainedClient("e06_c321")
            result = acquire_pair(parliament=44, session=1, bill_number="C-321", old_version="first-reading",
                                  new_version="third-reading", client=client, out=output, extraction_version="1.2")
            self.assertEqual(len(client.calls), 4)
            self.assertEqual(result, verify_bundle(output))
            discovery = result["manifest"]["sources"]["old"]["discovery"]
            self.assertNotEqual(discovery["display_title"], discovery["publication_title"])
            original = read_json(output / "manifest.json")
            for mutation in ("display", "title", "layout", "missing", "profile"):
                altered = copy.deepcopy(original)
                record = altered["sources"]["old"]
                if mutation == "display":
                    record["discovery"]["display_title"] = "SENSITIVE_SENTINEL"
                elif mutation == "title":
                    record["discovery"]["publication_title"] = "SENSITIVE_SENTINEL"
                elif mutation == "layout":
                    record["discovery"]["publication_title_evidence"]["layout"] = "SENSITIVE_SENTINEL"
                elif mutation == "profile":
                    record["discovery"]["discovery_profile"] = "1.0"
                else:
                    del record["discovery"]
                (output / "manifest.json").write_text(json.dumps(altered), encoding="utf-8")
                with self.subTest(mutation=mutation), self.assertRaises(ContractError):
                    verify_bundle(output)

    def test_legacy_c321_rejection_and_existing_bundle_conventions_are_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaisesRegex(ContractError, "bill titles disagree"):
            acquire_pair(parliament=44, session=1, bill_number="C-321", old_version="first-reading",
                         new_version="third-reading", client=RetainedClient("e06_c321"),
                         out=Path(tmp) / "unused", extraction_version="1.1")
        for case in ("r01_c252", "r02_c224", "r03_c281", "e03_c244", "e04_c284"):
            folder = ROOT / "benchmarks/extraction-2026-12-02/results" / case / "1.1/bundle"
            with self.subTest(case=case):
                original = read_json(folder / "manifest.json")
                self.assertEqual(verify_bundle(folder)["manifest"], original)
                self.assertNotIn("discovery", original["sources"]["old"])
        self.assertNotIn("discovery_profile", discover_document(self.modern, self.row["url"]))

    def test_incomplete_duplicate_conflicting_and_mixed_title_layouts_fail(self):
        variants = {
            "missing_cover": self.modern.replace(self.cover, b"", 1),
            "missing_body": self.modern.replace(self.body, b"", 1),
            "missing_both": self.modern.replace(self.cover, b"", 1).replace(self.body, b"", 1),
            "duplicate_body": self.modern.replace(self.body, self.body * 2, 1),
            "duplicate_cover_outside": self.modern.replace(b"</head>", b"</head>" + self.cover, 1),
            "conflict": self.modern.replace(self.body, self.body.replace(b"health care professionals", b"SENSITIVE_SENTINEL"), 1),
            "mixed": self.modern.replace(self.body, self.legacy_body + self.body, 1),
            "unknown_marker": self.modern.replace(b'en-LongTitle-body', b'en-LongTitle-SENSITIVE_SENTINEL', 1),
        }
        for name, raw in variants.items():
            with self.subTest(name=name):
                self.reject(raw)

    def test_title_text_is_not_taken_from_scripts_styles_templates_or_foreign_content(self):
        for tag in (b"script", b"style", b"template", b"svg", b"math", b"iframe", b"textarea", b"noscript"):
            mutated = self.body.replace(b">", b"><" + tag + b">", 1)
            mutated = mutated.replace(b"</p>", b"</" + tag + b"></p>")
            with self.subTest(tag=tag):
                self.reject(self.modern.replace(self.body, mutated, 1))
        self.reject(self.modern.replace(self.body, b"", 1).replace(b"</head>", b"<script>" + self.body + b"</script></head>", 1))

    def test_hidden_foreign_or_active_title_paths_fail(self):
        for attributes in (
            b'hidden', b'aria-hidden="true"', b'inert', b'popover', b'lang="fr"', b'xml:lang="fr"',
            b'onclick="SENSITIVE_SENTINEL"', b'dir="rtl"', b'class="hidden"',
            b'xmlns="urn:SENSITIVE_SENTINEL"', b'xmlns:svg="urn:SENSITIVE_SENTINEL"',
            b'aria-label="SENSITIVE_SENTINEL"', b'id="SENSITIVE_SENTINEL"',
        ):
            changed = self.body.replace(b"<p ", b"<p " + attributes + b" ", 1)
            with self.subTest(attributes=attributes):
                self.reject(self.modern.replace(self.body, changed, 1))
        for style in (b"display:none;", b"visibility:hidden;", b"opacity:0;", b"position:absolute;left:-9999px;",
                      b"font-size:0rem;", b"transform:scale(0);", b"color:transparent;", b"clip-path:inset(100%);",
                      b"d\\69splay:none;", b"/*SENSITIVE_SENTINEL*/display:none;"):
            changed = self.body.replace(b'style="', b'style="' + style, 1)
            with self.subTest(style=style):
                self.reject(self.modern.replace(self.body, changed, 1))
        for target, replacement in (
            (b'<main class="publication">', b'<main class="publication" hidden>'),
            (b'<body class="body-wrapper site-code-parl">', b'<body class="body-wrapper site-code-parl" lang="fr">'),
            (b'id="flow-content"', b'id="flow-content" style="display:none"'),
        ):
            self.assertIn(target, self.modern)
            self.reject(self.modern.replace(target, replacement, 1))

    def test_wrong_context_namespace_label_and_unbalanced_markup_fail(self):
        moved = self.modern.replace(self.body, b"", 1).replace(b'<main class="publication">', self.body + b'<main class="publication">', 1)
        mutations = [moved, self.modern.replace(b'xmlns:ext="urn:com:bfc:xslfo:extension"', b'xmlns:ext="SENSITIVE_SENTINEL"', 1),
                     self.modern.replace(b"BILL C-321", b"BILL C-999"),
                     self.modern.replace(self.body, self.body.removesuffix(b"</p>"), 1),
                     self.modern.replace(b'id="flow-content"', b'id="other-content"', 1),
                     self.modern.replace(b'id="publicationContent"', b'id="other-publication"', 1),
                     self.modern.replace(self.body, self.body.replace(b'<p ', b'<span ', 1).replace(b'</p>', b'</span>'), 1)]
        for i, raw in enumerate(mutations):
            with self.subTest(mutation=i):
                self.reject(raw)

    def test_legacy_layout_has_no_display_title_fallback(self):
        variants = [self.legacy.replace(self.legacy_body, b"", 1),
                    self.legacy.replace(self.legacy_body, self.legacy_body * 2, 1),
                    self.legacy.replace(self.legacy_body, self.legacy_body.replace(b'style="', b'style="display:none;', 1), 1),
                    self.legacy.replace(self.legacy_body, self.legacy_body.replace(b'lang="en-ca"', b'lang="fr"', 1), 1),
                    self.legacy.replace(self.legacy_body, self.legacy_body.replace(b'An Act respecting', b'SENSITIVE_SENTINEL respecting'), 1),
                    self.legacy.replace(self.legacy_body, b"", 1).replace(b"</head>", b"</head>" + self.legacy_body, 1)]
        for i, raw in enumerate(variants):
            with self.subTest(mutation=i):
                self.reject(raw, legacy=True)

    def test_inline_adjacency_and_entity_decoding_are_preserved(self):
        changed = self.modern
        for node in (self.cover, self.body):
            changed = changed.replace(node, node.replace(b"health care professionals", b"health <span>care</span> professionals"), 1)
        found = self.discover(changed)
        self.assertEqual(found["publication_title"], self.discover()["publication_title"])
        changed = self.modern.replace(b"health care professionals", b"health c&#97;re professionals")
        self.assertEqual(self.discover(changed)["publication_title"], found["publication_title"])

    def test_assent_chapter_labels_remain_bound_to_xml(self):
        records = source("e01_c226", "new")
        html, hrow = records["html"]
        xml, xrow = records["xml"]
        found = discover_document(html.replace(b"CHAPTER 11", b"CHAPTER 12"), hrow["url"], discovery_profile="1.2")
        identity = {key: found[key] for key in ("parliament", "session", "bill_number", "language")}
        parsed = parse_bill_xml(xml, **identity, source_url=xrow["url"], expected_version="royal-assent", extraction_version="1.2")
        with self.assertRaisesRegex(ContractError, "labels disagree"):
            _crosscheck(found, parsed, identity)

    def test_unknown_discovery_profiles_fail_without_silent_fallback(self):
        for value in (None, True, [], "1.1", "SENSITIVE_SENTINEL"):
            with self.subTest(value=value), self.assertRaises(ParliamentHTTPError) as caught:
                discover_document(self.modern, self.row["url"], discovery_profile=value)
            self.assertNotIn("SENSITIVE_SENTINEL", str(caught.exception))

    def test_observed_apostrophe_typography_is_comparison_only(self):
        records = source("e02_c228", "new")
        html, hrow = records["html"]
        xml, xrow = records["xml"]
        found = discover_document(html, hrow["url"], discovery_profile="1.2")
        identity = {key: found[key] for key in ("parliament", "session", "bill_number", "language")}
        parsed = parse_bill_xml(xml, **identity, source_url=xrow["url"], expected_version="royal-assent",
                                extraction_version="1.2")
        self.assertIn("Companies’ Creditors", found["publication_title"])
        self.assertIn("Companies' Creditors", parsed["extraction"]["title"])
        _crosscheck(found, parsed, identity)
        # One title copy can use the observed typographic variant without
        # changing the retained source string of the other copy.
        body = re.search(rb'<p\b[^>]*ext:n="en-LongTitle-body"[^>]*>.*?</p>', html, re.S).group()
        changed = html.replace(body, body.replace("’".encode(), b"'"), 1)
        equivalent = discover_document(changed, hrow["url"], discovery_profile="1.2")
        evidence = equivalent["publication_title_evidence"]
        self.assertIn("Companies’ Creditors", evidence["cover"]["text"])
        self.assertIn("Companies' Creditors", evidence["body"]["text"])
        _crosscheck(equivalent, parsed, identity)

    def test_metadata_title_comparison_does_not_fold_meaning_or_other_unicode(self):
        records = source("e02_c228", "new")
        html, hrow = records["html"]
        xml, xrow = records["xml"]
        found = discover_document(html, hrow["url"], discovery_profile="1.2")
        identity = {key: found[key] for key in ("parliament", "session", "bill_number", "language")}
        parsed = parse_bill_xml(xml, **identity, source_url=xrow["url"], expected_version="royal-assent",
                                extraction_version="1.2")
        original = parsed["extraction"]["title"]
        changes = [
            original.replace("An Act", "An Act not", 1),
            original.replace("and the", "or the", 1),
            original.replace("An Act", "an Act", 1),
            original.replace("An Act", "\u0410n Act", 1),
            original.replace("Companies'", "Companies\u2018", 1),
            original.replace("Companies'", "Companies\u02bc", 1),
            original.replace(",", "\u2014", 1),
        ]
        for changed in changes:
            with self.subTest(title=changed):
                self.assertNotEqual(changed, original)
                mutation = copy.deepcopy(parsed)
                mutation["extraction"]["title"] = changed
                with self.assertRaisesRegex(ContractError, "titles disagree"):
                    _crosscheck(found, mutation, identity)


if __name__ == "__main__":
    unittest.main()
