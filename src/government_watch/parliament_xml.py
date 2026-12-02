"""Conservative extraction of observed Parliament of Canada bill XML.

No network requests are made here. Source identity and stage are checked against
the XML, not inferred from an export filename. Unknown vocabulary, layout, or
structural content fails closed instead of disappearing from the comparison.
"""

from __future__ import annotations

import hashlib
import re
from collections import Counter
from datetime import date
from typing import Any
from urllib.parse import urlsplit
from xml.etree.ElementTree import Element, TreeBuilder
from xml.parsers import expat

from .contracts import ContractError


METHOD = "parliament_bill_xml"
EXTRACTION_VERSION = "1.0"
MAX_BYTES = 2_000_000
MAX_DEPTH = 64
MAX_ELEMENTS = 50_000
MAX_TEXT_CHARS = 100_000
MAX_SOURCE_TEXT_CHARS = 2_000_000
XML_NS = "http://www.w3.org/XML/1998/namespace"
XML_LANG = "{" + XML_NS + "}lang"

# These page-slot/stage relationships were observed in the committed official
# fixtures. In particular, /second-reading is a publication slot: C-234's XML in
# that slot is a committee reprint at report stage, not its second-reading event.
STAGES = {
    "first-reading": ("first-reading-house", "First Reading"),
    "second-reading": ("report-house", "As amended by committee"),
    "third-reading": ("third-reading-house", "Third Reading"),
    "royal-assent": ("assented-to", "Royal Assent"),
}
REPORT_STAGE_TEXT_PREFIX = (
    "Reprinted as amended by the Standing Committee on Agriculture and Agri-Food "
    "as a working copy for the use of the House of Commons at Report Stage "
    "and as reported to the House on "
)
ENGLISH_MONTHS = (
    "", "January", "February", "March", "April", "May", "June", "July",
    "August", "September", "October", "November", "December",
)

# Parent-child pairs are deliberately limited to the observed XML vocabulary.
# Adding a table, schedule, new annotation, or other structure requires fixtures
# and an explicit rendering decision before it can be accepted.
CHILDREN = {
    "AmendedText": {"Section", "SectionPiece"},
    "AnnualStatuteId": {"AnnualStatuteNumber", "YYYY"},
    "AnnualStatuteNumber": set(),
    "Bill": {"Body", "Identification", "Introduction"},
    "BillHistory": {"Stages"},
    "BillNumber": set(),
    "BillRefNumber": set(),
    "BillSponsor": {"Emphasis"},
    "Body": {"Heading", "Section"},
    "Chapter": {"AnnualStatuteId", "ConsolidatedNumber"},
    "ConsolidatedNumber": set(),
    "DD": set(),
    "Date": {"DD", "MM", "YYYY"},
    "DefinedTermEn": set(),
    "DefinedTermFr": set(),
    "Definition": {"Text"},
    "DefinitionRef": set(),
    "Emphasis": set(),
    "Enacts": {"Provision"},
    "Heading": {"MarginalNote", "TitleText"},
    "HistoricalNote": set(),
    "Identification": {
        "BillHistory", "BillNumber", "BillRefNumber", "BillSponsor", "Chapter",
        "LongTitle", "Parliament", "RunningHead", "ShortTitle",
    },
    "Ins": set(),
    "Introduction": {"Enacts", "Preamble", "Recommendation", "Summary", "TableOfProvisions"},
    "Keep": set(),
    "Label": {"Emphasis"},
    "Language": set(),
    "LongTitle": set(),
    "MM": set(),
    "MarginalNote": {"HistoricalNote", "Language"},
    "Monarch": set(),
    "Number": set(),
    "PageBreak": set(),
    "Paragraph": {"Label", "Text"},
    "Parliament": {"Number", "RegnalYear", "Session", "Year-s"},
    "Preamble": {"Provision"},
    "Provision": {"MarginalNote", "Text"},
    "Recommendation": {"Provision", "TitleText"},
    "RegnalYear": {"Monarch", "Year-s"},
    "RunningHead": set(),
    "Section": {"AmendedText", "Definition", "Label", "MarginalNote", "Paragraph", "Subsection", "Text"},
    "SectionPiece": {"Definition", "Paragraph"},
    "Session": set(),
    "ShortTitle": set(),
    "StageText": set(),
    "Stages": {"Date", "StageText"},
    "Subsection": {"AmendedText", "Definition", "Label", "MarginalNote", "Paragraph", "Text"},
    "Summary": {"Provision", "TitleText"},
    "TableOfProvisions": {"Heading", "Label", "Text"},
    "Text": {
        "DefinedTermEn", "DefinedTermFr", "DefinitionRef", "Emphasis", "Ins",
        "Keep", "Language", "PageBreak", "XRefExternal", "XRefInternal",
    },
    "TitleText": set(),
    "XRefExternal": set(),
    "XRefInternal": set(),
    "YYYY": set(),
    "Year-s": set(),
}

