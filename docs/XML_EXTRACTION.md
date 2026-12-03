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
    extraction_version: str = "1.3",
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

Source-text segments preserve exact logical XML wording. In profiles **1.1/1.2/1.3**,
separate structure segments also carry `generated: true`,
`source_xml_path`, and `structure_role`. Their `kind` is `structure`; their
`path` ends in a virtual `@structure[role]` location, not an actual XML attribute.
Their offsets still refer to the canonical input text. These segments make the
rendered block tree, source-block roles and heading levels visible to the
analyst as well as to a human inspecting the extraction record. They do not
claim to preserve page formatting or authenticate the source. Profiles 1.2 and 1.3 also
uses a `definition_continuation` structure role for the supported continued
definition layout. Its `continues_xml_path` names the associated preceding
`Definition`; the source path still names the actual `ContinuedDefinition`.

The returned `document.completeness = "complete"` means that all substantive
content in the supported XML structure was retained. It does not mean that the
source contains the whole current statute, that referenced legislation has been
retrieved, or that an outside entity authenticated the downloaded bytes.

## Extraction profiles and historical reconstruction

New parsing and acquisition default to **1.3**. The optional
`acquire_pair(..., extraction_version="1.0")`, `"1.1"` or `"1.2"` API supports explicit historical
reconstruction; unknown versions or invalid selector types are rejected before
transport. The CLI uses the current default.

Profiles **1.0, 1.1 and 1.2** retain their original allowlists, rendering, counts,
conventions and rejection behavior. In particular, the ten saved 1.1 document
extractions from the preceding coverage benchmark remain exact. The newer
grammar, continuation relation and additional counts are not backported. All
twelve saved profile 1.2 document extractions from its six successful bundles
also reproduce exactly. The three retained 1.2 first rejections remain unchanged.

Profile **1.0** retains the original allowlist, rendering, counts, conventions
and omissions. Its original bundles and the December 2 analysis pilot reproduce
without rewriting their bytes or reference records. It does not gain the newer
grammar or structural markers. In particular, its flat text representation does
not make every XML containment distinction visible to an analyst.

`verify_bundle` selects the parser profile from each retained source's explicit
extraction metadata. It then reconstructs and compares the entire extraction
file, canonical text, metadata and pair. Missing or unsupported profiles fail;
there is no fallback to a newer parser. A comparison bundle containing **mixed
1.0/1.1/1.2/1.3 profiles is rejected**, even if its component files have consistent
hashes. This prevents a convention upgrade from masquerading as a bill change.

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
one source-text segment, except the precisely documented empty preamble marker
below. Text inside inline elements such as `Keep`, `Emphasis`, `Ins`,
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

In profiles 1.1, 1.2 and 1.3, the same source strings are interleaved with stable, explicitly
generated structure markers, for example:

```text
[[Government Watch XML: begin AmendedText]]

[[Government Watch XML: begin Heading]]

[[Government Watch XML: Heading level=3]]

[[Government Watch XML: begin TitleText]]

General Provisions

[[Government Watch XML: end TitleText]]

[[Government Watch XML: end Heading]]

[[Government Watch XML: end AmendedText]]
```

This is a fragment of a complete representation. Every rendered non-inline
element has begin/end markers: `Bill`, the rendered parts of `Identification`
and `Introduction`, `Body`, substantive introduction containers, `Provision`,
`Section`, `Subsection`, `SectionPiece`, `Definition`, `AmendedText`, `Paragraph`,
`Subparagraph`, `Heading`, and the source-block leaves (`LongTitle`, `TitleText`,
`MarginalNote`, `Label`, `Text`). Each heading also has its level marker. Text
inside inline elements is still concatenated without inserting a boundary or
changing any source character.

This preserves parentage throughout the **rendered block tree**, not only in
selected amendment containers. A subsection nested inside a section differs
from a sibling subsection; a provision in a summary differs from the same words
in a preamble; and operative `Text` differs from a `MarginalNote`. Those context
changes alter analyzer-visible input even when every source word remains in the
same order. Paths and sibling indexes stay in metadata and are not inserted
into the visible markers, so sibling-index churn alone does not rewrite a marker.
Publication metadata, navigation and the approved empty preamble placeholder
remain explicitly omitted according to the documented rules.

The exact prefix `[[Government Watch XML:` is reserved. A matching prefix in a
logical source block causes rejection, including when XML entities, inline
elements or comments split its spelling. The parser does not delete or repair
such source text. Generated markers count against the same canonical size
limit, and cannot be supplied as fake source markup to escape that limit.

**Quotes are exact against the canonical comparison input.** Generated marker
text is structural context, not parliamentary legislative wording. Every new
1.1/1.2/1.3 pair's scope description and extraction convention make that distinction
explicit. Source-text segments retain their original logical wording and XML
paths for inspection; the raw XML is also retained in an acquisition bundle.

