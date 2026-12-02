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
from dataclasses import dataclass, field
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


@dataclass(eq=False)
class _TitleNode:
    tag: str
    attrs: dict[str, str]
    parent: Any
    path: str
    order: int
    content: list[Any] = field(default_factory=list)
    child_counts: dict[str, int] = field(default_factory=dict)

    @property
    def children(self):
        return [item for item in self.content if isinstance(item, _TitleNode)]


class _PublicationTitleParser(HTMLParser):
    """Bounded lexical HTML tree for the two observed publication title layouts.

    This is deliberately stricter than browser error recovery. It neither runs
    page scripts nor interprets CSS. Selected title paths must use the bounded
    static markup below; malformed nesting cannot manufacture a title scope.
    """

    VOID = frozenset({"area", "base", "br", "col", "embed", "hr", "img", "input",
                      "link", "meta", "param", "source", "track", "wbr"})

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = _TitleNode("document", {}, None, "", -1)
        self.stack = [self.root]
        self.nodes: list[_TitleNode] = []

    def handle_starttag(self, tag, attrs):
        if len(self.nodes) >= 200_000 or len(self.stack) > 64 or len(attrs) > 64:
            raise ParliamentHTTPError("HTML publication title resource limit exceeded.")
        values = {}
        for key, value in attrs:
            if key in values:
                raise ParliamentHTTPError("Duplicate attributes make publication title context ambiguous.")
            values[key] = value or ""
        parent = self.stack[-1]
        parent.child_counts[tag] = parent.child_counts.get(tag, 0) + 1
        node = _TitleNode(tag, values, parent,
                          f"{parent.path}/{tag}[{parent.child_counts[tag]}]", len(self.nodes))
        parent.content.append(node)
        self.nodes.append(node)
        if tag not in self.VOID:
            self.stack.append(node)

    def handle_endtag(self, tag):
        if tag in self.VOID or len(self.stack) == 1 or self.stack[-1].tag != tag:
            raise ParliamentHTTPError("Unbalanced HTML publication markup is unsupported.")
        self.stack.pop()

    def handle_startendtag(self, tag, attrs):
        if tag not in self.VOID:
            raise ParliamentHTTPError("Self-closing non-void HTML elements are unsupported.")
        self.handle_starttag(tag, attrs)

    def handle_data(self, data):
        self.stack[-1].content.append(data)

    def close(self):
        super().close()
        if len(self.stack) != 1:
            raise ParliamentHTTPError("Unclosed HTML publication markup is unsupported.")


def _title_require(condition: bool, message: str) -> None:
    if not condition:
        raise ParliamentHTTPError(message)


def _publication_title_key(value: str) -> str:
    """Only observed metadata typography: whitespace and right apostrophe.

    Original HTML/XML title strings remain unchanged in the evidence. Do not
    apply Unicode compatibility, case, other punctuation or fuzzy matching.
    """
    return _space(value).replace("\u2019", "'")


def _style_properties(value: str) -> dict[str, str]:
    _title_require(len(value) <= 2000 and not re.search(r"[\\{}@]|/\*|\*/", value),
                   "Unsupported CSS in publication title context.")
    output = {}
    for part in value.split(";"):
        if not part.strip():
            continue
        match = re.fullmatch(r"\s*([A-Za-z-]+)\s*:\s*(.*?)\s*", part)
        _title_require(match is not None and bool(match[2]), "Malformed title-context style.")
        key, item = match[1].lower(), _space(match[2]).lower()
        _title_require(key not in output or output[key] == item,
                       "Conflicting title-context style declarations.")
        output[key] = item
    return output


