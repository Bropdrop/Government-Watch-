"""Bounded retrieval and discovery for official Parliament bill publications.

This is intentionally not a general HTTP client. A client is bound to one bill
identity; XML URLs must first be exported by a validated publication page.
Publication URL slots are not procedural events: for example, C-234's
``second-reading`` slot is headed ``As amended by committee``.
"""

from __future__ import annotations

import hashlib
import http.client
import math
import re
import threading
from dataclasses import dataclass
from datetime import date, datetime, timezone
from email.message import Message
from html.parser import HTMLParser
from typing import Any
from urllib import error, request
from urllib.parse import urlsplit

from . import __version__


OFFICIAL_HOST = "www.parl.ca"
SUPPORTED_VERSIONS = ("first-reading", "second-reading", "third-reading", "royal-assent")
_SLUGS = {
    "en": dict(zip(SUPPORTED_VERSIONS, SUPPORTED_VERSIONS)),
    "fr": dict(zip(SUPPORTED_VERSIONS, (
        "premiere-lecture", "deuxieme-lecture", "troisieme-lecture", "sanction-royal",
    ))),
}
_TAB_LABELS = {
    "en": dict(zip(SUPPORTED_VERSIONS, ("First Reading", "Second Reading", "Third Reading", "Royal Assent"))),
    "fr": dict(zip(SUPPORTED_VERSIONS, ("Première lecture", "Deuxième lecture", "Troisième lecture", "Sanction royale"))),
}
# These actual header labels were observed on the official pages documented in
# ACQUISITION_SECURITY.md. Unknown layouts/stages fail closed for inspection.
_ACTUAL_STAGES = {
    "first-reading": {"first reading"},
    "second-reading": {"as amended by committee"},
    "third-reading": {"third reading"},
    "royal-assent": {"royal assent"},
}
_BILL_PATTERN = r"[CS]-[1-9][0-9]{0,4}"
_DOCUMENT_PATH = re.compile(
    r"/(?i:documentviewer)/(?P<language>en|fr)/(?P<parliament>[1-9][0-9]{0,2})-"
    r"(?P<session>[1-9][0-9]?)/(?P<kind>bill|projet-loi)/"
    rf"(?P<bill>{_BILL_PATTERN})/(?P<slug>[a-z-]+)"
)
_XML_PATH = re.compile(
    rf"/Content/Bills/(?P<session_code>[1-9][0-9]{{1,4}})/"
    rf"(?P<category>Government|Private)/(?P<bill>{_BILL_PATTERN})/"
    r"(?P=bill)_(?P<edition>[1-9][0-9]{0,2})/(?P=bill)_(?P<language>E|F)\.xml"
)
_MONTHS = {name: index for index, name in enumerate((
    "January", "February", "March", "April", "May", "June", "July", "August",
    "September", "October", "November", "December",
), start=1)}
_MAX_BYTES_CEILING = 32_000_000


class ParliamentHTTPError(ValueError):
    """An acquisition or identity check failed; text is safe for CLI errors."""


@dataclass(frozen=True)
class FetchResult:
    url: str
    raw: bytes
    content_type: str
    retrieved_at_utc: str
    sha256: str
    status: int


def _integer(value: Any, name: str, maximum: int) -> int:
    if type(value) is not int or not 1 <= value <= maximum:
        raise ParliamentHTTPError(f"{name} must be an integer between 1 and {maximum}.")
    return value


def _space(value: str) -> str:
    return " ".join(value.split())


def _identity(info: dict[str, Any]) -> tuple[int, int, str, str]:
    return info["parliament"], info["session"], info["bill_number"], info["language"]


def build_document_url(
    parliament: int, session: int, bill_number: str, language: str, version: str,
) -> str:
    """Build a known publication-slot URL; this does not assert its existence."""
    _integer(parliament, "Parliament", 999)
    _integer(session, "Session", 99)
    if not isinstance(bill_number, str) or not re.fullmatch(_BILL_PATTERN, bill_number):
        raise ParliamentHTTPError("Bill number must use the C-123 or S-123 format.")
    if not isinstance(language, str) or not isinstance(version, str) or language not in _SLUGS or version not in SUPPORTED_VERSIONS:
        raise ParliamentHTTPError("Unsupported language or publication version.")
    kind = "bill" if language == "en" else "projet-loi"
    return f"https://{OFFICIAL_HOST}/documentviewer/{language}/{parliament}-{session}/{kind}/{bill_number}/{_SLUGS[language][version]}"


