# Official bill XML extraction

`government_watch.parliament_xml.parse_bill_xml` deterministically extracts the
observed English House bill XML formats published by Parliament of Canada. It
is a parser, not a downloader or a determination of current law. It returns a
complete substantive text only after the identity, publication stage,
structure, and resource checks succeed. Unsupported content produces a
`ContractError`; it is not silently removed.

## API and return contract

```python
parse_bill_xml(
    raw: bytes,
    *,
    parliament: int,
    session: int,
    bill_number: str,
    language: str,
    source_url: str,
    expected_version: str,
) -> dict
```

The return value contains:

- `document`: the existing Government Watch document contract. Identity,
  language, version label, date and text are checked or extracted from the XML;
  the source URL must identify the requested official English export.
- `extraction`: parser method/version, long and short title, publication slot,
  actual XML stage, stage text where present, assent chapter metadata where
  present, source/text hashes, explicit included and omitted sections, counts,
  limits and limitations.
- `segments`: `{path, kind, start, end, text}` records for each canonical text
  block. Paths index same-named XML siblings, so repeated statutory labels in
  nested amendment instructions remain distinguishable. Offsets are Python
  Unicode code points, start inclusive and end exclusive.

The returned `document.completeness = "complete"` means that all substantive
content in the supported XML structure was retained. It does not mean that the
source contains the whole current statute, that referenced legislation has been
retrieved, or that an outside entity authenticated the downloaded bytes.

## Observed publication versions

The publication URL's slot is not necessarily a procedural event with the same
name. The parser checks the XML's `BillHistory/Stages` and its `Date` fields.
It does not infer a stage from a suffix such as `_1` or `_3` in a filename.

| Requested DocumentViewer slot | Observed XML stage | Returned official display label | Fixture |
| --- | --- | --- | --- |
| `first-reading` | `first-reading-house` | First Reading | C-234, C-35 and C-29 |
| `second-reading` | `report-house` | As amended by committee | C-234 committee reprint |
| `third-reading` | `third-reading-house` | Third Reading | C-234 House-passed text |
| `royal-assent` | `assented-to` | Royal Assent | C-233 |

For C-234, the `/second-reading` page points to the committee reprint dated
November 23, 2022. Its XML stage is `report-house`, and its official page labels
it "As amended by committee". The parser preserves that meaning instead of
substituting the bill's earlier second-reading event. A different, unobserved
stage in this slot fails until supported with a source fixture.

The committee-reprint `StageText` is also checked, not merely preserved. The
currently supported prose is the observed Agriculture and Agri-Food committee
reprint template, explicitly describing use by the House of Commons at Report
Stage; its printed date must match the structured XML publication date. Unknown
or contradictory prose, including "Royal Assent" under `report-house`, fails.
No `StageText` form has been observed in the other supported stages, so any
such field there is rejected until supported with an official fixture. The
accepted source string, including its nonbreaking space, remains unchanged in
`extraction.stage_text`.

The date is the publication-stage date from the XML, not the file's internal
production timestamp, the retrieval time, or an inferred commencement date.
An assent-stage publication still does not establish the current consolidated
law or when every provision operates. The C-233 fixture itself contains a
separate commencement clause, which remains in the extracted text.

## Canonical text rules

The canonical text includes the long title; all substantive introduction
sections, including a recommendation, summary, preamble and enactment formula
where present; and the complete supported `Body`. It retains labels, headings,
marginal notes, historical-note text, definitions, amendment instructions,
quoted amendment fragments and nested amended sections.

Each `LongTitle`, `TitleText`, `MarginalNote`, `Label` and `Text` block becomes
one segment. Text inside inline elements such as `Keep`, `Emphasis`, `Ins`,
`DefinitionRef`, `DefinedTermEn`, `DefinedTermFr`, `XRefExternal`, `XRefInternal`
and the observed inline `Language` element is concatenated in source order.
No space is inserted at an inline-element boundary. For example,
`pre<Emphasis style="bold">fix</Emphasis>ed` becomes `prefixed`.

Standard XML processing decodes predefined and numeric character references and
normalizes XML line endings. After that processing, text characters inside each
block are preserved, including leading/trailing whitespace, internal line
breaks, punctuation, nonbreaking/typographic spaces and Unicode. There is no
additional Unicode normalization, whitespace collapse or typography rewrite.
Separate block strings are joined with **two LF characters**, followed by one
final LF. This convention is explicit and versioned; it does not claim to
reproduce page layout or raw XML byte positions.