ATTRIBUTES = {
    "Bill": {"bill-origin": {"commons"}, "bill-type": {"govt-public", "private-public"},
             XML_LANG: {"en"}, "date-time": None},
    "BillRefNumber": {"date-time": None},
    "Emphasis": {"style": {"bold", "italic", "smallcaps"}},
    "Heading": {"level": {"1"}, "change": {"ins"}},
    "Language": {XML_LANG: {"la"}},
    "Paragraph": {"change": {"ins"}},
    "Provision": {"format-ref": {"indent-0-0", "section"},
                  "language-align": {"no", "yes"}, "list-item": {"no"}},
    "Section": {"type": {"CIFnobold", "amending"}, "change": {"ins"}},
    "ShortTitle": {"status": {"official", "unofficial"}},
    "Stages": {"stage": {value[0] for value in STAGES.values()}},
    "Subsection": {"type": {"amending"}, "change": {"ins"}},
    "TableOfProvisions": {"label-column-width": {"2.5"}},
    "XRefExternal": {"reference-type": {"act"}},
}

TEXT_BEARING = {
    "AnnualStatuteNumber", "BillNumber", "BillRefNumber", "BillSponsor",
    "ConsolidatedNumber", "DD", "DefinedTermEn", "DefinedTermFr", "DefinitionRef",
    "Emphasis", "HistoricalNote", "Ins", "Keep", "Label", "Language", "LongTitle",
    "MM", "MarginalNote", "Monarch", "Number", "RunningHead", "Session",
    "ShortTitle", "StageText", "Text", "TitleText", "XRefExternal", "XRefInternal",
    "YYYY", "Year-s",
}
BLOCK_LEAVES = {
    "LongTitle": "long_title", "TitleText": "heading", "MarginalNote": "marginal_note",
    "Label": "label", "Text": "text",
}


def _fail(message: str) -> None:
    # Callers must never interpolate source strings into these public errors.
    raise ContractError("Official bill XML: " + message)


def _sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _expanded_name(name: str) -> str:
    return "{" + name if "}" in name else name


def _safe_tree(raw: bytes) -> tuple[Element, dict[str, int]]:
    if not isinstance(raw, bytes) or not raw or len(raw) > MAX_BYTES:
        _fail("empty, invalid, or oversized input")
    if b"\x00" in raw:
        _fail("NUL bytes and non-UTF-8 encodings are unsupported")
    try:
        raw.decode("utf-8-sig")
    except UnicodeError:
        _fail("input must be UTF-8")

    builder = TreeBuilder()
    parser = expat.ParserCreate(namespace_separator="}")
    depth = 0
    counts = {"elements": 0, "source_text_chars": 0, "comments_ignored": 0}

    def forbidden(*_args):
        _fail("DTD, custom entities, processing instructions, and external expansion are forbidden")

    def namespace(prefix, uri):
        if prefix != "xml" or uri != XML_NS:
            _fail("unsupported XML namespace")

    def declaration(version, encoding, standalone):
        if version != "1.0" or (encoding is not None and encoding.lower() != "utf-8"):
            _fail("only UTF-8 XML 1.0 is supported")

    def start(name, attrs):
        nonlocal depth
        depth += 1
        counts["elements"] += 1
        if depth > MAX_DEPTH or counts["elements"] > MAX_ELEMENTS or len(attrs) > 32:
            _fail("XML resource limit exceeded")
        builder.start(_expanded_name(name), {_expanded_name(k): v for k, v in attrs.items()})

    def end(name):
        nonlocal depth
        builder.end(_expanded_name(name))
        depth -= 1

    def data(value):
        counts["source_text_chars"] += len(value)
        if counts["source_text_chars"] > MAX_SOURCE_TEXT_CHARS:
            _fail("XML text resource limit exceeded")
        builder.data(value)

    def comment(_value):
        counts["comments_ignored"] += 1

    parser.XmlDeclHandler = declaration
    parser.StartNamespaceDeclHandler = namespace
    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.CharacterDataHandler = data
    parser.CommentHandler = comment
    parser.ProcessingInstructionHandler = forbidden
    parser.StartDoctypeDeclHandler = forbidden
    parser.EntityDeclHandler = forbidden
    parser.UnparsedEntityDeclHandler = forbidden
    parser.NotationDeclHandler = forbidden
    parser.ExternalEntityRefHandler = forbidden
    parser.SkippedEntityHandler = forbidden
    parser.SetParamEntityParsing(expat.XML_PARAM_ENTITY_PARSING_NEVER)
    try:
        parser.Parse(raw, True)
        return builder.close(), counts
    except ContractError:
        raise
    except (expat.ExpatError, ValueError, RecursionError):
        _fail("malformed or unsupported XML")