def _official_path(url: str) -> str:
    if not isinstance(url, str) or not url or len(url) > 1000:
        raise ParliamentHTTPError("An official bill URL is required.")
    if re.search(r"[\x00-\x20\x7f\\%?#]", url):
        raise ParliamentHTTPError("URL controls, escapes, queries, fragments and backslashes are not permitted.")
    try:
        parts = urlsplit(url)
        if (
            parts.scheme != "https" or parts.netloc not in {OFFICIAL_HOST, OFFICIAL_HOST + ":443"}
            or parts.hostname != OFFICIAL_HOST or parts.port not in {None, 443}
            or parts.username is not None or parts.password is not None
        ):
            raise ParliamentHTTPError("Only credential-free HTTPS on www.parl.ca port 443 is permitted.")
    except ValueError:
        raise ParliamentHTTPError("Only credential-free HTTPS on www.parl.ca port 443 is permitted.") from None
    return parts.path


def _document_info(url: str) -> dict[str, Any]:
    path = _official_path(url)
    match = _DOCUMENT_PATH.fullmatch(path)
    if match is None:
        raise ParliamentHTTPError("URL is not a supported Parliament bill publication path.")
    data = match.groupdict()
    language = data["language"]
    if data["kind"] != ("bill" if language == "en" else "projet-loi"):
        raise ParliamentHTTPError("Publication path language does not match its route.")
    versions = {slug: version for version, slug in _SLUGS[language].items()}
    if data["slug"] not in versions:
        raise ParliamentHTTPError("Unknown publication slot; inspect the official page manually.")
    info = {
        "parliament": int(data["parliament"]), "session": int(data["session"]),
        "bill_number": data["bill"], "language": language, "version": versions[data["slug"]],
    }
    info["url"] = build_document_url(**info)
    return info


def _xml_url(url: str, identity: tuple[int, int, str, str]) -> str:
    path = _official_path(url)
    match = _XML_PATH.fullmatch(path)
    if match is None:
        raise ParliamentHTTPError("XML URL is not a supported Parliament bill export path.")
    parliament, session, bill, language = identity
    expected_language = "E" if language == "en" else "F"
    if (
        match["session_code"] != f"{parliament}{session}"
        or match["bill"] != bill or match["language"] != expected_language
    ):
        raise ParliamentHTTPError("XML export does not match the requested bill, session and language.")
    return f"https://{OFFICIAL_HOST}{path}"


def _reference(href: str) -> str:
    if not isinstance(href, str) or not href:
        raise ParliamentHTTPError("Official publication link is missing.")
    if href.startswith("/") and not href.startswith("//"):
        return f"https://{OFFICIAL_HOST}{href}"
    if href.startswith("https://"):
        return href
    raise ParliamentHTTPError("Publication links must be HTTPS or root-relative official paths.")


def _source_text(raw: bytes, kind: str) -> str:
    if not isinstance(raw, bytes) or not raw or len(raw) > _MAX_BYTES_CEILING:
        raise ParliamentHTTPError("Source bytes are missing or exceed the parser limit.")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeError:
        raise ParliamentHTTPError("Only valid UTF-8 source documents are supported.") from None
    if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", text):
        raise ParliamentHTTPError("Source contains unsupported control characters.")
    if re.search(r"<!\s*ENTITY\b", text, re.I) or (kind == "xml" and re.search(r"<!\s*DOCTYPE\b", text, re.I)):
        raise ParliamentHTTPError("DTD and entity declarations are not supported.")
    if kind == "xml":
        declaration = re.match(r"\s*<\?xml\b[^?]*\?>", text)
        if declaration:
            encoding = re.search(r"\bencoding\s*=\s*['\"]([^'\"]+)['\"]", declaration.group(), re.I)
            if encoding and encoding[1].lower() not in {"utf-8", "utf8"}:
                raise ParliamentHTTPError("Only UTF-8 XML encoding declarations are supported.")
    return text


