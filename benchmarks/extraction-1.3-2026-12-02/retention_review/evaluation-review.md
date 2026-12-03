# Independent fresh evaluation retention review — profile 1.3

**2 of 6 selected pairs have complete sources, successful profile 1.3 outputs and passed retention checks.** The other 4 pairs remain not evaluable with null retention scores. The checker found 0 failures in 4,396 source-bound checks. This is an audit outcome for the available sample, not a six-pair or population retention-accuracy claim.

## Separation and reproducibility

The source inventory and source-first notes were committed at `26d1f6203a4bdb5370d9bcfe9396d84678158fa5` before evaluation execution and output access. The inventory SHA-256 remains `e2a4316ae4929f67d0dcd295bff5ca6ca2fb6f005d3a58e8f7b91b30c1f015fb`; the notes SHA-256 remains `8ad17e4afd110e94d7384c66b57e0e8fba87a4cc8ec72a176e9d329444f8df14`. The source-only generator at that seal has SHA-256 `1a7d860630ea880b3fe7099588088253a7eba3e9c4fea3aa1fce443e09b14d86`. The review extension was added afterwards; the original source inventory builder remains unchanged and reproduces the sealed bytes.

The checker uses only the Python standard library and the sealed source-only reader. It derives block and inline expectations from the frozen source inventory, never imports production parsing helpers, and makes no network or model API calls. Run and summary records provide bookkeeping; only the six fresh evaluation cases contribute evidence or counts. Every available source, including the four partial pairs, is rechecked against its acquisition manifest.

From the repository root, this CI command validates both frozen source reconstruction and the complete independent review without writing files:

```sh
python benchmarks/extraction-1.3-2026-12-02/retention_review/evaluation_review.py verify-review
```

It rederives the report in memory, compares JSON and Markdown byte-for-byte with the committed reports, checks all source/archive identities and offsets, and exits nonzero on discrepancies or retention failures. `verify-inventory` remains a separate source-only, read-only command.

## All six selected cases

| Case | Source pair | Profile 1.3 output | Independent retention result | Score |
| --- | --- | --- | --- | ---: |
| e01_c219 | Third reading unavailable | unavailable | not_evaluable | null |
| e02_c223 | Third reading unavailable | unavailable | not_evaluable | null |
| e03_c242 | Complete | available | passed | 1.0 |
| e04_c277 | Third reading unavailable | unavailable | not_evaluable | null |
| e05_c282 | Complete | available | passed | 1.0 |
| e06_c323 | Third reading unavailable | unavailable | not_evaluable | null |

C-219, C-223, C-277 and C-323 each retained first-reading XML/HTML but their third-reading acquisition stopped on HTTP 302 with redirects and retries disabled. These are acquisition failures under the bounded policy, not proof that the publications do not exist. They were not replaced, and their first-reading content was not scored as a complete pair. The acquisition manifests record 20 requests and zero model calls; extraction records report zero network/model calls.

## Full source recovery and canonical coverage

The source inventory covers eight available XML/HTML versions, 1,388 XML elements, 1,106 direct text/tail occurrences, 969 non-whitespace occurrences and 218 attributes. Only the four versions from the two complete pairs have extraction outputs. Counts below use those four versions unless explicitly stated otherwise.

| Dimension | Source-bound result |
| --- | ---: |
| XML elements recoverable from exact archived sources | 276/276 |
| Source attributes recoverable from exact archived sources | 63/63 |
| Direct text/tail occurrences recoverable from exact archived sources | 327/327 |
| Canonical reading blocks with exact raw decoded wording and source order | 100/100 |
| Canonical block elements with complete source ancestry and balanced markers | 176/176 |
| Inline elements with exact owner, role, parent ordinal, character span and attributes | 28/28 |
| Canonical non-whitespace source occurrences | 146 |
| Non-whitespace metadata occurrences explicitly omitted from canonical text and archived | 46 |
| Unexplained non-whitespace omissions | 0 |
| Source attributes carried in canonical annotations | 33 |
| Metadata-subtree attributes archived outside canonical text | 14 |
| Root identity attributes archived outside canonical text | 16 |
| Canonical segments with correct half-open Unicode-character offsets and hashes | 509/509 |