def _one(parent: Element, tag: str) -> Element:
    matches = [child for child in parent if child.tag == tag]
    if len(matches) != 1:
        _fail("required publication or structural field is missing or duplicated")
    return matches[0]


def _optional(parent: Element, tag: str) -> Element | None:
    matches = [child for child in parent if child.tag == tag]
    if len(matches) > 1:
        _fail("publication field is duplicated")
    return matches[0] if matches else None


def _text(node: Element) -> str:
    return "".join(node.itertext())


def _integer(node: Element) -> int:
    value = _text(node)
    if not re.fullmatch(r"[0-9]{1,6}", value):
        _fail("invalid numeric publication metadata")
    return int(value)


def _validate_stage_prose(stage: str, stage_text: str | None, published: date) -> None:
    """Accept only the observed report-stage prose form, including its date.

    Do not extract a reassuring display label from the stage attribute while
    ignoring contradictory free text. Other committees or publication-stage
    prose need official fixtures before their wording can be accepted.
    """
    if stage != "report-house":
        if stage_text is not None:
            _fail("unrecognized publication-stage prose")
        return
    printed_date = f"{ENGLISH_MONTHS[published.month]}\u00a0{published.day}, {published.year}"
    if stage_text != REPORT_STAGE_TEXT_PREFIX + printed_date:
        _fail("committee-reprint stage prose is unsupported or inconsistent with its date")


def _validate_structure(root: Element) -> None:
    if root.tag != "Bill" or [child.tag for child in root] != ["Identification", "Introduction", "Body"]:
        _fail("unsupported root or top-level structure")
    for node in root.iter():
        if node.tag not in CHILDREN:
            _fail("unsupported element; extraction stopped to avoid losing content")
        attributes = ATTRIBUTES.get(node.tag, {})
        for key, value in node.attrib.items():
            if key not in attributes:
                _fail("unsupported attribute; extraction stopped to avoid losing meaning")
            allowed = attributes[key]
            if allowed is not None and value not in allowed:
                _fail("unsupported attribute value or publication stage")
            if allowed is None and (len(value) > 100 or not re.fullmatch(
                r"[0-9]{4}-[0-9]{1,2}-[0-9]{1,2}(?: [0-9]{2}:[0-9]{2}:[0-9]{2})?", value
            )):
                _fail("unsupported metadata date-time format")
        if any(child.tag not in CHILDREN[node.tag] for child in node):
            _fail("unsupported parent-child structure; extraction stopped to avoid losing content")
        if node.tag not in TEXT_BEARING:
            if node.text and node.text.strip():
                _fail("unstructured text cannot be silently omitted")
            if any(child.tail and child.tail.strip() for child in node):
                _fail("unstructured text cannot be silently omitted")
        if node.tag == "PageBreak" and (node.text or len(node)):
            _fail("page-break markers must not contain content")
        if node.tag in {"Text", "TitleText", "MarginalNote", "LongTitle"} and not _text(node).strip():
            _fail("empty substantive text block")
        if node.tag in {"Section", "Subsection", "Paragraph"}:
            _one(node, "Label")
            if not _text(_one(node, "Label")).strip() or not any(n.tag == "Text" for n in node.iter()):
                _fail("empty or unlabelled provision")
        if node.tag in {"Definition", "Paragraph", "Provision"}:
            _one(node, "Text")
        if node.tag == "Heading":
            _one(node, "TitleText")
        if node.tag in {"AmendedText", "SectionPiece", "Preamble", "Enacts", "Summary", "Recommendation"} and not len(node):
            _fail("empty substantive container")
    introduction = _one(root, "Introduction")
    _one(introduction, "Enacts")
    for tag in CHILDREN["Introduction"]:
        _optional(introduction, tag)
    if not any(child.tag == "Section" for child in _one(root, "Body")):
        _fail("no substantive bill sections found")