Publication identity metadata is returned separately and its omitted paths are
listed. The `TableOfProvisions` is a navigational outline; its omission is
recorded, while the operative text is retained from `Body`. Structural XML
indentation, comments and empty page-break markers are not legal wording.
Comment/page-break counts remain visible. The C-29 fixture exercises the
outline and page-break cases.

## Supported boundary and rejection behavior

The current allowlist covers only the observed English House publication
vocabulary, attributes, attribute values and parent-child relationships in the
fixtures. French extraction, Senate-origin bills, unknown stages, unknown
attributes, deletion markup and unrecognized structures are rejected. The
allowlist is deliberately conservative.

**Schedules, tables, images and formula markup are not supported yet.** None is
needed by the observed fixtures. If one appears, the whole extraction fails;
the parser must not call a bill complete after dropping it. Supporting one
requires a genuine official fixture, an explicit text/structure representation,
and regression checks. A missing, duplicate, empty or truncated substantive
body also fails.

Source URLs must be credential-free HTTPS exports on `www.parl.ca` with the
matching parliament/session, bill identifier and English XML filename. This
checks consistency of the supplied URL; only the acquisition layer can establish
how those bytes were fetched and bind the XML export to the requested official
DocumentViewer page. A caller can still supply fabricated bytes, so parsing and
hashing are not a parliamentary digital signature.

## Hostile XML and resource controls

The parser uses Python's standard-library Expat with explicit rejection handlers
for DTDs, custom entity declarations, external entities, parameter entities,
notations, skipped entities and processing instructions. It never fetches an
external resource or evaluates document text. Unknown namespaces and XInclude
structures fail. Only UTF-8 XML 1.0 is supported; NUL bytes and other encodings
are rejected. Predefined/numeric XML character references are allowed.

Limits apply before or during tree construction and canonicalization:

| Limit | Value |
| --- | ---: |
| Raw XML bytes | 2,000,000 |
| Element nesting depth | 64 |
| Elements | 50,000 |
| Attributes on one element | 32 |
| Parsed source text characters | 2,000,000 |
| Canonical text characters | 100,000 |

Errors are fixed, sanitized messages. They do not echo a source document, entity
URL, embedded secret, or arbitrary parser exception. The limit is checked before
returning a document; partial output is not represented as complete.

## Official fixtures and provenance

Exact retrieved XML bytes and the acquisition metadata are under
`tests/fixtures/parliament_xml/`. The manifest records source/export URLs,
retrieval times, raw SHA-256 hashes, expected identity/stage/date and frozen
canonical regression hashes. These are historical source snapshots, not claims
about today's legislative status.

| Fixture | Official publication page | Features exercised |
| --- | --- | --- |
| C-234 first reading | [February 7, 2022](https://www.parl.ca/documentviewer/en/44-1/bill/C-234/first-reading) | Inline insertions, amendment fragments, definition |
| C-234 committee reprint | [November 23, 2022](https://www.parl.ca/documentviewer/en/44-1/bill/C-234/second-reading) | Actual report-stage label and text, delayed commencement |
| C-234 third reading | [March 29, 2023](https://www.parl.ca/documentviewer/en/44-1/bill/C-234/third-reading) | House-passed body, reversals and commencement context |
| C-35 first reading | [December 8, 2022](https://www.parl.ca/documentviewer/en/44-1/bill/C-35/first-reading) | Recommendation, preamble, definitions, Latin inline text |
| C-29 first reading | [June 22, 2022](https://www.parl.ca/documentviewer/en/44-1/bill/C-29/first-reading) | Preamble, table of provisions, page-break marker |
| C-233 Royal Assent | [April 27, 2023](https://www.parl.ca/documentviewer/en/44-1/bill/C-233/royal-assent) | Chapter metadata, nested amended section, commencement |

The exact export links are in the manifest. For example, the first C-234 source
is [C-234_E.xml](https://www.parl.ca/Content/Bills/441/Private/C-234/C-234_1/C-234_E.xml).
Source material remains attributed to Parliament of Canada; the software
licence does not purport to relicense third-party parliamentary publications.

Run the focused checks without network access or model calls:

```sh
PYTHONPATH=src python -m unittest discover -s tests -p 'test_parliament_xml.py' -v
```

The tests verify substantive source retention, all six identity/stage cases,
exact canonical spans, inline adjacency, omissions, metadata mismatches,
unsupported structures, unsafe XML, resource limits and sanitized errors.
They validate extraction behavior; they do not evaluate a model or legal
interpretation accuracy.