Canonical scope includes the XML long title, substantive introduction and body. Identification metadata subtrees are explicitly listed as omissions. Their individual occurrences are not counted as canonical retention simply because the same words appear elsewhere. All original wording, empty elements, attributes, original order and wrapper topology remain recoverable from the byte-identical archived XML. The report classifies every direct occurrence and attribute so archive retention cannot conceal a canonical omission.

Every canonical text segment equals its source block's raw decoded XML text, including preserved whitespace and soft hyphens. Direct occurrences map to their exact source paths and canonical offsets. Source byte offsets are separately checked through independent Expat element locations and fragment decoding. The report includes all source paths, full ancestor chains, source hashes, lexical ranges, canonical ranges and generated/source roles needed to reproduce these conclusions.

## Structural and annotation findings

All 20 marginal notes remain inside their exact source owners, with their source order relative to labels. All 8 heading scopes preserve level and following provision order; 4 historical-note annotations preserve their heading-note nesting. All 6 amendment containers retain their full outer ancestry and target descendants. The 2 conditional wording provisions are retained, but no amendment container has a conditional ancestor.

For C-242, the nested replacement Section 15.1 remains under outer amending Section 2 and the replacement subsection (3) under outer Section 3. First-reading `change=ins` attributes remain explicit and are absent at third reading as the source requires. The split `sec­<Keep>tion 15:</Keep>` retains its original soft hyphen and inline adjacency; no space is inserted between the two parts. The changed third-reading summary, Section 4(1) and Section 5 remain complete at their own source paths, including the added special-circumstances/review-process wording. The Section 5 condition is retained as conditional wording, not treated as an unobserved conditional amendment example.

For C-282, the operative provision's stable wording retains the distinct outer Section 1, amendment wrapper, subsection (2.1), and paragraphs (a)/(b). `tariff rate quota` remains a definition reference and `Customs Tariff` remains italic emphasis with the correct character spans. The historical note belongs to the heading and “Supply management” to subsection (2.1). The first-reading `change=ins` attribute and its third-reading absence remain distinct. Sponsor, monarch, publication-stage/date and enacting-formula differences remain attributable; stable operative text does not imply identical whole documents.

## Title and metadata provenance

For each of the four reviewed versions, the extraction title equals that version's XML LongTitle and two printed HTML title contexts. The checker validates both HTML evidence paths and their bill-label paths against the actual frozen HTML, with precise start-tag source locations. It separately verifies retained discovery metadata, page title, source URL, source hash, publication stage and date.

C-242 is the substantive title-provenance test: the discovery/page title is “Reuniting Families Act”, while the XML and printed long title begins “An Act to amend the Immigration and Refugee Protection Act”. The output preserves both roles and uses the long title for extraction. C-282's discovery and long titles agree. No inspected version silently replaces its publication long title with discovery metadata.

## Limits that remain

The two available fresh pairs were also recorded as available under profile 1.2. This independent review establishes source retention in the fresh profile 1.3 outputs; it supplies no fresh extraction-coverage gain. The sample is small and selected for this benchmark, so it cannot support a representative generalization rate.

| Feature | Opportunities in reviewed source versions | Interpretation |
| --- | ---: | --- |
| conditional_amendment_scopes | 0 | No acquired complete pair contains AmendedText under a conditional ancestor. |
| nested_inline_annotations | 0 | Complete-pair inline annotations have no nested inline parent; nested C-219 insertions occur only in an incomplete pair. |
| paragraph_marginal_notes | 0 | No complete-pair marginal note has a Paragraph owner. |
| defined_term_annotations | 0 | English/French defined-term examples occur only in incomplete source pairs. |
| insertion_annotations | 0 | No complete-pair Ins element is present; change=ins block attributes are separately exercised. |
| section_piece_blocks | 0 | SectionPiece examples occur only in incomplete source pairs. |

The retained partial C-219 and C-323 sources contain more complex nested inline/SectionPiece examples, but their missing third readings leave those pairs unscored. No zero-opportunity feature is counted as a positive retention example. This audit checks representation fidelity and provenance; it is not a legal conclusion, semantic model accuracy test, publisher authentication or independent human review.

## Machine-readable evidence

`evaluation-review.json` records the six-case denominator, null failures, every reviewed source occurrence, full block ancestry, raw/decoded source hashes and offsets, canonical offsets, inline annotations, attribute classifications, amendment/heading/note evidence, title provenance, and the complete check result. Source JSON/notes retain their pre-output hashes. Generated reports are reproducible from the frozen bytes with the read-only command above.
