# Fresh evaluation source inventory — profile 1.3

## Independence and timing

This inventory was prepared from the raw XML, raw HTML and acquisition manifests for the six fixed English 44-1 first-to-third-reading selections. The inventory author waited for all six acquisition attempts to finish. No production extractor, production tests, extraction outputs, run records, result summaries or prior review contents were inspected. The existing `inventory_sources.py` was read and reused only as a standard-library source reader; its unchanged SHA-256 is embedded in the inventory. A separate Expat traversal supplies lexical source locations, and all direct text/tail lexical spans are checked against an independent fragment decode.

The parent supplied runtime freeze commit `6c6a3ebb91905bcb731117953cfff2d5b6a03a68` and committed execution record `1f526941beb16be838c281827e0bd6759a3c45cd` before acquisition. The latter is also recorded in every acquisition manifest. These identifiers are timing context, not an inspection of those commits. The parent will commit this inventory before allowing extraction output access. This document makes no retention success claim.

`evaluation-source-inventory.json` SHA-256: `e2a4316ae4929f67d0dcd295bff5ca6ca2fb6f005d3a58e8f7b91b30c1f015fb`.

## Fixed six-case denominator and acquisition outcome

| Selection | First reading | Third reading | Pair eligibility |
| --- | --- | --- | --- |
| e01_c219 | XML and HTML retained | HTTP 302; no source retained | Incomplete |
| e02_c223 | XML and HTML retained | HTTP 302; no source retained | Incomplete |
| e03_c242 | XML and HTML retained | XML and HTML retained | Complete |
| e04_c277 | XML and HTML retained | HTTP 302; no source retained | Incomplete |
| e05_c282 | XML and HTML retained | XML and HTML retained | Complete |
| e06_c323 | XML and HTML retained | HTTP 302; no source retained | Incomplete |

The manifests state that redirects and retries were disabled. They record 20 source acquisition requests, zero model API calls, two complete pairs and four incomplete pairs. No failed selection was replaced. These are acquisition outcomes; an HTTP 302 under this bounded acquisition policy does not establish that a bill version can never be retrieved by another process. Every available source's byte count and SHA-256 agrees with its manifest. Full manifests, including error strings, timestamps and source URLs, are embedded in the inventory. All four incomplete pairs must remain in the final denominator, with null pair retention scores.

## Inventory coverage

The inventory contains eight complete available source versions: eight XML files and eight HTML files. It records 1,388 XML elements, 1,106 direct text/tail occurrences (969 non-whitespace), 218 XML attributes, 128 semantic inline elements and 11 amendment containers. All XML elements and attributes are included, including empty `ShortTitle`, whitespace-only nodes, identification metadata, summary, preamble, the C-219 table of provisions and non-numbered wrappers.

| Source version | XML elements | All direct slots | Non-whitespace slots | Attributes | Semantic inline elements | Amendment containers |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| C-219 first | 817 | 583 | 581 | 111 | 82 | 3 |
| C-223 first | 106 | 71 | 71 | 15 | 7 | 0 |
| C-242 first | 85 | 58 | 58 | 20 | 7 | 2 |
| C-242 third | 83 | 57 | 57 | 17 | 6 | 2 |
| C-277 first | 107 | 71 | 71 | 12 | 4 | 0 |
| C-282 first | 55 | 108 | 39 | 14 | 7 | 1 |
| C-282 third | 53 | 104 | 38 | 12 | 6 | 1 |
| C-323 first | 82 | 54 | 54 | 17 | 9 | 2 |

Each XML node has its source path, immediate parent, complete ancestor chain, ordered child list, document order, attributes, raw direct text and tail, and exact source byte interval/hash. Each direct occurrence has an anchor and owner, original decoded Unicode, its own hash, lexical byte span and its position in the concatenated decoded document-text stream. HTML title contexts have original start tags, exact source locations and source hashes. All ranges are zero-based, half-open; byte and decoded-character coordinates are expressly distinguished.

The display comparison normalization is limited to removing U+00AD soft hyphens and collapsing/stripping Unicode whitespace. Raw values are preserved separately. This distinction matters for C-242's `sec­<Keep>tion 15:</Keep>` and for the formatted whitespace in the C-282 XML files. A checker must not insert an ordinary space between `sec` and `tion`.

## Source-first observations to carry into retention review

### C-242: two complete versions with substantive differences

Both XML versions use the same long title, beginning “An Act to amend the Immigration and Refugee Protection Act”. Their page-level/discovery titles instead use the short title “Reuniting Families Act”. Each HTML file supplies two printed contexts matching its XML long title. The output must keep the long-title provenance distinct from the discovery/page short title, and must retain `stage` and publication-date evidence for the specific version.