class _DiscoveryParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.metadata: dict[str, str] = {}
        self.headers: list[dict[str, str]] = []
        self.anchors: list[dict[str, Any]] = []
        self.title_parts: list[str] = []
        self._anchor: dict[str, Any] | None = None
        self._head = False
        self._title = False
        self._title_count = 0
        self._events = 0

    def handle_starttag(self, tag, attrs):
        self._events += 1
        if self._events > 200000:
            raise ParliamentHTTPError("HTML structure exceeds the discovery limit.")
        values: dict[str, str] = {}
        for key, value in attrs:
            if key in values:
                raise ParliamentHTTPError("Ambiguous duplicate HTML attributes are not supported.")
            values[key] = value or ""
        if tag == "head":
            self._head = True
        if tag == "title" and self._head:
            self._title = True
            self._title_count += 1
        if tag == "meta" and self._head and "name" in values:
            name = values["name"].casefold()
            if name in {"documentid", "documenttitle", "language", "parliament", "session", "documentcategory", "institution"}:
                if name in self.metadata:
                    raise ParliamentHTTPError("Duplicate document metadata is ambiguous.")
                self.metadata[name] = values.get("content", "")
        if values.get("id", "").casefold() == "tableofcontent":
            self.headers.append(values)
        if tag == "a":
            if self._anchor is not None:
                raise ParliamentHTTPError("Nested publication links are not supported.")
            self._anchor = {"attrs": values, "text": []}

    def handle_endtag(self, tag):
        if tag == "head":
            self._head = False
        if tag == "title":
            self._title = False
        if tag == "a" and self._anchor is not None:
            self.anchors.append(self._anchor)
            self._anchor = None

    def handle_data(self, data):
        if self._title:
            self.title_parts.append(data)
        if self._anchor is not None:
            self._anchor["text"].append(data)

    def handle_decl(self, decl):
        if _space(decl).casefold() != "doctype html":
            raise ParliamentHTTPError("Only the ordinary HTML doctype is supported.")

    def unknown_decl(self, data):
        raise ParliamentHTTPError("Unsupported declaration in the HTML source.")


def _publication_date(value: str | None) -> str | None:
    if not value:
        return None
    match = re.fullmatch(r"([A-Za-z]+) ([0-9]{1,2}), ([0-9]{4})", _space(value))
    if not match or match[1] not in _MONTHS:
        raise ParliamentHTTPError("The document header date is not in a supported format.")
    try:
        return date(int(match[3]), _MONTHS[match[1]], int(match[2])).isoformat()
    except ValueError:
        raise ParliamentHTTPError("The document header date is invalid.") from None