Publication identity metadata is returned separately and its omitted paths are
listed. The `TableOfProvisions` is a navigational outline; its omission is
recorded, while the operative text is retained from `Body`. Structural XML
indentation, comments and empty page-break markers are not legal wording.
Comment/page-break counts remain visible. The C-29 fixture exercises the
outline and page-break cases.

## Observed profile 1.1 additions

The three previously rejected pilot pairs became development cases for this
extension: C-252 first/third publications, C-224 first/assent publications and
C-281 first/third publications. Their old bytes remain those from the original
failed attempts; later versions were separately acquired. This is post-tuning
development coverage, not a fresh-case accuracy result. Exact sources are under
[`benchmarks/extraction-2026-12-02/development_sources/`](../benchmarks/extraction-2026-12-02/development_sources/).

| Observed structure | Explicit treatment |
| --- | --- |
| `Keep svc="1"` | Preserve inline text adjacency; no other `svc` value accepted. |
| `Definition change="ins"` | Preserve the definition text; deletion/unknown change values remain rejected. |
| `AmendedText/Heading level="3"` | Retain exact heading text and generated amendment-boundary/heading-level context. Level 3 is accepted only under `AmendedText`; all 1.1 headings require an explicit supported level. |
| `AmendedText/Subsection` | Retain marginal note, label, text and contained provisions inside visible amendment boundaries. |
| `Section type="transitional"` | Retain its original marginal note, label and operative wording; unknown section types remain rejected. |
| `Paragraph/Subparagraph` | Retain all labels and text with visible parent/child boundaries. Paragraph order is `Label`, `Text`, then zero or more `Subparagraph` children; a subparagraph has its own `Label` and `Text`. |
| `MarginalNote/DefinitionRef` | Preserve exact inline concatenation, including the referenced defined-term wording. |

Two observed introduction layouts require narrow handling:

- C-252 and C-224 put their enacting formula in the final `Preamble/Provision`,
  rather than a separate `Enacts`. When `Enacts` is absent, profile 1.1 requires
  that final provision to contain exactly a `Text` with one of the two observed
  complete formulas beginning “Now, therefore, Her Majesty” or “Now, therefore,
  His Majesty”. It also requires preceding populated preamble matter. Missing,
  moved, contradictory or unrecognized formulas fail. This is a layout check,
  not a determination that a proposal was enacted.
- C-224 has a first heading-only `Preamble/Provision` containing exactly an
  unadorned `MarginalNote` with text `Preamble` and a completely empty `Text`.
  Only that empty text is omitted, with its exact path and reason in
  `omitted_sections` and a count in `empty_preamble_markers`. The heading and all
  following substantive provisions remain. Whitespace-only text, nested content,
  altered marker shapes, an otherwise empty preamble and empty operative text
  still fail.

## Observed profile 1.2 additions

The four retained rejections from the preceding evaluation are development
inputs for this extension: C-226 first/assent, C-228 first/assent, C-295
first/third and C-321 first/third publications. Their exact source bytes and
original rejection records remain under
[`benchmarks/extraction-2026-12-02/evaluation_sources/`](../benchmarks/extraction-2026-12-02/evaluation_sources/).
Using them to extend the grammar does not revise that benchmark's result.
C-321's separate publication-title issue belongs to acquisition; its XML
requires no additional grammar.

| Observed form | Profile 1.2 treatment |
| --- | --- |
| `Provision pointsize="10"` | Accept only this value, only directly within a preamble. Preserve the complete wording; do not encode the font-size attribute as legislative meaning. |
| `MarginalNote/Emphasis` | Preserve exact inline adjacency with the existing bounded emphasis styles. |
| `AmendedText change="ins"` | Retain all amendment content and block context. Other change values, including deletion, fail. |
| `SectionPiece/Clause` | Require exactly `Label`, then `Text`, with a nonempty label. Render visible `Clause` boundaries. |
| `SectionPiece/Subparagraph` | Preserve its own label, text and visible role, distinct from a `Clause` with the same wording. |
| `Definition/Paragraph` | Require one initial `Text`, followed only by zero or more complete paragraphs. Preserve paragraph ancestry within the definition. |
| `XRefExternal/Keep`, `Label/Ins`, `Keep/Ins` | Concatenate exact inline source characters without inserted spaces. Existing attribute and resource limits continue to apply. |
| `Heading type="transitional"` | Accept only a level-1 heading directly under `Body`. Preserve its title and heading-level context; other types/placements fail. |
| `SectionPiece/ContinuedDefinition` | Apply the explicit adjacency, defined-term and continuation rules below. |

