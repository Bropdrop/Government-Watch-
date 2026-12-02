"""Offline official-source boundary tests; no live network requests."""

from __future__ import annotations

import hashlib
import io
import unittest
from datetime import datetime, timezone
from email.message import Message
from pathlib import Path
from unittest.mock import patch
from urllib import error, request

from government_watch.parliament_http import (
    FetchResult, OfficialClient, ParliamentHTTPError, _NoRedirect, _open_request,
    build_document_url, discover_document,
)


SOURCE_DIR = Path(__file__).resolve().parents[1] / "examples" / "real" / "sources"
FIRST_URL = build_document_url(44, 1, "C-234", "en", "first-reading")
THIRD_URL = build_document_url(44, 1, "C-234", "en", "third-reading")
FIRST_XML = "https://www.parl.ca/Content/Bills/441/Private/C-234/C-234_1/C-234_E.xml"
THIRD_XML = "https://www.parl.ca/Content/Bills/441/Private/C-234/C-234_3/C-234_E.xml"
XML_BYTES = b'<?xml version="1.0" encoding="UTF-8"?><Bill><BillNumber>C-234</BillNumber></Bill>'


class FakeResponse:
    def __init__(self, raw, url=FIRST_URL, *, content_type="text/html; charset=utf-8", status=200, extra_headers=()):
        self.raw = raw
        self.url = url
        self.status = status
        self.headers = Message()
        if content_type is not None:
            self.headers["Content-Type"] = content_type
        for key, value in extra_headers:
            self.headers[key] = value
        self.read_limits = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def getcode(self):
        return self.status

    def geturl(self):
        return self.url

    def read(self, limit):
        self.read_limits.append(limit)
        return self.raw[:limit]


def synthetic_second_reading(first: bytes) -> bytes:
    """Controlled mutation reflecting the observed C-234 publication template."""
    result = first.replace(b"C-234 (First Reading)", b"C-234 (Second Reading)")
    result = result.replace(b" - First Reading - ", b" - Second Reading - ")
    result = result.replace(b'/first-reading" aria-controls="" role="tab" aria-selected="True"',
                            b'/first-reading" aria-controls="" role="tab" aria-selected="False"')
    result = result.replace(b'/second-reading" aria-controls="" role="tab" aria-selected="False"',
                            b'/second-reading" aria-controls="" role="tab" aria-selected="True"')
    result = result.replace(b"C-234_1/C-234_E.xml", b"C-234_2/C-234_E.xml")
    result = result.replace(b'ext:stage-en="First Reading"', b'ext:stage-en="As amended by committee"')
    return result.replace(b'ext:stage-date-en="February 7, 2022"', b'ext:stage-date-en="November 23, 2022"')


class DiscoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.first = (SOURCE_DIR / "c234-first-reading.html").read_bytes()
        cls.third = (SOURCE_DIR / "c234-third-reading.html").read_bytes()

    def test_saved_official_pages_discover_exact_identity_exports_and_dates(self):
        cases = [
            (self.first, FIRST_URL, FIRST_XML, "First Reading", "2022-02-07"),
            (self.third, THIRD_URL, THIRD_XML, "Third Reading", "2023-03-29"),
        ]
        for raw, url, xml, stage, published in cases:
            with self.subTest(stage=stage):
                found = discover_document(raw, url)
                self.assertEqual(found["xml_url"], xml)
                self.assertEqual(found["version_label"], stage)
                self.assertEqual(found["published_at"], published)
                self.assertEqual(found["parliament"], 44)
                self.assertEqual(found["session"], 1)
                self.assertEqual(found["bill_number"], "C-234")
                self.assertEqual(found["language"], "en")
                self.assertEqual(found["title"], "An Act to amend the Greenhouse Gas Pollution Pricing Act")
                self.assertEqual([version["id"] for version in found["versions"]],
                                 ["first-reading", "second-reading", "third-reading"])

    def test_publication_slot_does_not_replace_actual_stage(self):
        found = discover_document(synthetic_second_reading(self.first), build_document_url(44, 1, "C-234", "en", "second-reading"))
        self.assertEqual(found["version"], "second-reading")
        self.assertEqual(found["version_tab_label"], "Second Reading")
        self.assertEqual(found["version_label"], "As amended by committee")
        self.assertEqual(found["published_at"], "2022-11-23")

    def test_builder_uses_observed_french_routes(self):
        self.assertEqual(build_document_url(44, 1, "C-234", "fr", "first-reading"),
                         "https://www.parl.ca/documentviewer/fr/44-1/projet-loi/C-234/premiere-lecture")
        self.assertTrue(build_document_url(44, 1, "S-13", "fr", "royal-assent").endswith("/sanction-royal"))
        self.assertTrue(build_document_url(44, 1, "S-13", "en", "third-reading").endswith("/bill/S-13/third-reading"))

    def test_builder_rejects_invalid_identity_or_invented_version(self):
        bad = [(True, 1, "C-234", "en", "first-reading"), (44, 0, "C-234", "en", "first-reading"),
               (44, 1, "C-234/../../", "en", "first-reading"), (44, 1, "C-234", [], "first-reading"),
               (44, 1, "C-234", "en", "latest"), (44, 1, "C-234", "de", "first-reading")]
        for args in bad:
            with self.subTest(args=args), self.assertRaises(ParliamentHTTPError):
                build_document_url(*args)

    def test_metadata_and_selected_publication_must_match_request(self):
        mutations = [
            (b'name="Parliament" content="44"', b'name="Parliament" content="45"'),
            (b'name="Language" content="en"', b'name="Language" content="fr"'),
            (b'name="DocumentCategory" content="Bills"', b'name="DocumentCategory" content="Debates"'),
            (b'C-234 (First Reading)', b'C-235 (First Reading)'),
            (b'ext:bill-en="Bill C-234"', b'ext:bill-en="Bill C-235"'),
            (b'ext:stage-en="First Reading"', b'ext:stage-en="Royal Assent"'),
            (b'aria-selected="True"', b'aria-selected="False"'),
        ]
        for old, new in mutations:
            with self.subTest(old=old), self.assertRaises(ParliamentHTTPError):
                discover_document(self.first.replace(old, new, 1), FIRST_URL)
        with self.assertRaises(ParliamentHTTPError):
            discover_document(self.first, THIRD_URL)

    def test_export_must_match_exact_bill_session_and_language(self):
        for target in (
            "/Content/Bills/451/Private/C-234/C-234_1/C-234_E.xml",
            "/Content/Bills/441/Private/C-235/C-235_1/C-235_E.xml",
            "/Content/Bills/441/Private/C-234/C-234_1/C-234_F.xml",
            "/Content/Bills/441/Private/C-234/C-235_1/C-234_E.xml",
            "https://attacker.invalid/Content/Bills/441/Private/C-234/C-234_1/C-234_E.xml",
            FIRST_XML + "?download=1",
            FIRST_XML + "#section",
        ):
            with self.subTest(target=target), self.assertRaises(ParliamentHTTPError):
                raw = self.first.replace(FIRST_XML.removeprefix("https://www.parl.ca").encode(), target.encode(), 1)
                discover_document(raw, FIRST_URL)

    def test_missing_ambiguous_or_unlabelled_export_fails(self):
        marker = b'<a class="btn btn-export-xml hidden-xs"'
        start = self.first.index(marker)
        end = self.first.index(b"</a>", start) + 4
        link = self.first[start:end]
        for raw in (
            self.first[:start] + self.first[end:],
            self.first[:end] + link + self.first[end:],
            self.first.replace(b"btn-export-xml", b"other-class", 1),
            self.first.replace(b'aria-label="Export the xml version"', b'aria-label="Download something"', 1),
        ):
            with self.subTest(length=len(raw)), self.assertRaises(ParliamentHTTPError):
                discover_document(raw, FIRST_URL)

    def test_multiple_metadata_or_document_headers_fail(self):
        for old, new in (
            (b'<meta name="Session" content="1" />', b'<meta name="Session" content="1" /><meta name="Session" content="1" />'),
            (b'<div id="TableofContent"', b'<div id="TableofContent"></div><div id="TableofContent"'),
            (b'<meta name="Session"', b'<meta name="Session" name="Other"'),
        ):
            with self.subTest(old=old), self.assertRaises(ParliamentHTTPError):
                discover_document(self.first.replace(old, new, 1), FIRST_URL)

    def test_missing_date_is_explicit_and_invalid_date_is_rejected(self):
        missing = self.first.replace(b'ext:stage-date-en="February 7, 2022"', b"", 1)
        self.assertIsNone(discover_document(missing, FIRST_URL)["published_at"])
        for value in (b"Yesterday", b"February 31, 2022"):
            with self.subTest(value=value), self.assertRaises(ParliamentHTTPError):
                discover_document(self.first.replace(b'ext:stage-date-en="February 7, 2022"', b'ext:stage-date-en="' + value + b'"', 1), FIRST_URL)

    def test_untrusted_declarations_and_invalid_encoding_are_rejected(self):
        for raw in (
            b'<!DOCTYPE html SYSTEM "https://attacker.invalid/entity">' + self.first,
            b'<!ENTITY external SYSTEM "file:///etc/passwd">' + self.first,
            b"\xff" + self.first,
            self.first + b"\x00",
        ):
            with self.subTest(prefix=raw[:15]), self.assertRaises(ParliamentHTTPError):
                discover_document(raw, FIRST_URL)


class FetchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.first = (SOURCE_DIR / "c234-first-reading.html").read_bytes()
        cls.third = (SOURCE_DIR / "c234-third-reading.html").read_bytes()

    def setUp(self):
        self.transport = patch("government_watch.parliament_http._open_request")
        self.open = self.transport.start()
        self.addCleanup(self.transport.stop)
        self.open.return_value = FakeResponse(self.first)

    def fetch_html(self, client=None):
        client = client or OfficialClient()
        client.fetch(FIRST_URL)
        return client

    def test_html_and_registered_xml_preserve_raw_bytes_and_hashes(self):
        client = OfficialClient(max_requests=4)
        self.open.side_effect = [
            FakeResponse(self.first), FakeResponse(XML_BYTES, FIRST_XML, content_type="text/xml"),
            FakeResponse(self.third, THIRD_URL), FakeResponse(XML_BYTES, THIRD_XML, content_type="application/xml"),
        ]
        results = [client.fetch(FIRST_URL), client.fetch(FIRST_XML, kind="xml"),
                   client.fetch(THIRD_URL), client.fetch(THIRD_XML, kind="xml")]
        self.assertEqual(client.requests_made, 4)
        self.assertTrue(all(isinstance(result, FetchResult) for result in results))
        self.assertEqual(results[0].raw, self.first)
        self.assertEqual(results[1].raw, XML_BYTES)
        self.assertEqual(results[0].sha256, hashlib.sha256(self.first).hexdigest())
        self.assertEqual(datetime.fromisoformat(results[0].retrieved_at_utc).utcoffset(), timezone.utc.utcoffset(None))
        self.assertEqual(results[0].status, 200)

    def test_fetch_uses_get_without_credentials_or_asset_requests(self):
        self.fetch_html()
        self.assertEqual(self.open.call_count, 1)
        req, timeout = self.open.call_args.args
        self.assertEqual(req.full_url, FIRST_URL)
        self.assertEqual(req.method, "GET")
        self.assertEqual(timeout, 30)
        self.assertEqual(req.get_header("Accept-encoding"), "identity")
        self.assertIsNone(req.get_header("Authorization"))
        self.assertIsNone(req.get_header("Cookie"))
        self.assertIsNone(req.data)

    def test_untrusted_urls_fail_before_transport(self):
        bad_urls = [
            FIRST_URL.replace("https://", "http://"),
            FIRST_URL.replace("www.parl.ca", "www.parl.ca.attacker.invalid"),
            FIRST_URL.replace("www.parl.ca", "www.parl.ca."),
            FIRST_URL.replace("www.parl.ca", "127.0.0.1"),
            FIRST_URL.replace("www.parl.ca", "user:secret@www.parl.ca"),
            FIRST_URL.replace("www.parl.ca", "www.parl.ca:444"),
            FIRST_URL + "?", FIRST_URL + "#", FIRST_URL + "?secret=1", FIRST_URL + "#anchor",
            FIRST_URL.replace("/bill/", "/%62ill/"), "\n" + FIRST_URL,
            FIRST_URL.replace("/bill/", "\\bill\\"),
            FIRST_URL.replace("first-reading", "latest"),
            "https://www.parl.ca/legisinfo/en/bill/44-1/c-234",
        ]
        for url in bad_urls:
            with self.subTest(url=url), self.assertRaises(ParliamentHTTPError):
                OfficialClient().fetch(url)
        self.open.assert_not_called()

    def test_explicit_port_443_and_observed_path_case_are_canonicalized(self):
        result = OfficialClient().fetch(FIRST_URL.replace("www.parl.ca/", "www.parl.ca:443/").replace("/documentviewer/", "/DocumentViewer/"))
        self.assertEqual(result.url, FIRST_URL)
        self.assertEqual(self.open.call_args.args[0].full_url, FIRST_URL)

    def test_xml_cannot_be_fetched_before_discovery_or_by_guessing(self):
        with self.assertRaises(ParliamentHTTPError):
            OfficialClient().fetch(FIRST_XML, "xml")
        self.open.assert_not_called()
        client = self.fetch_html()
        with self.assertRaises(ParliamentHTTPError):
            client.fetch(THIRD_XML, "xml")
        self.assertEqual(self.open.call_count, 1)

    def test_one_client_cannot_cross_bill_or_language_identity(self):
        client = self.fetch_html()
        for url in (build_document_url(44, 1, "C-235", "en", "first-reading"),
                    build_document_url(44, 1, "C-234", "fr", "first-reading"),
                    build_document_url(45, 1, "C-234", "en", "first-reading")):
            with self.subTest(url=url), self.assertRaises(ParliamentHTTPError):
                client.fetch(url)
        self.assertEqual(self.open.call_count, 1)

    def test_xml_export_cannot_be_assigned_to_two_versions(self):
        client = self.fetch_html()
        changed = self.third.replace(b"C-234_3/C-234_E.xml", b"C-234_1/C-234_E.xml")
        self.open.return_value = FakeResponse(changed, THIRD_URL)
        with self.assertRaisesRegex(ParliamentHTTPError, "different publication versions"):
            client.fetch(THIRD_URL)

    def test_invalid_html_does_not_authorize_its_export(self):
        client = OfficialClient()
        invalid = self.first.replace(b'ext:bill-en="Bill C-234"', b'ext:bill-en="Bill C-235"')
        self.open.return_value = FakeResponse(invalid)
        with self.assertRaises(ParliamentHTTPError):
            client.fetch(FIRST_URL)
        with self.assertRaisesRegex(ParliamentHTTPError, "not been authorized"):
            client.fetch(FIRST_XML, "xml")
        self.assertEqual(self.open.call_count, 1)

    def test_resource_limits_reject_nonfinite_or_unbounded_configuration(self):
        for args in ({"timeout": 0}, {"timeout": float("inf")}, {"timeout": True}, {"timeout": 121},
                     {"max_bytes": 0}, {"max_bytes": 32_000_001}, {"max_requests": 0}, {"max_requests": True}, {"max_requests": 101}):
            with self.subTest(args=args), self.assertRaises(ParliamentHTTPError):
                OfficialClient(**args)
        self.open.assert_not_called()

    def test_request_budget_counts_failures_and_never_retries(self):
        client = OfficialClient(max_requests=1)
        body = io.BytesIO(b"SECRET_SOURCE_ERROR")
        self.open.side_effect = error.HTTPError(FIRST_URL, 429, "SECRET_SOURCE_ERROR", {}, body)
        with self.assertRaises(ParliamentHTTPError) as caught:
            client.fetch(FIRST_URL)
        self.assertIn("HTTP 429", str(caught.exception))
        self.assertNotIn("SECRET_SOURCE_ERROR", str(caught.exception))
        self.assertEqual(body.tell(), 0)
        with self.assertRaisesRegex(ParliamentHTTPError, "request limit"):
            client.fetch(FIRST_URL)
        self.assertEqual(self.open.call_count, 1)
        self.assertEqual(client.requests_made, 1)

    def test_redirect_status_and_unexpected_final_url_are_rejected(self):
        self.open.side_effect = error.HTTPError(FIRST_URL, 302, "redirect", {"Location": "https://attacker.invalid"}, io.BytesIO())
        with self.assertRaisesRegex(ParliamentHTTPError, "redirects"):
            OfficialClient().fetch(FIRST_URL)
        self.open.side_effect = None
        self.open.return_value = FakeResponse(self.first, "https://attacker.invalid/bill")
        with self.assertRaises(ParliamentHTTPError):
            OfficialClient().fetch(FIRST_URL)

    def test_transport_never_echoes_raw_exception(self):
        self.open.side_effect = error.URLError("SECRET_URL_AND_TOKEN")
        with self.assertRaises(ParliamentHTTPError) as caught:
            OfficialClient().fetch(FIRST_URL)
        self.assertNotIn("SECRET_URL_AND_TOKEN", str(caught.exception))
        self.assertEqual(self.open.call_count, 1)

    def test_source_status_type_charset_and_compression_are_checked(self):
        responses = [
            FakeResponse(self.first, status=204),
            FakeResponse(self.first, content_type=None),
            FakeResponse(self.first, content_type="application/json"),
            FakeResponse(self.first, content_type="text/html; charset=iso-8859-1"),
            FakeResponse(self.first, extra_headers=(("Content-Type", "text/html"),)),
            FakeResponse(self.first, extra_headers=(("Content-Encoding", "gzip"),)),
        ]
        for response in responses:
            with self.subTest(headers=str(response.headers)), self.assertRaises(ParliamentHTTPError):
                self.open.return_value = response
                OfficialClient().fetch(FIRST_URL)
            self.assertEqual(response.read_limits, [])

    def test_size_is_checked_from_header_and_bounded_read(self):
        response = FakeResponse(self.first, extra_headers=(("Content-Length", "9000000"),))
        self.open.return_value = response
        with self.assertRaisesRegex(ParliamentHTTPError, "byte limit"):
            OfficialClient().fetch(FIRST_URL)
        self.assertEqual(response.read_limits, [])
        response = FakeResponse(b"x" * 200)
        self.open.return_value = response
        with self.assertRaisesRegex(ParliamentHTTPError, "byte limit"):
            OfficialClient(max_bytes=100).fetch(FIRST_URL)
        self.assertEqual(response.read_limits, [101])

    def test_partial_or_ambiguous_content_length_is_not_accepted(self):
        for headers in ((("Content-Length", "123"),), (("Content-Length", "12, 12"),),
                        (("Content-Length", "12"), ("Content-Length", "12"))):
            with self.subTest(headers=headers), self.assertRaises(ParliamentHTTPError):
                self.open.return_value = FakeResponse(self.first, extra_headers=headers)
                OfficialClient().fetch(FIRST_URL)

    def test_xml_doctype_entities_and_non_utf8_fail_before_parser(self):
        for xml in (
            b'<!DOCTYPE Bill SYSTEM "file:///etc/passwd"><Bill/>',
            b'<!ENTITY dangerous SYSTEM "https://attacker.invalid/"><Bill/>',
            b'<?xml version="1.0" encoding="ISO-8859-1"?><Bill/>',
            "<Bill/>".encode("utf-16"),
        ):
            with self.subTest(xml=xml[:30]):
                self.open.side_effect = [FakeResponse(self.first), FakeResponse(xml, FIRST_XML, content_type="text/xml")]
                client = self.fetch_html()
                with self.assertRaises(ParliamentHTTPError):
                    client.fetch(FIRST_XML, "xml")

    def test_redirect_handler_and_explicit_proxy_opt_out(self):
        req = request.Request(FIRST_URL)
        self.assertIsNone(_NoRedirect().redirect_request(req, None, 302, "", {}, "https://attacker.invalid"))
        with patch("government_watch.parliament_http.request.build_opener") as build:
            # Call the imported original transport seam without network access.
            _open_request(req, 5, trust_env=False)
            handlers = build.call_args.args
            self.assertTrue(any(isinstance(handler, request.ProxyHandler) and handler.proxies == {} for handler in handlers))
            self.assertTrue(any(isinstance(handler, _NoRedirect) for handler in handlers))
            build.return_value.open.assert_called_once_with(req, timeout=5)

    def test_transport_uses_trusted_environment_proxy_configuration_by_default(self):
        req = request.Request(FIRST_URL)
        with patch("government_watch.parliament_http.request.build_opener") as build:
            with patch("government_watch.parliament_http.request.ProxyHandler") as proxy:
                _open_request(req, 5)
                proxy.assert_called_once_with()
                build.return_value.open.assert_called_once_with(req, timeout=5)


if __name__ == "__main__":
    unittest.main()
