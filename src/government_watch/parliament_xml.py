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
EXTRACTION_VERSION = "1.3"
SUPPORTED_EXTRACTION_VERSIONS = frozenset({"1.0", "1.1", "1.2", "1.3"})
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

# Version 1.0 remains an immutable extraction profile for retained bundles.
# The later profile adds only structures observed in the development sources;
# it does not treat arbitrary XML as interchangeable text containers.
CHILDREN_1_1 = {name: set(children) for name, children in CHILDREN.items()}
CHILDREN_1_1["AmendedText"].update({"Heading", "Subsection"})
CHILDREN_1_1["Paragraph"].add("Subparagraph")
CHILDREN_1_1["Subparagraph"] = {"Label", "Text"}
CHILDREN_1_1["MarginalNote"].add("DefinitionRef")
ATTRIBUTES_1_1 = {
    name: {key: None if values is None else set(values) for key, values in attrs.items()}
    for name, attrs in ATTRIBUTES.items()
}
ATTRIBUTES_1_1["Keep"] = {"svc": {"1"}}
ATTRIBUTES_1_1["Definition"] = {"change": {"ins"}}
ATTRIBUTES_1_1["Heading"]["level"].add("3")
ATTRIBUTES_1_1["Section"]["type"].add("transitional")

# Preserve the historical dictionaries. These additions are backed by the
# retained C-226/C-228/C-295 development sources; new block forms also require
# the ordering and continuation-association checks below.
CHILDREN_1_2 = {name: set(children) for name, children in CHILDREN_1_1.items()}
CHILDREN_1_2["MarginalNote"].add("Emphasis")
CHILDREN_1_2["SectionPiece"].update({"Clause", "Subparagraph", "ContinuedDefinition"})
CHILDREN_1_2["Clause"] = {"Label", "Text"}
CHILDREN_1_2["ContinuedDefinition"] = {"Text"}
CHILDREN_1_2["Definition"].add("Paragraph")
CHILDREN_1_2["XRefExternal"].add("Keep")
CHILDREN_1_2["Label"].add("Ins")
CHILDREN_1_2["Keep"].add("Ins")
ATTRIBUTES_1_2 = {
    name: {key: None if values is None else set(values) for key, values in attrs.items()}
    for name, attrs in ATTRIBUTES_1_1.items()
}
ATTRIBUTES_1_2["Provision"]["pointsize"] = {"10"}
ATTRIBUTES_1_2["AmendedText"] = {"change": {"ins"}}
ATTRIBUTES_1_2["ContinuedDefinition"] = {"change": {"ins"}}
ATTRIBUTES_1_2["Heading"]["type"] = {"transitional"}

# The C-241/C-291/C-320 retained failures motivate these independently versioned
# additions. The former profiles' vocabulary and output remain unchanged.
CHILDREN_1_3 = {name: set(children) for name, children in CHILDREN_1_2.items()}
CHILDREN_1_3["Paragraph"].update({"MarginalNote", "AmendedText"})
CHILDREN_1_3["MarginalNote"].add("DefinedTermEn")
CHILDREN_1_3["DefinedTermEn"].add("Ins")
CHILDREN_1_3["DefinitionRef"].add("Ins")
ATTRIBUTES_1_3 = {
    name: {key: None if values is None else set(values) for key, values in attrs.items()}
    for name, attrs in ATTRIBUTES_1_2.items()
}
ATTRIBUTES_1_3["XRefExternal"]["reference-type"].add("standard")

EMBEDDED_ENACTING_FORMULAS = frozenset({
    "Now, therefore, Her Majesty, by and with the advice and consent of the Senate "
    "and House of Commons of Canada, enacts as follows:",
    "Now, therefore, His Majesty, by and with the advice and consent of the Senate "
    "and House of Commons of Canada, enacts as follows:",
})
STRUCTURE_MARKER_PREFIX = "[[Government Watch XML:"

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


def _empty_preamble_markers(root: Element) -> set[int]:
    """Recognize an observed heading-only preamble provision, not empty content.

    The exact empty Text carries no characters. Its adjacent marginal heading
    and following populated preamble remain rendered. No empty operative Text,
    whitespace-only block, or nested content is authorized by this exception.
    """
    introduction = _one(root, "Introduction")
    preamble = _optional(introduction, "Preamble")
    if preamble is None or len(preamble) < 2:
        return set()
    first = preamble[0]
    if first.tag != "Provision" or first.attrib or [n.tag for n in first] != ["MarginalNote", "Text"]:
        return set()
    note, text = first
    if (note.attrib or len(note) or _text(note) != "Preamble"
            or text.attrib or len(text) or text.text not in (None, "")):
        return set()
    # A formula alone is not the substantive preamble that the marker heads.
    following = [n.find("Text") for n in list(preamble)[1:]]
    if not any(n is not None and _text(n).strip()
               and _text(n) not in EMBEDDED_ENACTING_FORMULAS for n in following):
        return set()
    return {id(text)}


