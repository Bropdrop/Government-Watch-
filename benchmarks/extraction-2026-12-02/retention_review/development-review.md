# Development source-retention review — XML profile 1.1

**Result: pass_with_scope_limits.** Compared 6 development XML snapshots against the sealed source-first inventory. 0 concrete defects were detected across 429 original-wording segments and 1500 generated structure segments.

This is an assistant procedural source-retention review. It is not legal or semantic analyst validation.

## Independence and method

The source-only inventory remained unchanged: `b944cd95960ff83cfb002e4718279b65316343170fcabdbc43f6af934eaa8dea`. Its bounded independent XML reader recorded the six sources before extraction outputs were examined. This review used that inventory and only the authorized source XMLs, pair records, extraction records, canonical text files and bundle manifests. No production parser, tests, other reviews, evaluation sources, external law or network material were read or invoked.

The checker compares every original-wording segment to the exact decoded mixed-content text of its source block, including original whitespace and Unicode characters. It independently accounts for each unique source text slot, checks source order, and checks each generated begin/end marker against source parentage using a stack. It also checks heading levels, segment roles, reserved/generated attribution, omission subtrees, hash records, and Unicode codepoint offsets.

## Results

| Source | Original segments | Generated segments | Rendered blocks | Heading levels | Result |
|---|---:|---:|---:|---:|---|
| r01_c252 old | 58 | 219 | 107 | 5 | pass |
| r01_c252 new | 55 | 199 | 98 | 3 | pass |
| r02_c224 old | 66 | 225 | 110 | 5 | pass |
| r02_c224 new | 66 | 225 | 110 | 5 | pass |
| r03_c281 old | 83 | 290 | 142 | 6 | pass |
| r03_c281 new | 101 | 342 | 168 | 6 | pass |

The checks found exact source wording, one-to-one source segment paths, preserved block ancestry and heading levels, accurate omission records, and exact canonical offset slices. Rejoining all segments with two LF characters and one final LF reproduces each saved text file. Each pair embeds that same text. Recorded raw XML, extraction and text hashes agree with the artifacts; manifest extraction metadata agrees with the extraction record.

## Source-specific checks

- C-252 old retains its Definition container, children/enfants wording, four amendment containers, and both level-3 headings within their original amendments. New retains its two amendment containers and nested section/paragraph hierarchy.
- C-224 old/new omit only the empty Text in the first preamble provision; the nonempty Preamble marginal note and following eight recitals plus enacting formula remain. Identification placeholders are covered by metadata omission records.
- C-224 definition text, language terms, section labels, subsection hierarchy and six paragraph labels survive once in their original order.
- C-281 preserves explicit Enacts, amendment containment under outer sections/subsections, five new subparagraphs and subsection (6) definition wording. Its definitions count is the number of Definition XML elements, not a legal count of defined concepts.
- All eight old C-281 inline Ins spans remain in their surrounding exact source wording, without becoming duplicate independent source segments. Nested HistoricalNote and inline defined-term text likewise remain once.
- All reserved XML context markers are typed structure, generated=true, reference existing source_xml_path values, and occupy separately attributable canonical ranges. No original source string in these six snapshots contains the reserved marker prefix.

## SHA-256 evidence

Inventory: `b944cd95960ff83cfb002e4718279b65316343170fcabdbc43f6af934eaa8dea`.

| Source | Raw XML | Extraction JSON | Canonical UTF-8 text |
|---|---|---|---|
| r01_c252 old | `6bb12992cbbf517ca622c9efa4e1bdcbba90d595e2bf94263ff04c813c6396f1` | `eb964f0e1ff9edaafcf4092d2a86d372a4474a85eb789f2599730012956b7442` | `ef0dfa410e0ce16dbd8e349211559b4d84e4e656afdabc4af1f8d4d79568f7e2` |
| r01_c252 new | `4aec7b4d1f729afaceef26b8092d0e1fd2a885eae91b20814c1d12d07781e3a7` | `a44009e756f742f5987a65ffbcf658de6e69d876dea561ecf46a15b755ed41b8` | `30b6c49d62bea5ae6f6290f90168bd3ceda0b9aca5fb8686601d25bba4322d7a` |
| r02_c224 old | `7524d0e42af9c3da7319e7419469b8192716dcaa6ceb3974b8f2bc1cb20dec0b` | `310723a3f0b5d7a4c4c00108fba8754b75a0ab30feed437cfb858527d93ef045` | `ffd606c34dda692d481c0dec8f4aac0afb1b15d5ffe46572d500849cb0d722a8` |
| r02_c224 new | `d0c2372fea49a50d7c7e5b188285596d121ec9611c4279f107b4287cd4350277` | `228bff25a2d545ef677e12cf707f5866e91bce7b228445d8b40bea14738757f6` | `3158c2e43b74058ebb8cb49fb5f5502685ff328c0816c836a0b221604a10f258` |
| r03_c281 old | `b74052546f1589adb338eabc3a791de920c7de13f3fe397c3a6c1c4d106b3a1b` | `0ee7da36cfd6819ec03ed39d4b666b913444851513bc65c8a47860ce377bdb6a` | `8390521d4458d41589052e9a730e95f906ecf2e65d8eef88b7c9f898197aed6b` |
| r03_c281 new | `53bacc9f7eb79c40a39c166a9f93679bf280a579e80d8d2fcd5ab1718eb122f8` | `83591bc945f6004a81419e59a7b545ecb2c9eb5c02a4d81c652867dc410d329e` | `c7ae358abc986e7aac516a2744108951b0af94cb5251bcd1fb81c04c69288b86` |

The JSON review also records raw pair-file and bundle-manifest hashes. The manifest's pair digest uses compact, sorted-key UTF-8 JSON without a final LF, so it is recorded separately from the raw pair-file hash.

## Limits of the result

- The complete claim is supported for the declared title, substantive introduction and legislative body in these six development snapshots, with the listed metadata/empty-text omissions. It is not a claim of verbatim full XML or page-layout reproduction.
- The rendered block tree is preserved; inline formatting/annotation element identities and source attributes other than Heading.level are not separately encoded in canonical markers. Their text is preserved exactly and the original XML remains the source of those annotations.
- These are development observations only, not held-out evaluation evidence, semantic/legal ground truth, legal advice, or a model-accuracy measurement.
- The six snapshots contain no schedule, table, deletion, image or formula structures requiring unsupported-shape rejection; fail-closed behavior for such inputs and reserved-prefix collision handling were not tested in this review.
- The review verifies recorded bytes and output consistency, not publisher authenticity, recorded retrieval times, current consolidated law, or commencement.
- Only the supplied review bundles were inspected. A later execution is equivalent only if source, extraction and text hashes match; a different manifest creation timestamp alone need not change those artifacts.

## Read-only comparison with a later development run

The original review remains bound to `out/xml-profile-review-1-1`. The independent checker can examine the same six development snapshots under another bundle root and compare source, extraction and text hashes with this review without rewriting it:

```bash
python benchmarks/extraction-2026-12-02/retention_review/check_development_retention.py \
  --bundle-root <final-development-bundle-root> \
  --compare-baseline benchmarks/extraction-2026-12-02/retention_review/development-review.json
```