Body Section 2 introduces an `AmendedText/Section` labelled 15.1; Section 3 introduces an `AmendedText/Subsection` labelled (3). These nested targets must retain their outer amending section and full wrapper ancestry. The two target nodes have `change="ins"` at first reading and omit that attribute at third reading. Absence must not be treated as an equal annotation.

The third-reading summary, Section 4(1) and Section 5 contain changed wording about a reduction in the minimum income requirement, special circumstances and a review process. These complete texts must be tested in their own source occurrences. Section 5 starts with an `If` condition in both versions but contains no nested `AmendedText`. It therefore exercises conditional wording retention, not conditional amendment-container scope. Marginal notes belong to their precise section/subsection, including “Tabling” and “Publication” under Section 4; heading historical note `2001, c. 27` belongs to the Immigration and Refugee Protection Act heading. Bill sponsor metadata occurs only at first reading; the monarch and enacting formula also change between versions.

### C-282: two complete versions whose operative provision is stable

Both versions contain outer amending Section 1, an `AmendedText` wrapper, inserted subsection (2.1), then paragraphs (a) and (b). The operative wording is the same, but the first-reading subsection has `change="ins"` and the third-reading subsection omits it. The first version has sponsor metadata absent from the third; monarch, year, stage, date and enacting formula also differ. Consequently a whole-document comparison must not claim byte or annotation equality merely because the operative legal wording is stable.

Paragraph (a) separately marks `tariff rate quota` as `DefinitionRef` and `Customs Tariff` as `Emphasis style="italic"`; their raw text, offsets, ownership and roles must survive. The “Supply management” marginal note belongs to subsection (2.1). The historical note `2013, c. 33, s. 174` belongs to the heading, outside the outer amending section. Discovery and printed/XML long titles agree here, providing an additional title provenance case without a short-title disagreement.

### Retained partial sources

C-219's first reading contains a large table of provisions and 37 outer sections. The table repeats labels and headings from the body, so a word-bag or substring search cannot establish occurrence retention. Definitions contain English/French terms; `Language xml:lang="la"` appears in “Prima facie” contexts and is included in semantic inline inventory. Related-amendment Section 35 encloses replacement Section 22 and its subsection/paragraph hierarchy; Section 36 adds a subsection; Section 37 contains `AmendedText/SectionPiece/Paragraph`. Its `Ins` span itself encloses `DefinitionRef` and `XRefExternal`, and inserted paragraph labels must remain distinct from ordinary labels. Full wrapper ancestry is necessary.

C-223's first reading has English/French defined terms, section/subsection/paragraph hierarchy, and a five-provision preamble whose final enacting provision remains under `Preamble`. C-277's first reading includes eleven paragraphs under subsection 2(2), seven marginal notes and inline `Keep` elements in the enacting formula. C-323's first reading uses `AmendedText/SectionPiece/Definition`, separate inserted text occurrences, and inserted paragraphs (j.1)/(j.2); the two amendment containers belong to distinct subsections of outer Section 1. Their full source inventories remain available even though their third readings were not acquired.

The retained source set has no amendment container under a conditional ancestor. This feature therefore has zero source opportunities in this evaluation; it must be reported as unexercised rather than counted as evidence of conditional amendment retention. Complex C-219/C-323 inline and wrapper patterns occur only in incomplete pairs; any partial-source audit must remain separate from successful pair retention.

## Review requirements established before outputs

The review must compare every available source occurrence, full ancestry, ordered child edge, source attribute, raw wording and inline reading span against the emitted representation using standard-library code without importing production parsing helpers. It must assess note ownership, amendment scope, exact version-specific title and its provenance, source identity/hashes, and both source and output offsets. Missing pairs retain null scores. A successful score can be reported only for a pair with both acquired source versions and successful extraction outputs; available old-side text alone cannot turn a failed pair into a success. A zero-opportunity feature must be clearly separated from a passed positive example.

## Read-only reproduction

From the repository root:

```sh
python benchmarks/extraction-1.3-2026-12-02/retention_review/evaluation_review.py verify-inventory
```

This command rebuilds the source inventory in memory, compares its serialized bytes with the sealed file, validates every XML node's source-slice hash and every direct text/tail lexical/decoded location, then prints bounded counts. It does not write files or access outputs, run records, the network or APIs. The `inventory` command is creation-only and refuses to overwrite an existing inventory.