def discover_document(html_bytes: bytes, requested_url: str) -> dict[str, Any]:
    """Discover explicitly labelled exports and versions; do not guess URLs."""
    info = _document_info(requested_url)
    identity = _identity(info)
    parser = _DiscoveryParser()
    try:
        parser.feed(_source_text(html_bytes, "html"))
        parser.close()
    except ParliamentHTTPError:
        raise
    except (ValueError, AssertionError, RecursionError):
        raise ParliamentHTTPError("The HTML publication structure could not be safely read.") from None
    metadata = parser.metadata
    expected_meta = {
        "language": info["language"], "parliament": str(info["parliament"]),
        "session": str(info["session"]), "documentcategory": "Bills",
    }
    if any(_space(metadata.get(key, "")) != expected for key, expected in expected_meta.items()):
        raise ParliamentHTTPError("Publication metadata does not match the requested bill identity.")
    tab_label = _TAB_LABELS[info["language"]][info["version"]]
    expected_title = f"{info['bill_number']} ({tab_label})"
    if _space(metadata.get("documenttitle", "")).casefold() != expected_title.casefold():
        raise ParliamentHTTPError("Publication title does not match the requested bill and version slot.")
    if len(parser.headers) != 1:
        raise ParliamentHTTPError("Exactly one official document header is required.")
    header = parser.headers[0]
    if _space(header.get("ext:bill-en", "")) != f"Bill {info['bill_number']}":
        raise ParliamentHTTPError("Document header identifies a different bill.")
    stage_en = _space(header.get("ext:stage-en", ""))
    if stage_en.casefold() not in _ACTUAL_STAGES[info["version"]]:
        raise ParliamentHTTPError("Document stage is unsupported or inconsistent with its publication slot.")
    stage = _space(header.get(f"ext:stage-{info['language']}", ""))
    if not stage:
        raise ParliamentHTTPError("The document's actual stage label is missing.")
    versions = []
    exports = []
    selected = []
    seen_versions = set()
    for anchor in parser.anchors:
        attrs = anchor["attrs"]
        label = _space("".join(anchor["text"]))
        if attrs.get("role", "").casefold() == "tab":
            version_info = _document_info(_reference(attrs.get("href", "")))
            if _identity(version_info) != identity:
                raise ParliamentHTTPError("A publication version link identifies a different bill or language.")
            version = version_info["version"]
            if version in seen_versions:
                raise ParliamentHTTPError("Duplicate version tabs are ambiguous.")
            if label.casefold() != _TAB_LABELS[info["language"]][version].casefold():
                raise ParliamentHTTPError("A version tab label does not match its publication URL.")
            seen_versions.add(version)
            versions.append({"id": version, "label": label, "url": version_info["url"]})
            chosen = attrs.get("aria-selected", "").casefold()
            if chosen not in {"true", "false"}:
                raise ParliamentHTTPError("A publication tab has no unambiguous selection state.")
            if chosen == "true":
                selected.append(version_info["url"])
        classes = attrs.get("class", "").split()
        if "btn-export-xml" in classes:
            expected_export_label = "Export the xml version" if info["language"] == "en" else "Exporter la version xml"
            if label != "XML" or _space(attrs.get("aria-label", "")).casefold() != expected_export_label.casefold():
                raise ParliamentHTTPError("XML export link is not explicitly and consistently labelled.")
            exports.append(_xml_url(_reference(attrs.get("href", "")), identity))
    if selected != [info["url"]] or info["version"] not in seen_versions:
        raise ParliamentHTTPError("Selected publication tab does not match the requested version.")
    if len(exports) != 1:
        raise ParliamentHTTPError("Exactly one explicitly labelled XML export is required.")
    page_title = _space("".join(parser.title_parts))
    title_parts = page_title.split(" - ")
    suffix = "Parliament of Canada" if info["language"] == "en" else "Parlement du Canada"
    identity_suffix = f"{info['bill_number']} ({info['parliament']}-{info['session']})"
    if (
        parser._title_count != 1 or len(title_parts) < 4
        or not title_parts[0].endswith(identity_suffix)
        or title_parts[1].casefold() != tab_label.casefold() or title_parts[-1] != suffix
    ):
        raise ParliamentHTTPError("Page title does not consistently identify the requested publication.")
    title = " - ".join(title_parts[2:-1]).strip()
    if not title:
        raise ParliamentHTTPError("Bill title is missing.")
    document_id = metadata.get("documentid")
    if document_id is not None and not re.fullmatch(r"[1-9][0-9]{0,19}", document_id):
        raise ParliamentHTTPError("Document identifier is malformed.")
    return {
        **info, "xml_url": exports[0], "versions": versions,
        "version_label": stage, "version_tab_label": tab_label,
        "stage_label_en": stage_en, "stage_label_fr": header.get("ext:stage-fr"),
        "published_at": _publication_date(header.get("ext:stage-date-en")),
        "title": title, "page_title": page_title, "document_id": document_id,
        "institution": metadata.get("institution"),
    }


class _NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _open_request(req: request.Request, timeout: float, *, trust_env: bool = True):
    # Proxy routing is trusted deployment configuration, never document input.
    # No origin authentication handlers or cookie jar are installed.
    proxy = request.ProxyHandler() if trust_env else request.ProxyHandler({})
    return request.build_opener(proxy, _NoRedirect()).open(req, timeout=timeout)


