"""Rendering security and reader-facing state contracts; no network or model calls."""

from __future__ import annotations

import copy
import re
import unittest
from html.parser import HTMLParser

from government_watch.render import render_html, render_markdown


def report_fixture() -> dict:
    old = {
        "parliament": 44, "session": 1, "bill_number": "C-900",
        "language": "en", "version_label": "First reading",
        "published_at": "2026-01-01", "source_url": "https://www.parl.ca/example/old",
        "text": "The Minister may publish a report.", "completeness": "complete",
    }
    new = {**old, "version_label": "As amended", "published_at": "2026-02-01",
           "source_url": "https://www.parl.ca/example/new",
           "text": "The Minister shall publish a report."}
    finding = {
        "finding_id": "f1", "change_type": "rewording",
        "category": "rights_duties_and_permissions", "review_priority": "high",
        "headline": "Reporting wording changes from may to shall",
        "old_quote": old["text"], "new_quote": new["text"],
        "old_clause": "Clause 4", "new_clause": "Clause 4",
        "what_changed": "The quoted publication provision replaces may with shall.",
        "why_it_may_matter": "The wording merits review of the reporting duty and its context.",
        "context_quotes": [], "finding_sha256": "f" * 64,
        "evidence": {
            "old": {"start": 0, "end": len(old["text"]), "quote": old["text"], "side": "old"},
            "new": {"start": 0, "end": len(new["text"]), "quote": new["text"], "side": "new"},
            "context": [],
        },
    }
    return {
        "schema_version": "1.0", "tool_version": "0.1.0a1", "comparison_id": "test-pair",
        "analysis_status": "complete", "outcome": "findings", "review_mode": "fixture_replay",
        "pair_sha256": "a" * 64, "source_hashes": {"old": "b" * 64, "new": "c" * 64},
        "pair": {
            "schema_version": "1.0", "comparison_id": "test-pair", "jurisdiction": "CA-federal",
            "comparison_type": "bill_versions", "origin": "synthetic",
            "scope": {"kind": "selected_clauses", "description": "Only clause 4."},
            "old": old, "new": new,
        },
        "findings": [finding], "reviews": [{"finding_id": "f1", "accepted": True, "reasons": [], "audit": None}],
        "counts": {"proposed": 1, "approved": 1, "rejected": 0, "unreviewed": 0, "displayed": 1, "not_displayed": 0},
        "coverage": {"input_complete": True, "analyst_complete": True, "candidate_limit_reached": False},
        "limitations": ["Selected clauses only."], "errors": [], "provenance": {"fixture": True},
    }