def _validate_enacting_layout(introduction: Element, extraction_version: str) -> None:
    enacts = _optional(introduction, "Enacts")
    if extraction_version == "1.0" or enacts is not None:
        _one(introduction, "Enacts")
        return
    preamble = _optional(introduction, "Preamble")
    if preamble is None or len(preamble) < 2:
        _fail("enacting formula is missing from the supported introduction layout")
    final = preamble[-1]
    if (final.tag != "Provision" or [child.tag for child in final] != ["Text"]
            or _text(final[0]) not in EMBEDDED_ENACTING_FORMULAS):
        _fail("enacting formula is missing from the supported introduction layout")
    earlier = [n.find("Text") for n in list(preamble)[:-1]]
    if not any(n is not None and _text(n).strip()
               and _text(n) not in EMBEDDED_ENACTING_FORMULAS for n in earlier):
        _fail("embedded enacting formula requires a populated preceding preamble")


def _continued_definition_targets(root: Element) -> dict[int, Element]:
    """Bind only the observed split bilingual definition layout.

    A continuation follows its structured Definition immediately. The initial
    block names one English term and has paragraphs; the continuation supplies
    its French term. A completed definition, orphan/repeated continuation or
    duplicate English term cannot be treated as a safe association.
    """
    targets: dict[int, Element] = {}
    for piece in root.iter("SectionPiece"):
        # Index the fragment once. Rescanning all sibling definitions for every
        # continuation permits quadratic work before the canonical-size gate.
        term_counts = Counter(
            " ".join(_text(term).split()).casefold()
            for sibling in piece if sibling.tag == "Definition"
            for term in sibling.iter("DefinedTermEn")
        )
        for position, node in enumerate(piece):
            if node.tag != "ContinuedDefinition":
                continue
            if position == 0 or piece[position - 1].tag != "Definition":
                _fail("continued definition must immediately follow its definition")
            target = piece[position - 1]
            head = _one(target, "Text")
            continuation = _one(node, "Text")
            english = list(head.iter("DefinedTermEn"))
            french = list(continuation.iter("DefinedTermFr"))
            if (len(english) != 1 or english[0] not in list(head)
                    or not _text(english[0]).strip()
                    or not any(child.tag == "Paragraph" for child in target)
                    or len(list(target.iter("DefinedTermEn"))) != 1
                    or any(True for _ in target.iter("DefinedTermFr"))
                    or len(french) != 1 or french[0] not in list(continuation)
                    or not _text(french[0]).strip()
                    or any(True for _ in continuation.iter("DefinedTermEn"))
                    or node.attrib.get("change") != target.attrib.get("change")):
                _fail("unsupported or ambiguous continued-definition association")
            term = " ".join(_text(english[0]).split()).casefold()
            if term_counts[term] != 1:
                _fail("continued definition has an ambiguous defined term")
            targets[id(node)] = target
    return targets