Every 1.2 `SectionPiece` must contain one supported block family: a sequence
of paragraphs, subparagraphs, clauses, or definitions with their immediately
following supported continuations. Mixed fragment families fail. This prevents
newly allowed blocks from being accepted in an unreviewed relationship merely
because each tag is individually known.

### Continued definitions

The first C-295 publication contains two definitions in one amendment fragment.
The second names `manager`, contains paragraphs, and is immediately followed
by a `ContinuedDefinition` containing the limiting sentence and a French
defined-term node. Dropping that continuation would lose the statement
“It does not include a person who is employed on a casual basis.”

Profile 1.2 accepts a continuation only when:

- It consists of exactly one `Text` and directly follows a `Definition` within
  the same `SectionPiece`.
- The preceding definition starts with its unique `Text`, includes paragraphs,
  and has exactly one nonempty, direct English defined-term node in that initial
  text. It has no French defined-term node yet.
- The continuation has exactly one nonempty, direct French defined-term node
  and no English defined-term node. Its insertion annotation agrees with the
  preceding definition.
- The associated English term is unique among the fragment's definitions
  after whitespace folding and case folding. This normalization is used only
  to reject ambiguous associations; it never rewrites source wording.

Orphan, repeated, separated, misordered or ambiguous continuations fail. These
are source-shape and adjacency checks, not translation or legal-meaning
verification. The parser does not determine whether the two language terms
are equivalent.

Sibling English-term counts are indexed once per amendment fragment. Each
continuation then uses a count lookup, avoiding a repeated scan of all sibling
definitions before the canonical-size limit can reject an oversized rendering.

The actual sibling structure remains visible. Within the continuation's
generated begin/end markers, the parser inserts:

```text
[[Government Watch XML: continues preceding Definition]]
```

This segment has `structure_role="definition_continuation"`, references the
continuation's own `source_xml_path`, and records the immediately preceding
definition in `continues_xml_path`. The target path is metadata, not invented
source wording. The continuation's original `Text`, including its negation
and French term, remains a separate exact source segment. The marker uses the
existing reserved prefix, is subject to the canonical size bound, and cannot
be injected by splitting that prefix across the newly supported inline forms.

Profile 1.2 adds `clauses` and `continued_definitions` counts. Historical
profiles retain their original count dictionaries and text conventions.

## Observed profile 1.3 additions

The retained C-241, C-291 and C-320 first/third-publication failures are
development cases. Their sources and previous outcomes remain in
[`benchmarks/extraction-1.2-2026-12-02/`](../benchmarks/extraction-1.2-2026-12-02/).
Recovering these known failures does not revise that evaluation's 2/6 result or
establish coverage on new sources. C-318's incomplete retrieval is a separate
availability investigation, with no parser change or redirected transport
implied by this grammar extension.

| Observed form | Profile 1.3 treatment |
| --- | --- |
| `Paragraph/MarginalNote` | Allow one optional note before the required `Label`, then `Text`. Preserve its exact wording, marginal-note role and enclosing paragraph. Duplicate or later notes fail. |
| `MarginalNote/DefinedTermEn` | Preserve both the note's block role and the term's inline role; do not convert it to operative wording or a definition reference. |
| `DefinedTermEn/Ins`, `DefinitionRef/Ins` | Preserve contiguous block wording and record the term/reference and nested insertion as distinct, source-bound annotations. `Ins` remains a leaf; unknown, recursive and deletion markup fail. |
| `XRefExternal reference-type="standard"` | Permit exactly `act` or `standard` and retain the value in visible generated context and annotation metadata. A missing type or any other value fails under 1.3. No external reference is fetched. |
| `Paragraph/AmendedText` | After optional note, required label and required text, allow exactly one trailing amendment container or the existing sequence of subparagraphs. Mixed subparagraph/amendment suffixes, repeated amendments and reordered children fail. |

The nested replacement remains inside its paragraph's generated begin/end
markers. In C-320 this retains the relationship between the conditional
subsection, the paragraph instruction and its replacement. Moving the amendment
to a sibling under the subsection changes canonical context even if the ordered
source words are identical. This records XML scope, not a legal determination
of whether a condition has been satisfied.

`DefinedTermEn`, `DefinitionRef`, `Ins` and `XRefExternal` must contain nonempty,
non-whitespace decoded text in profile 1.3. Surrounding populated wording does
not make an empty semantic annotation acceptable. All former profile rules,
including continuation association, fragment families and unsupported content
rejection, remain in force.

### Inline spans and attributes