class PageInspector(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags = []
        self.links = []
        self.attributes = []
        self.code_text = []
        self._in_code = False

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        self.attributes.extend(attrs)
        if tag == "a":
            self.links.extend(value for name, value in attrs if name == "href")
        if tag == "code":
            self._in_code = True
            self.code_text.append("")

    def handle_endtag(self, tag):
        if tag == "code":
            self._in_code = False

    def handle_data(self, data):
        if self._in_code:
            self.code_text[-1] += data


class RenderTests(unittest.TestCase):
    def test_malicious_text_cannot_become_html_or_active_attributes(self):
        report = report_fixture()
        payload = '</code></pre><script>alert(1)</script><img src=x onerror="alert(2)"> & “quote”'
        report["findings"][0]["old_quote"] = payload
        report["findings"][0]["headline"] = payload
        report["findings"][0]["what_changed"] = payload
        report["pair"]["new"]["version_label"] = payload
        report["limitations"] = [payload]
        report["provenance"] = {"model": payload}
        page = render_html(report)
        parsed = PageInspector()
        parsed.feed(page)
        self.assertNotIn("script", parsed.tags)
        self.assertNotIn("img", parsed.tags)
        self.assertFalse(any(name.lower().startswith("on") for name, _ in parsed.attributes))
        self.assertIn(payload, parsed.code_text)
        self.assertIn("Content-Security-Policy", page)

    def test_only_safe_https_source_urls_become_links(self):
        bad_urls = [
            "javascript:alert(1)", "data:text/html,<script>alert(1)</script>",
            "//evil.example/x", "https:///evil.example", "https://user:pass@evil.example/",
            "https://good.example\\@evil.example/", "https://good.example/\nattack",
            "https://example.com:99999/", "https://[bad/", "http://www.parl.ca/",
            'https://bad"host.example/', "https://bad%40host.example/", "https://-bad.example/",
        ]
        for bad in bad_urls:
            with self.subTest(url=bad):
                report = report_fixture()
                report["pair"]["old"]["source_url"] = bad
                parsed = PageInspector()
                parsed.feed(render_html(report))
                self.assertEqual(parsed.links, ["#report", "https://www.parl.ca/example/new"])
                markdown = render_markdown(report)
                self.assertIn("Earlier source: No safe HTTPS source link supplied.", markdown)
        report = report_fixture()
        report["pair"]["old"]["source_url"] = 'https://www.parl.ca/a?q="value"&x=1'
        parsed = PageInspector()
        parsed.feed(render_html(report))
        self.assertIn(report["pair"]["old"]["source_url"], parsed.links)
        self.assertFalse(any(name.lower().startswith("on") for name, _ in parsed.attributes))

    def test_markdown_quote_cannot_close_its_evidence_fence(self):
        report = report_fixture()
        quote = 'First line\n```\n<script>alert(1)</script>\n``````\n[click](javascript:evil)\nLast line'
        report["findings"][0]["old_quote"] = quote
        report["findings"][0]["headline"] = '<img src=x onerror=evil> [click](javascript:evil)\n# fake heading'
        markdown = render_markdown(report)
        self.assertIn("```````text\n" + quote + "\n```````", markdown)
        self.assertNotIn("\n# fake heading", markdown)
        self.assertIn("&lt;img", markdown)
        self.assertIn(r"\[click\]\(javascript:evil\)", markdown)

    def test_html_quotes_preserve_unicode_and_whitespace(self):
        report = report_fixture()
        quote = '\n“L’office”\u00a0shall\tact.\r\n  Clause 5 — café & <section>.'
        report["findings"][0]["new_quote"] = quote
        parsed = PageInspector()
        parsed.feed(render_html(report))
        self.assertIn(quote, parsed.code_text)
        self.assertIn(quote, render_markdown(report))

    def test_all_findings_remain_visible_beyond_first_five(self):
        report = report_fixture()
        report["findings"] = [
            {**copy.deepcopy(report["findings"][0]), "finding_id": f"f{i}", "headline": f"Unique finding {i}"}
            for i in range(1, 8)
        ]
        report["counts"].update(proposed=7, approved=7, displayed=5, not_displayed=2)
        for renderer in (render_html, render_markdown):
            rendered = renderer(report)
            self.assertIn("Additional approved findings", rendered)
            for i in range(1, 8):
                self.assertIn(f"Unique finding {i}", rendered)
            self.assertLess(rendered.index("Unique finding 5"), rendered.index("Additional approved findings"))
            self.assertLess(rendered.index("Additional approved findings"), rendered.index("Unique finding 6"))

    def test_fixture_supplied_and_live_review_modes_are_distinct(self):
        expected = {
            "fixture_replay": ("Fixture replay", "No live model review was performed"),
            "supplied_review": ("Supplied review", "not a live model run"),
            "live_model": ("Live model review", "semantic judgments can still be wrong"),
        }
        for mode, messages in expected.items():
            for renderer in (render_html, render_markdown):
                with self.subTest(mode=mode, renderer=renderer.__name__):
                    report = report_fixture()
                    report["review_mode"] = mode
                    rendered = renderer(report)
                    for message in messages:
                        self.assertIn(message, rendered)
                    self.assertIn("Synthetic example", rendered)
                    self.assertIn("does not describe an actual bill", rendered)

    def test_failed_or_incomplete_status_never_implies_no_change(self):
        for status, outcome, heading in (
            ("failed", "failed", "Review failed"),
            ("incomplete", "needs_review", "Review incomplete"),
            ("complete", "no_verified_findings", "No findings passed the configured checks"),
        ):
            for renderer in (render_html, render_markdown):
                report = report_fixture()
                report.update(analysis_status=status, outcome=outcome, findings=[])
                report["errors"] = ["Extraction ended early."] if status == "failed" else []
                rendered = renderer(report)
                self.assertIn(heading, rendered)
                self.assertIn("No accepted findings to display", rendered)
                self.assertNotIn("No material changes", rendered)
                self.assertNotIn("The bill is unchanged", rendered)
                if status == "failed":
                    self.assertIn("Extraction ended early", rendered)
                if outcome == "no_verified_findings":
                    self.assertIn("does not establish that the bill is unchanged", rendered)

    def test_rejection_reason_and_unapplied_suggestion_remain_separate(self):
        report = report_fixture()
        report["reviews"].append({
            "finding_id": "rejected-2", "accepted": False,
            "reasons": ["Quote does not match the source."],
            "audit": {"checks": {"context_preserved": {"pass": False, "reason": "Exception omitted."}},
                      "verdict": "reject", "suggested_fix": "Include the exception."},
        })
        report["counts"].update(proposed=2, rejected=1)
        for renderer in (render_html, render_markdown):
            rendered = renderer(report)
            held = rendered.index("Held and rejected candidates")
            self.assertGreater(rendered.index("Quote does not match the source"), held)
            self.assertIn("Exception omitted", rendered)
            self.assertIn("Reviewer suggestion, not an applied correction", rendered)

    def test_source_identity_scope_dates_and_offsets_are_shown(self):
        report = report_fixture()
        for renderer in (render_html, render_markdown):
            rendered = renderer(report)
            self.assertIn("First reading", rendered)
            self.assertIn("As amended", rendered)
            self.assertIn("Clause 4", rendered)
            self.assertIn("Unicode code points; end exclusive", rendered)
            self.assertIn("Source URLs are supplied metadata", rendered)
            self.assertIn("Only clause 4", rendered)
            self.assertIn("do not establish legal effects", rendered)
        self.assertIn("2026-01-01", render_html(report))
        self.assertIn("2026-02-01", render_html(report))

    def test_render_does_not_mutate_input_or_embed_remote_assets(self):
        report = report_fixture()
        before = copy.deepcopy(report)
        page = render_html(report)
        render_markdown(report)
        self.assertEqual(report, before)
        self.assertNotRegex(page, re.compile(r"<(?:script|iframe|img|link)\b", re.IGNORECASE))
        self.assertNotIn("@import", page)
        self.assertNotIn("url(", page)


if __name__ == "__main__":
    unittest.main()