def _validate_structure(root: Element, extraction_version: str) -> tuple[set[int], dict[int, Element]]:
    if root.tag != "Bill" or [child.tag for child in root] != ["Identification", "Introduction", "Body"]:
        _fail("unsupported root or top-level structure")
    children = {"1.0": CHILDREN, "1.1": CHILDREN_1_1, "1.2": CHILDREN_1_2,
                "1.3": CHILDREN_1_3}[extraction_version]
    allowed_attributes = {"1.0": ATTRIBUTES, "1.1": ATTRIBUTES_1_1,
                          "1.2": ATTRIBUTES_1_2, "1.3": ATTRIBUTES_1_3}[extraction_version]
    empty_markers = set() if extraction_version == "1.0" else _empty_preamble_markers(root)
    parents = {id(child): node for node in root.iter() for child in node}
    for node in root.iter():
        if node.tag not in children:
            _fail("unsupported element; extraction stopped to avoid losing content")
        attributes = allowed_attributes.get(node.tag, {})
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
        if any(child.tag not in children[node.tag] for child in node):
            _fail("unsupported parent-child structure; extraction stopped to avoid losing content")
        if extraction_version in {"1.1", "1.2", "1.3"}:
            if node.tag == "Heading" and "level" not in node.attrib:
                _fail("heading level is required by this extraction profile")
            if node.tag in BLOCK_LEAVES and STRUCTURE_MARKER_PREFIX in _text(node):
                _fail("source text collides with reserved structural context markers")
            if node.tag in {"Paragraph", "Subparagraph"}:
                tags = [child.tag for child in node]
                if extraction_version == "1.3" and node.tag == "Paragraph":
                    # A marginal note heads this paragraph, never a later child.
                    # The replacement is confined to one trailing amendment
                    # container; do not mix it with sibling subparagraphs.
                    if tags[:1] == ["MarginalNote"]:
                        tags = tags[1:]
                    suffix = tags[2:]
                    valid_suffix = (all(tag == "Subparagraph" for tag in suffix)
                                    or suffix == ["AmendedText"])
                    if tags[:2] != ["Label", "Text"] or not valid_suffix:
                        _fail("unsupported paragraph marginal note, label, text, or amendment order")
                elif tags[:2] != ["Label", "Text"] or any(tag != "Subparagraph" for tag in tags[2:]):
                    _fail("unsupported paragraph label, text, or subparagraph order")
        if extraction_version in {"1.2", "1.3"}:
            tags = [child.tag for child in node]
            if node.tag == "Clause" and tags != ["Label", "Text"]:
                _fail("unsupported clause label or text order")
            if node.tag == "Definition" and (tags[:1] != ["Text"] or any(tag != "Paragraph" for tag in tags[1:])):
                _fail("unsupported definition text or paragraph order")
            if node.tag == "ContinuedDefinition" and tags != ["Text"]:
                _fail("unsupported continued-definition text order")
            if node.tag == "SectionPiece" and tags:
                family = {"Definition", "ContinuedDefinition"} if tags[0] == "Definition" else {tags[0]}
                if tags[0] not in {"Definition", "Paragraph", "Subparagraph", "Clause"} or any(tag not in family for tag in tags):
                    _fail("unsupported mixed or misordered amendment-fragment blocks")
            if (node.tag == "Provision" and "pointsize" in node.attrib
                    and parents[id(node)].tag != "Preamble"):
                _fail("unsupported presentation attribute in this parent structure")
            if (node.tag == "Heading" and "type" in node.attrib
                    and (parents[id(node)].tag != "Body" or node.attrib.get("level") != "1")):
                _fail("unsupported transitional heading in this parent structure")
        if extraction_version == "1.3":
            if node.tag in {"DefinedTermEn", "DefinitionRef", "Ins", "XRefExternal"} and not _text(node).strip():
                _fail("empty term, insertion, or external-reference annotation")
            if node.tag == "XRefExternal" and "reference-type" not in node.attrib:
                _fail("external-reference type is required by this extraction profile")
        if (node.tag == "Heading" and node.attrib.get("level") == "3"
                and parents[id(node)].tag != "AmendedText"):
            _fail("unsupported heading level in this parent structure")
        if node.tag not in TEXT_BEARING:
            if node.text and node.text.strip():
                _fail("unstructured text cannot be silently omitted")
            if any(child.tail and child.tail.strip() for child in node):
                _fail("unstructured text cannot be silently omitted")
        if node.tag == "PageBreak" and (node.text or len(node)):
            _fail("page-break markers must not contain content")
        if (node.tag in {"Text", "TitleText", "MarginalNote", "LongTitle"}
                and not _text(node).strip() and id(node) not in empty_markers):
            _fail("empty substantive text block")
        if node.tag in {"Section", "Subsection", "Paragraph", "Subparagraph", "Clause"}:
            _one(node, "Label")
            if not _text(_one(node, "Label")).strip() or not any(n.tag == "Text" for n in node.iter()):
                _fail("empty or unlabelled provision")
        if node.tag in {"Definition", "ContinuedDefinition", "Paragraph", "Subparagraph", "Clause", "Provision"}:
            _one(node, "Text")
        if node.tag == "Heading":
            _one(node, "TitleText")
        if node.tag in {"AmendedText", "SectionPiece", "Preamble", "Enacts", "Summary", "Recommendation"} and not len(node):
            _fail("empty substantive container")
    introduction = _one(root, "Introduction")
    _validate_enacting_layout(introduction, extraction_version)
    for tag in CHILDREN["Introduction"]:
        _optional(introduction, tag)
    if not any(child.tag == "Section" for child in _one(root, "Body")):
        _fail("no substantive bill sections found")
    continuations = _continued_definition_targets(root) if extraction_version in {"1.2", "1.3"} else {}
    return empty_markers, continuations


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
    extraction_version: str = EXTRACTION_VERSION,
) -> dict[str, Any]:
    """Parse an observed English House bill format or raise a sanitized error.

    Returned offsets are Python Unicode code points. Each segment preserves its
    logical XML source text exactly, or is explicitly labeled generated structure
    in profiles 1.1/1.2/1.3. The canonical text joins segments with two LF characters and
    adds a final LF. XML's standard entity and line-ending processing occurs
    before source strings are recorded. Profile 1.0 remains available for exact
    historical reconstruction; mixed profiles must not form a comparison pair.
    """
    if not isinstance(extraction_version, str) or extraction_version not in SUPPORTED_EXTRACTION_VERSIONS:
        _fail("unsupported extraction profile version")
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
    empty_markers, continuations = _validate_structure(root, extraction_version)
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

    def append_value(value: str, path: str, kind: str, **extra: Any) -> None:
        nonlocal offset
        if not value:
            _fail("empty rendered block")
        if segments:
            offset += 2
        if offset + len(value) + 1 > MAX_TEXT_CHARS:
            _fail("canonical text exceeds the supported comparison size")
        segments.append({"path": path, "kind": kind,
                         "start": offset, "end": offset + len(value), "text": value, **extra})
        offset += len(value)

    def structure(node: Element, role: str) -> None:
        relation = {}
        if role == "definition_continuation":
            label = "continues preceding Definition"
            relation["continues_xml_path"] = paths[id(continuations[id(node)])]
        else:
            label = (f"Heading level={node.attrib['level']}" if role == "heading_level"
                     else f"{role} {node.tag}")
        append_value(
            f"{STRUCTURE_MARKER_PREFIX} {label}]]",
            f"{paths[id(node)]}/@structure[{role}]", "structure",
            generated=True, source_xml_path=paths[id(node)], structure_role=role, **relation,
        )

    def attribute_text(attributes: dict[str, str]) -> str:
        # Attribute names and values have already passed the finite vocabulary
        # checks. The namespace spelling is fixed, not taken from source syntax.
        return " ".join(f"{'xml:lang' if key == XML_LANG else key}={value}"
                        for key, value in sorted(attributes.items()))

    def block_attributes(node: Element) -> None:
        if not node.attrib:
            return
        attributes = dict(sorted(node.attrib.items()))
        append_value(
            f"{STRUCTURE_MARKER_PREFIX} attributes {node.tag} {attribute_text(attributes)}]]",
            f"{paths[id(node)]}/@structure[block_attributes]", "structure",
            generated=True, source_xml_path=paths[id(node)],
            structure_role="block_attributes", annotation_attributes=attributes,
        )

    def inline_annotations(block: Element) -> None:
        """Retain inline roles without inserting characters into source wording.

        One source segment is still the complete decoded block. The following
        generated records describe each inline element in preorder using a
        block-local ordinal, its parent's ordinal (0 means the source block),
        and a half-open code-point span relative to that block. Traversal reads
        each text/tail once; no repeated subtree concatenation or range search
        is used. Equal words, repeated occurrences and nested insertion spans
        therefore cannot make the association ambiguous.
        """
        entries: list[dict[str, Any]] = []
        position = len(block.text or "")

        def visit(node: Element, parent_ordinal: int) -> None:
            nonlocal position
            ordinal = len(entries) + 1
            entry = {"node": node, "ordinal": ordinal, "parent": parent_ordinal,
                     "start": position, "end": None}
            entries.append(entry)
            position += len(node.text or "")
            for child in node:
                visit(child, ordinal)
                position += len(child.tail or "")
            entry["end"] = position

        for child in block:
            visit(child, 0)
            position += len(child.tail or "")
        for entry in entries:
            node = entry["node"]
            attributes = dict(sorted(node.attrib.items()))
            label = (f"inline {entry['ordinal']} {node.tag} parent={entry['parent']} "
                     f"chars={entry['start']}:{entry['end']}")
            if attributes:
                label += " " + attribute_text(attributes)
            append_value(
                f"{STRUCTURE_MARKER_PREFIX} {label}]]",
                f"{paths[id(node)]}/@structure[inline_annotation]", "structure",
                generated=True, source_xml_path=paths[id(node)],
                structure_role="inline_annotation", source_block_xml_path=paths[id(block)],
                inline_tag=node.tag, inline_ordinal=entry["ordinal"],
                inline_parent_ordinal=entry["parent"], source_start=entry["start"],
                source_end=entry["end"], annotation_attributes=attributes,
            )

    def render(node: Element) -> None:
        if id(node) in empty_markers:
            return
        # The complete rendered block tree must be visible to the analyst.
        # Merely marking selected new containers permits unmarked parentage or
        # source-block-role changes to collapse to identical input text.
        if extraction_version in {"1.1", "1.2", "1.3"}:
            structure(node, "begin")
            if node.tag == "Heading":
                structure(node, "heading_level")
            if id(node) in continuations:
                structure(node, "definition_continuation")
            if extraction_version == "1.3":
                block_attributes(node)
        if node.tag in BLOCK_LEAVES:
            append_value(_text(node), paths[id(node)], BLOCK_LEAVES[node.tag])
            if extraction_version == "1.3":
                inline_annotations(node)
        else:
            for child in node:
                render(child)
        if extraction_version in {"1.1", "1.2", "1.3"}:
            structure(node, "end")

    if extraction_version in {"1.1", "1.2", "1.3"}:
        structure(root, "begin")
        structure(identity, "begin")
    render(_one(identity, "LongTitle"))
    if extraction_version in {"1.1", "1.2", "1.3"}:
        structure(identity, "end")
    included = ["Identification/LongTitle"]
    omitted = [
        {"path": paths[id(child)], "reason": "publication metadata, represented separately from substantive text",
         "element_count": sum(1 for _ in child.iter())}
        for child in identity if child.tag != "LongTitle"
    ]
    omitted.extend({
        "path": paths[id(node)],
        "reason": "empty heading-only preamble Text marker; its marginal heading and following substantive provisions are retained",
        "element_count": 1,
    } for node in root.iter() if id(node) in empty_markers)
    introduction = _one(root, "Introduction")
    if extraction_version in {"1.1", "1.2", "1.3"}:
        structure(introduction, "begin")
    for child in introduction:
        if child.tag == "TableOfProvisions":
            omitted.append({"path": paths[id(child)],
                            "reason": "table of provisions is a navigational outline; operative provisions are retained from Body",
                            "element_count": sum(1 for _ in child.iter())})
        else:
            included.append("Introduction/" + child.tag)
            render(child)
    if extraction_version in {"1.1", "1.2", "1.3"}:
        structure(introduction, "end")
    body = _one(root, "Body")
    included.append("Body")
    render(body)
    if extraction_version in {"1.1", "1.2", "1.3"}:
        structure(root, "end")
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
    if extraction_version in {"1.1", "1.2", "1.3"}:
        counts["empty_preamble_markers"] = len(empty_markers)
        counts["generated_structure_segments"] = sum(s["kind"] == "structure" for s in segments)
    if extraction_version in {"1.2", "1.3"}:
        counts["clauses"] = body_tags["Clause"]
        counts["continued_definitions"] = len(continuations)
    if extraction_version == "1.3":
        counts["inline_annotations"] = sum(s.get("structure_role") == "inline_annotation" for s in segments)
        counts["block_attribute_annotations"] = sum(s.get("structure_role") == "block_attributes" for s in segments)
    return {
        "document": {
            "parliament": parliament, "session": session, "bill_number": bill_number,
            "language": language, "version_label": version_label,
            "published_at": published.isoformat(), "source_url": source_url,
            "text": text, "completeness": "complete",
        },
        "extraction": {
            "method": METHOD, "version": extraction_version, "title": title,
            "short_title": short_title, "publication_slot": expected_version,
            "stage": expected_stage, "stage_text": stage_text, "chapter": chapter,
            "source_sha256": _sha256(raw), "text_sha256": _sha256(text.encode("utf-8")),
            "scope": "full_bill", "included_sections": included, "omitted_sections": omitted,
            "counts": counts,
            "limits": {"max_bytes": MAX_BYTES, "max_depth": MAX_DEPTH,
                       "max_elements": MAX_ELEMENTS, "max_text_chars": MAX_TEXT_CHARS,
                       "max_source_text_chars": MAX_SOURCE_TEXT_CHARS},
            "text_convention": (
                "Logical XML text; inline adjacency preserved; block segments joined by two LF characters plus one final LF."
                if extraction_version == "1.0" else
                "Exact logical XML source-text segments plus explicitly labeled, parser-generated XML structure segments for the rendered block tree, source-block roles and Heading levels; markers are structural context, not legislative wording. This does not reproduce page formatting or omitted metadata/navigation. Inline adjacency is preserved; segments are joined by two LF characters plus one final LF."
                + (" ContinuedDefinition relation markers bind the observed continuation to its immediately preceding Definition; target XML paths are recorded separately from visible wording."
                   if extraction_version in {"1.2", "1.3"} else "")
                + (" Inline annotations follow each unchanged source block and retain element roles, block-local ordinals/parent ordinals, half-open decoded-code-point spans and supported attributes; ordinal 0 denotes the source block. Rendered block attributes are separately generated context. Annotation spans are relative to the source block, not canonical document offsets, and markers do not classify legal effect."
                   if extraction_version == "1.3" else "")
            ),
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