Each source text block remains a single unchanged, contiguous source segment.
For each inline descendant, profile 1.3 then emits a generated
`inline_annotation` segment after that source segment and before the block's
closing marker. The records follow XML preorder. For example,
`é😀<DefinedTermEn>a<Ins>&amp;β</Ins>z</DefinedTermEn>!` retains the exact decoded
source block `é😀a&βz!`, followed by:

```text
[[Government Watch XML: inline 1 DefinedTermEn parent=0 chars=2:6]]

[[Government Watch XML: inline 2 Ins parent=1 chars=3:5]]
```

The markers describe these fields:

| Field | Meaning |
| --- | --- |
| `source_xml_path` | Exact path of the annotated inline element. |
| `source_block_xml_path` | Path of the complete source segment that contains it. |
| `inline_tag` | Checked XML element name, such as `DefinedTermEn`, `DefinitionRef` or `Ins`. |
| `inline_ordinal` | One-based preorder number within this source block. |
| `inline_parent_ordinal` | Ordinal of its immediate inline parent; zero means the source block itself. |
| `source_start`, `source_end` | Half-open decoded Unicode-code-point span relative to the source block, excluding the inline element's own tail. |
| `annotation_attributes` | All permitted attributes on that inline element, with exact values. |

The segment's ordinary `start` and `end` still locate the **generated marker**
in the canonical document. They are different coordinate systems from
`source_start`/`source_end`. Ranges refer to logical XML text after standard XML
entity and line-ending processing, not raw XML bytes or rendered-page pixels.

Every supported inline node is represented, including presentation wrappers,
historical-note text and zero-length `PageBreak` markers. A reference's marker
also includes its checked attribute, for example
`reference-type=standard`. Parent ordinals distinguish a nested insertion from
an adjacent insertion with the same words. Code-point spans distinguish equal
terms at different positions without searching for text matches. Both the
markers and their metadata preserve these distinctions.

Rendered block attributes receive their own generated `block_attributes`
segment immediately after the block's opening/heading/relation markers. Its
`annotation_attributes` dictionary contains every checked attribute on that
rendered block. For example:

```text
[[Government Watch XML: attributes AmendedText change=ins]]
```

This retains source annotations, including insertion, heading and formatting
attributes. It does not classify all annotation or formatting changes as
substantive legislative changes. The interpretation layer still needs separate
qualification. Non-rendered publication metadata remains separately represented
according to the existing omission rules.

All these segments use the existing reserved marker prefix. Encoded or split
source impersonations reject before rendering. Generated annotations count
against the same 100,000-character canonical limit; an input with acceptable
raw bytes can therefore fail because its explicit context is too large.
Inline-span traversal reads each text and tail once, using preorder ordinals
rather than repeated subtree scans or repeated-word searches. The existing
depth, element and byte limits apply before annotation generation. Profile 1.3
adds `inline_annotations` and `block_attribute_annotations` counts; historical
profiles gain neither these fields nor their markers.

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
PYTHONPATH=src python -m unittest discover -s tests -p 'test_parliament_xml*.py' -v
```

The tests verify substantive source retention, original identity/stage cases,
exact canonical spans, inline adjacency, omissions, metadata mismatches,
unsupported structures, unsafe XML, resource limits and sanitized errors.
The profile 1.1 regressions separately cover all six development publications,
legacy rejection/reconstruction, logical-wording conservation, heading and
subsection reparenting, section/subsection ancestry, summary/preamble context,
operative-text/marginal-note roles, complete marker ancestry/stacks, marker
spoofing, nested subparagraphs, marker size bounds,
profile type/version errors and internally rehashed mixed-profile bundles.
They validate extraction behavior; they do not evaluate a model or legal
interpretation accuracy.

Profile 1.2 regressions cover all eight development XMLs, exact reconstruction
of all ten retained 1.1 document outputs, unchanged first legacy rejections,
continued-definition association and exact negation retention, clause role
distinctions, label/text ordering, mixed fragments, inline adjacency, bounded
attributes and parent placement, deletion rejection and encoded/split marker
forgery through the new continuation/inline branches. A deterministic operation
count also checks that large bounded definition fragments do not cause pairwise
sibling-term scans before the canonical-size rejection; it uses no timing
threshold.

The twenty profile 1.3 regression tests cover all six development XMLs and the
twelve exact historical 1.2 document outputs; unchanged historical first
rejections; paragraph-note placement, duplicate labels and amendment ordering;
defined-term/reference/insertion distinctions; Unicode/entity/tail spans and
repeated words; explicit external-reference values; nested amendment scope;
empty/unknown/recursive markup; attribute and marker impersonation; the exact
100,000/100,001 canonical-character and depth-64/65 boundaries; and an
element-count boundary containing one hundred inline annotations. Positive
controls accompany rejection cases. These bounded checks are not a general
security guarantee or a semantic-accuracy result.