def _safe_title_node(node: _TitleNode) -> None:
    attrs = node.attrs
    allowed_attributes = {"id", "class", "lang", "xml:lang", "style", "ext:n", "ext:source",
                          "xmlns:ext", "xmlns:mathml", "width", "valign", "tabindex",
                          "heading-merge-host", "heading-merge-target"}
    _title_require(set(attrs) <= allowed_attributes,
                   "Unsupported attributes in publication title context.")
    namespaces = {"xmlns:ext": "urn:com:bfc:xslfo:extension",
                  "xmlns:mathml": "http://www.w3.org/1998/Math/MathML"}
    _title_require(all(key not in attrs or attrs[key] == value for key, value in namespaces.items()),
                   "Unsupported namespace in publication title context.")
    _title_require("id" not in attrs or attrs["id"] in
                   {"publicationContent", "flow-content", "bill-content-target"},
                   "Unsupported identifier in publication title context.")
    _title_require(not any(key.startswith("on") for key in attrs)
                   and not {"hidden", "inert", "aria-hidden", "contenteditable", "dir"}.intersection(attrs),
                   "Hidden or active publication title context is unsupported.")
    for key in ("lang", "xml:lang"):
        _title_require(key not in attrs or attrs[key].lower() in {"en", "en-ca"},
                       "Publication title context is not unambiguously English.")
    if "ext:n" in attrs and attrs["ext:n"]:
        _title_require(attrs["ext:n"].startswith("en-"),
                       "Publication title source markers use an unsupported language.")
    allowed_classes = {
        "body-wrapper", "site-code-parl", "publication", "container", "row", "col-md-12",
        "page-content", "publication-outline", "col-xs-12", "publication-container-box",
        "publication-container", "single-page", "col-md-7", "col-lg-8", "table-cell",
        "publication-container-content", "LongTitleMainHeading", "justified-para",
    }
    _title_require(set(attrs.get("class", "").split()) <= allowed_classes,
                   "Unsupported classes in publication title context.")
    styles = _style_properties(attrs.get("style", ""))
    fixed = {
        "position": {"relative"}, "text-align": {"center", "justify"},
        "font-family": {"verdana, helvetica, sans-serif"},
        "font-weight": {"normal", "bold"}, "text-transform": {"none"},
        "font-style": {"normal", "italic"}, "color": {"#333"}, "width": {"100%"},
        "font-size": {"0.75rem", "0.80rem", "0.95rem", "0.96rem", "1.16rem", "1.66rem", "1.7rem"},
        "line-height": {"1.42857143"},
    }
    spacing = {"margin", "margin-top", "margin-bottom", "margin-left", "margin-right",
               "padding-top", "padding-bottom", "letter-spacing", "border-spacing"}
    for key, value in styles.items():
        if key in fixed:
            _title_require(value in fixed[key], "Unsupported publication title style value.")
        else:
            match = re.fullmatch(r"([0-9]+(?:\.[0-9]+)?)(?:pt|pc|mm)", value)
            _title_require(key in spacing and match is not None and float(match[1]) <= 100,
                           "Unsupported or concealing publication title style.")


def _title_ancestry(node: _TitleNode) -> list[_TitleNode]:
    path = []
    while node.parent is not None:
        path.append(node)
        node = node.parent
    return list(reversed(path))


def _title_inline_text(node: _TitleNode, *, exclude: _TitleNode | None = None) -> str:
    _safe_title_node(node)
    parts = []
    for item in node.content:
        if isinstance(item, str):
            parts.append(item)
        elif item is not exclude:
            _title_require(item.tag == "span", "Unsupported inline publication title markup.")
            parts.append(_title_inline_text(item))
    text = "".join(parts)
    _title_require(len(text) <= 4000, "Publication title exceeds its text limit.")
    return text


def _single_title_cell(row: _TitleNode) -> _TitleNode:
    _title_require(row.tag == "tr" and len(row.children) == 1 and row.children[0].tag == "td"
                   and all(not item.strip() for item in row.content if isinstance(item, str)),
                   "Unsupported publication title table row.")
    cell = row.children[0]
    _title_require(cell.attrs.get("lang", "").lower() in {"en", "en-ca"},
                   "Publication title cell lacks explicit English context.")
    _title_require(all(not item.strip() for item in cell.content if isinstance(item, str)),
                   "Unattributed text in publication title cell.")
    return cell


def _title_table(cell: _TitleNode, expected_row: int) -> tuple[_TitleNode, list[_TitleNode]]:
    row, tbody = cell.parent, cell.parent.parent
    _title_require(row is not None and tbody is not None and tbody.tag == "tbody"
                   and tbody.parent is not None and tbody.parent.tag == "table",
                   "Publication title is outside the supported table structure.")
    table = tbody.parent
    rows = tbody.children
    _title_require(all(item.tag == "tr" for item in rows) and len(rows) > expected_row
                   and rows[expected_row] is row and _single_title_cell(row) is cell,
                   "Publication title occurs in an unsupported table position.")
    _title_require([item.tag for item in table.children] == ["colgroup", "tbody"],
                   "Publication title table structure is ambiguous.")
    return table, rows