def _validate_source_url(source_url: str, parliament: int, session: int, bill_number: str) -> None:
    if not isinstance(source_url, str):
        _fail("source URL does not identify the requested official English XML export")
    try:
        parsed = urlsplit(source_url)
        valid = (
            parsed.scheme == "https" and parsed.netloc == "www.parl.ca"
            and not parsed.query and not parsed.fragment
            and re.fullmatch(
                rf"/Content/Bills/{parliament}{session}/(?:Government|Private)/"
                rf"{re.escape(bill_number)}/{re.escape(bill_number)}_[1-9][0-9]*/"
                rf"{re.escape(bill_number)}_E\.xml", parsed.path
            )
        )
    except (TypeError, ValueError):
        valid = False
    if not valid:
        _fail("source URL does not identify the requested official English XML export")


def parse_bill_xml(
    raw: bytes, *, parliament: int, session: int, bill_number: str,
    language: str, source_url: str, expected_version: str,
) -> dict[str, Any]:
    """Parse an observed English House bill format or raise a sanitized error.

    Returned offsets are Python Unicode code points. Each segment preserves its
    logical XML text exactly; the canonical text joins segments with two LF
    characters and adds a final LF. XML's standard entity and line-ending
    processing occurs before those strings are recorded.
    """
    if language != "en":
        _fail("only observed English bill XML is supported")
    if not isinstance(expected_version, str) or expected_version not in STAGES:
        _fail("unsupported requested publication version")
    if (type(parliament) is not int or type(session) is not int
            or not 1 <= parliament <= 999 or not 1 <= session <= 99
            or not isinstance(bill_number, str) or not re.fullmatch(r"C-[1-9][0-9]{0,4}", bill_number)):
        _fail("invalid requested bill identity")
    _validate_source_url(source_url, parliament, session, bill_number)
    root, parse_counts = _safe_tree(raw)
    _validate_structure(root)
    if root.attrib.get(XML_LANG) != language or root.attrib.get("bill-origin") != "commons":
        _fail("document language or chamber does not match the supported request")
    if root.attrib.get("bill-type") not in {"private-public", "govt-public"}:
        _fail("unsupported bill type")

    identity = _one(root, "Identification")
    for tag in CHILDREN["Identification"]:
        _optional(identity, tag)
    parliament_node = _one(identity, "Parliament")
    if (_text(_one(identity, "BillNumber")) != bill_number
            or _integer(_one(parliament_node, "Number")) != parliament
            or _integer(_one(parliament_node, "Session")) != session):
        _fail("XML identity does not match the requested bill and session")
    title = _text(_one(identity, "LongTitle"))
    short_title_node = _optional(identity, "ShortTitle")
    short_title = _text(short_title_node) if short_title_node is not None else None
    history = _one(identity, "BillHistory")
    stage_node = _one(history, "Stages")
    expected_stage, version_label = STAGES[expected_version]
    if stage_node.attrib.get("stage") != expected_stage:
        _fail("XML publication stage does not match the requested version")
    stage_text_node = _optional(stage_node, "StageText")
    stage_text = _text(stage_text_node) if stage_text_node is not None else None
    if expected_stage == "report-house" and not stage_text:
        _fail("committee reprint is missing its publication-stage text")
    date_node = _one(stage_node, "Date")
    try:
        published = date(*[_integer(_one(date_node, tag)) for tag in ("YYYY", "MM", "DD")])
    except ValueError:
        _fail("invalid publication date")
    _validate_stage_prose(expected_stage, stage_text, published)
    chapter_node = _optional(identity, "Chapter")
    chapter = None
    if expected_stage == "assented-to":
        if chapter_node is None:
            _fail("assent publication is missing chapter metadata")
        statute = _one(chapter_node, "AnnualStatuteId")
        chapter = {"year": _integer(_one(statute, "YYYY")),
                   "number": _integer(_one(statute, "AnnualStatuteNumber"))}
        if chapter["year"] != published.year or chapter["number"] < 1:
            _fail("assent chapter metadata is inconsistent")
    elif chapter_node is not None:
        _fail("unexpected chapter metadata on a pre-assent version")

    # Paths index same-named siblings and remain unambiguous even where statutory
    # section labels repeat inside an amendment to a different Act.
    paths: dict[int, str] = {}

    def record_paths(node: Element, path: str) -> None:
        paths[id(node)] = path
        positions: Counter[str] = Counter()
        for child in node:
            positions[child.tag] += 1
            record_paths(child, f"{path}/{child.tag}[{positions[child.tag]}]")

    record_paths(root, "/Bill")
    segments: list[dict[str, Any]] = []
    offset = 0

    def append(node: Element) -> None:
        nonlocal offset
        value = _text(node)
        if not value:
            _fail("empty rendered block")
        if segments:
            offset += 2
        if offset + len(value) + 1 > MAX_TEXT_CHARS:
            _fail("canonical text exceeds the supported comparison size")
        segments.append({"path": paths[id(node)], "kind": BLOCK_LEAVES[node.tag],
                         "start": offset, "end": offset + len(value), "text": value})
        offset += len(value)

    def render(node: Element) -> None:
        if node.tag in BLOCK_LEAVES:
            append(node)
            return
        for child in node:
            render(child)

    render(_one(identity, "LongTitle"))
    included = ["Identification/LongTitle"]
    omitted = [
        {"path": paths[id(child)], "reason": "publication metadata, represented separately from substantive text",
         "element_count": sum(1 for _ in child.iter())}
        for child in identity if child.tag != "LongTitle"
    ]
    introduction = _one(root, "Introduction")
    for child in introduction:
        if child.tag == "TableOfProvisions":
            omitted.append({"path": paths[id(child)],
                            "reason": "table of provisions is a navigational outline; operative provisions are retained from Body",
                            "element_count": sum(1 for _ in child.iter())})
        else:
            included.append("Introduction/" + child.tag)
            render(child)
    body = _one(root, "Body")
    included.append("Body")
    render(body)
    text = "\n\n".join(segment["text"] for segment in segments) + "\n"
    if len(text) > MAX_TEXT_CHARS:
        _fail("canonical text exceeds the supported comparison size")
    body_tags = Counter(node.tag for node in body.iter())
    counts = {
        **parse_counts, "segments": len(segments), "sections": body_tags["Section"],
        "definitions": body_tags["Definition"], "preambles": sum(c.tag == "Preamble" for c in introduction),
        "schedules": 0, "page_breaks": sum(n.tag == "PageBreak" for n in root.iter()),
        "canonical_text_chars": len(text),
    }
    return {
        "document": {
            "parliament": parliament, "session": session, "bill_number": bill_number,
            "language": language, "version_label": version_label,
            "published_at": published.isoformat(), "source_url": source_url,
            "text": text, "completeness": "complete",
        },
        "extraction": {
            "method": METHOD, "version": EXTRACTION_VERSION, "title": title,
            "short_title": short_title, "publication_slot": expected_version,
            "stage": expected_stage, "stage_text": stage_text, "chapter": chapter,
            "source_sha256": _sha256(raw), "text_sha256": _sha256(text.encode("utf-8")),
            "scope": "full_bill", "included_sections": included, "omitted_sections": omitted,
            "counts": counts,
            "limits": {"max_bytes": MAX_BYTES, "max_depth": MAX_DEPTH,
                       "max_elements": MAX_ELEMENTS, "max_text_chars": MAX_TEXT_CHARS,
                       "max_source_text_chars": MAX_SOURCE_TEXT_CHARS},
            "text_convention": "Logical XML text; inline adjacency preserved; block segments joined by two LF characters plus one final LF.",
            "limitations": [
                "Only the documented observed English House bill XML vocabulary is supported.",
                "Unsupported schedules, tables, images, formula markup, deletion markup, and other structures fail closed.",
                "Publication metadata and the navigational table of provisions are excluded from the canonical substantive text and listed explicitly.",
                "XML line-ending and entity decoding applies; structural indentation, comments, and empty page-break markers are not substantive text.",
                "The parser checks supplied bytes and metadata consistency; it does not fetch or authenticate a live source.",
                "An assent-stage publication does not by itself determine current consolidated law or commencement of every provision.",
            ],
        },
        "segments": segments,
    }