class OfficialClient:
    """One-bill, serial, no-retry HTTP client with an explicit request budget.

    The timeout bounds individual network operations; it is not a guaranteed
    wall-clock deadline. HTML discovery authorizes an exact XML export for the
    same version. Construction and discovery alone perform no network access.
    """

    def __init__(self, *, timeout: float = 30, max_bytes: int = 8_000_000, max_requests: int = 8, trust_env: bool = True):
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not math.isfinite(timeout) or not 0 < timeout <= 120:
            raise ParliamentHTTPError("timeout must be finite, positive and at most 120 seconds.")
        self.timeout = float(timeout)
        self.max_bytes = _integer(max_bytes, "max_bytes", _MAX_BYTES_CEILING)
        self.max_requests = _integer(max_requests, "max_requests", 100)
        if type(trust_env) is not bool:
            raise ParliamentHTTPError("trust_env must be a boolean deployment setting.")
        self.trust_env = trust_env
        self._requests = 0
        self._identity: tuple[int, int, str, str] | None = None
        self._exports: dict[str, str] = {}
        self._lock = threading.RLock()

    @property
    def requests_made(self) -> int:
        with self._lock:
            return self._requests

    def fetch(self, url: str, kind: str = "html") -> FetchResult:
        with self._lock:
            return self._fetch(url, kind)

    def _fetch(self, url: str, kind: str) -> FetchResult:
        if kind == "html":
            info = _document_info(url)
            identity = _identity(info)
            if self._identity is not None and self._identity != identity:
                raise ParliamentHTTPError("This acquisition client is already bound to another bill identity.")
            canonical_url = info["url"]
        elif kind == "xml":
            if self._identity is None:
                raise ParliamentHTTPError("Fetch and validate the official publication page before its XML export.")
            identity = self._identity
            canonical_url = _xml_url(url, identity)
            if canonical_url not in self._exports:
                raise ParliamentHTTPError("XML URL has not been authorized by a validated publication page.")
        else:
            raise ParliamentHTTPError("Fetch kind must be html or xml.")
        if self._requests >= self.max_requests:
            raise ParliamentHTTPError("Official-source request limit reached; no further request was sent.")
        self._identity = identity
        self._requests += 1
        req = request.Request(canonical_url, headers={
            "User-Agent": f"Government-Watch/{__version__} (official bill acquisition)",
            "Accept": "text/html" if kind == "html" else "application/xml, text/xml",
            "Accept-Encoding": "identity",
        }, method="GET")
        try:
            with _open_request(req, self.timeout, trust_env=self.trust_env) as response:
                status = response.getcode()
                if status != 200:
                    raise ParliamentHTTPError("Official source returned a non-200 status; no source was accepted.")
                final_url = response.geturl()
                if (kind == "html" and _document_info(final_url)["url"] != canonical_url) or (
                    kind == "xml" and _xml_url(final_url, identity) != canonical_url
                ):
                    raise ParliamentHTTPError("The response URL changed; automatic redirects are disabled.")
                content_types = response.headers.get_all("Content-Type", [])
                if len(content_types) != 1:
                    raise ParliamentHTTPError("Exactly one Content-Type header is required.")
                content_type = content_types[0]
                media = Message()
                media["Content-Type"] = content_type
                permitted = {"text/html"} if kind == "html" else {"application/xml", "text/xml"}
                if media.get_content_type() not in permitted or media.get_content_charset() not in {None, "utf-8", "utf8"}:
                    raise ParliamentHTTPError("Official source returned an unsupported content type or encoding.")
                encodings = response.headers.get_all("Content-Encoding", [])
                if len(encodings) > 1 or (encodings and encodings[0].strip().casefold() != "identity"):
                    raise ParliamentHTTPError("Compressed source responses are not accepted.")
                lengths = response.headers.get_all("Content-Length", [])
                if len(lengths) > 1 or (lengths and not re.fullmatch(r"[0-9]{1,10}", lengths[0])):
                    raise ParliamentHTTPError("Content-Length is missing a valid unambiguous size.")
                if lengths and int(lengths[0]) > self.max_bytes:
                    raise ParliamentHTTPError("Official source exceeds the configured byte limit.")
                raw = response.read(self.max_bytes + 1)
                if lengths and len(raw) != int(lengths[0]):
                    raise ParliamentHTTPError("Response length differs from its declared size; no partial source was accepted.")
        except error.HTTPError as exc:
            code = exc.code if type(exc.code) is int else "error"
            raise ParliamentHTTPError(f"Official source request failed (HTTP {code}); redirects and retries are disabled.") from None
        except (error.URLError, OSError, TimeoutError, http.client.HTTPException):
            raise ParliamentHTTPError("Official source request failed or timed out; no automatic retry was made.") from None
        if len(raw) > self.max_bytes:
            raise ParliamentHTTPError("Official source exceeds the configured byte limit.")
        _source_text(raw, kind)
        if kind == "html":
            discovered = discover_document(raw, canonical_url)
            export = discovered["xml_url"]
            if export in self._exports and self._exports[export] != discovered["version"]:
                raise ParliamentHTTPError("One XML export is ambiguously assigned to different publication versions.")
            self._exports[export] = discovered["version"]
        return FetchResult(
            url=canonical_url, raw=raw, content_type=content_type,
            retrieved_at_utc=datetime.now(timezone.utc).isoformat(),
            sha256=hashlib.sha256(raw).hexdigest(), status=status,
        )