def _publication_titles(html: str, info: dict[str, Any], header: dict[str, str]) -> dict[str, Any]:
    _title_require(info["language"] == "en", "Publication title profile 1.2 supports English only.")
    parser = _PublicationTitleParser()
    parser.feed(html)
    parser.close()
    nodes = parser.nodes

    def one(predicate, message):
        matches = [node for node in nodes if predicate(node)]
        _title_require(len(matches) == 1, message)
        return matches[0]

    flow = one(lambda node: node.attrs.get("id") == "flow-content",
               "Exactly one publication content region is required.")
    content = one(lambda node: node.attrs.get("id") == "publicationContent",
                  "Exactly one publication container is required.")
    main = one(lambda node: node.tag == "main" and "publication" in node.attrs.get("class", "").split(),
               "Exactly one publication main region is required.")
    wrapper = one(lambda node: "xmlns:ext" in node.attrs,
                  "Exactly one publication extension namespace wrapper is required.")
    heading = one(lambda node: node.attrs.get("id", "").lower() == "tableofcontent",
                  "Exactly one publication header is required.")
    _title_require(flow.tag == content.tag == wrapper.tag == heading.tag == "div"
                   and "publication-container-content" in flow.attrs.get("class", "").split()
                   and wrapper.parent is flow and heading.parent is wrapper and heading.attrs == header
                   and wrapper.attrs["xmlns:ext"] == "urn:com:bfc:xslfo:extension"
                   and content in _title_ancestry(flow) and main in _title_ancestry(content),
                   "Publication titles lack the checked document context.")
    modern = [node for node in nodes if "longtitle" in node.attrs.get("ext:n", "").lower()]
    legacy: dict[str, list[_TitleNode]] = {"cover": [], "body": []}
    for node in nodes:
        if node.tag != "div" or node.attrs.get("ext:n") != "" or node.attrs.get("lang", "").lower() != "en-ca":
            continue
        try:
            style = _style_properties(node.attrs.get("style", ""))
        except ParliamentHTTPError:
            continue
        if all(style.get(key) == value for key, value in
               {"text-align": "center", "font-size": "0.95rem", "margin-top": "2pc"}.items()):
            legacy["cover"].append(node)
        if all(style.get(key) == value for key, value in
               {"text-align": "justify", "font-size": "0.80rem", "margin-top": "1pc"}.items()):
            legacy["body"].append(node)
    if modern:
        _title_require(not any(legacy.values()) and len(modern) == 2,
                       "Mixed or incomplete publication title layouts are ambiguous.")
        by_marker = {node.attrs["ext:n"]: node for node in modern}
        _title_require(set(by_marker) == {"en-LongTitle-cover-mem", "en-LongTitle-body"},
                       "Publication title markers are missing, duplicated or unsupported.")
        cover, body = by_marker["en-LongTitle-cover-mem"], by_marker["en-LongTitle-body"]
        _title_require(cover.tag == "div" and body.tag == "p"
                       and "LongTitleMainHeading" in cover.attrs.get("class", "").split(),
                       "Unsupported publication title elements.")
        label_node = cover.parent
        _title_require(label_node.tag == "div" and label_node.attrs.get("id") == "bill-content-target"
                       and label_node.attrs.get("ext:source") == "BillNumber"
                       and label_node.parent.tag == "h1" and label_node.parent.children == [label_node],
                       "Cover title is outside its publication label.")
        cell = label_node.parent.parent
        _title_require(cell.tag == "td" and cell.children == [label_node.parent],
                       "Cover title cell is ambiguous.")
        cover_table, _ = _title_table(cell, 2)
        cover_label = _space(_title_inline_text(label_node, exclude=cover))
        layout = "named_long_titles"
    else:
        _title_require(all(len(items) == 1 for items in legacy.values()),
                       "Complete unambiguous publication cover and body titles are required.")
        cover, body = legacy["cover"][0], legacy["body"][0]
        _title_require(cover.parent.tag == "td" and cover.parent.children == [cover],
                       "Legacy cover title cell is ambiguous.")
        cover_table, rows = _title_table(cover.parent, 3)
        cell = _single_title_cell(rows[2])
        _title_require(len(cell.children) == 1 and cell.children[0].tag == "div",
                       "Legacy cover publication label is missing.")
        label_node = cell.children[0]
        cover_label = _space(_title_inline_text(label_node))
        layout = "legacy_title_tables"
    _title_require(body.parent.tag == "td" and body.parent.children == [body],
                   "Publication body title cell is ambiguous.")
    body_table, rows = _title_table(body.parent, 3)
    label_cell = _single_title_cell(rows[2])
    _title_require(len(label_cell.children) == 1 and label_cell.children[0].tag in {"div", "p"},
                   "Publication body label is missing or ambiguous.")
    body_label_node = label_cell.children[0]
    body_label = _space(_title_inline_text(body_label_node))
    _title_require(cover_table is not body_table and cover.order < body.order and cover_label == body_label,
                   "Publication cover and body labels disagree or are reordered.")
    if info["version"] == "royal-assent":
        _title_require(re.fullmatch(r"CHAPTER [1-9][0-9]{0,4}", cover_label) is not None,
                       "Assent publication chapter label is unsupported.")
    else:
        _title_require(cover_label == f"BILL {info['bill_number']}",
                       "Publication title labels identify a different bill.")
    allowed_tags = {"html", "body", "main", "div", "section", "table", "tbody", "tr", "td", "h1", "p", "span"}
    for node in (cover, body, label_node, body_label_node):
        ancestors = _title_ancestry(node)
        _title_require(wrapper in ancestors and [ancestor.tag for ancestor in ancestors[:2]] == ["html", "body"],
                       "Publication title lies outside the checked English document.")
        for ancestor in ancestors:
            _title_require(ancestor.tag in allowed_tags, "Unsupported ancestor of a publication title.")
            _safe_title_node(ancestor)
    cover_text, body_text = _title_inline_text(cover), _title_inline_text(body)
    title = _space(cover_text)
    _title_require(bool(title) and _publication_title_key(title) == _publication_title_key(body_text),
                   "Publication cover and body titles disagree.")
    return {
        "layout": layout, "title": title, "publication_label": cover_label,
        "comparison_convention": "Whitespace collapse and U+2019 to ASCII apostrophe only; source strings retained.",
        "cover": {"path": cover.path, "selector": cover.attrs.get("ext:n") or "legacy-cover-title",
                  "text": cover_text, "label_path": label_node.path},
        "body": {"path": body.path, "selector": body.attrs.get("ext:n") or "legacy-body-title",
                 "text": body_text, "label_path": body_label_node.path},
    }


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


def discover_document(html_bytes: bytes, requested_url: str, *, discovery_profile: str = "1.0") -> dict[str, Any]:
    """Discover explicitly labelled exports and versions; do not guess URLs."""
    if not isinstance(discovery_profile, str) or discovery_profile not in {"1.0", "1.2"}:
        raise ParliamentHTTPError("Unsupported HTML discovery profile.")
    info = _document_info(requested_url)
    identity = _identity(info)
    parser = _DiscoveryParser()
    try:
        html = _source_text(html_bytes, "html")
        parser.feed(html)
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
    output = {
        **info, "xml_url": exports[0], "versions": versions,
        "version_label": stage, "version_tab_label": tab_label,
        "stage_label_en": stage_en, "stage_label_fr": header.get("ext:stage-fr"),
        "published_at": _publication_date(header.get("ext:stage-date-en")),
        "title": title, "page_title": page_title, "document_id": document_id,
        "institution": metadata.get("institution"),
    }
    if discovery_profile == "1.2":
        try:
            titles = _publication_titles(html, info, header)
        except ParliamentHTTPError:
            raise
        except (ValueError, AssertionError, RecursionError, AttributeError, IndexError):
            raise ParliamentHTTPError("The publication title structure could not be safely read.") from None
        output.update(discovery_profile="1.2", display_title=title,
                      publication_title=titles["title"], publication_title_evidence=titles)
    return output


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
