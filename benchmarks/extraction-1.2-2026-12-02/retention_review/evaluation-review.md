# Profile 1.2: independent evaluation retention review

**Two of six selected pairs have successful extraction and pass this source-retention review.** Three pairs were rejected and one was unavailable; those four pairs remain unscored. Both profiles 1.1 and 1.2 extracted the same two pairs in this fresh evaluation.

The source-only inventory was sealed before output access, then committed before comparison. This is an independently executed assistant review, not independent human qualification.

| Bill | Profile 1.1 | Profile 1.2 | Retention review |
|---|---|---|---|
| C-241 | rejected | rejected | Unscored |
| C-275 | available | available | Pass: both publications |
| C-280 | available | available | Pass: both publications |
| C-291 | rejected | rejected | Unscored |
| C-318 | unavailable | unavailable | Unscored |
| C-320 | rejected | rejected | Unscored |

## What was checked

The four successful publications contain 463 XML elements. The comparison checks all 206 source-text segments (18,451 code points), all 336 rendered blocks, all 680 generated structural segments, and 8 heading-level markers. Expected events come from the sealed source tree. Exact event equality checks wording, inline adjacency, source roles, order, complete ancestry, generated attribution and offsets; the complete canonical text and separators are then compared byte-for-byte.

Every source element is accounted for exactly once as a rendered block, inline content, or an explicitly listed publication-metadata omission. The checker also binds raw sources and acquisition records, bundle inventories, canonical hashes, pair text and identity, XML stage/date metadata, recorded outcomes, and the six-case summary denominator.

Publication titles are checked against both original HTML contexts and XML Identification/LongTitle using only whitespace collapse and U+2019-to-ASCII-apostrophe normalization. Source strings remain exact. For C-280 the general display title differs from the publication long title; the two remain separately represented. All successful examples use the named cover/body title selectors.

## Unscored cases

- **C-241:** Official bill XML: unsupported parent-child structure; extraction stopped to avoid losing content
- **C-291:** Official bill XML: unsupported parent-child structure; extraction stopped to avoid losing content
- **C-318:** Selected pair lacks two complete retained publication sources.
- **C-320:** Official bill XML: unsupported attribute value or publication stage

C-318's later-publication request returned HTTP 302 and was refused without following the redirect. Its retained first-reading HTML/XML remain in the inventory; no replacement case was used.

## Bounds of the result

- Source facts were inventoried before output access and committed before comparison; this is procedural assistant separation, not independent human qualification.
- The six identifiers form a small purposive sample, not a representative or randomly sampled benchmark.
- Only four successful profile 1.2 publications receive source-retention review. Rejected and unavailable pairs receive null, not a retention pass or a no-change conclusion.
- Profile 1.1 outcomes and bundle bytes are bound for denominator consistency; this review does not separately score their source retention.
- No ContinuedDefinition or Clause occurs in any of the eleven fresh XML sources. Neither form receives independent fresh-source qualification here.
- All four successful publications use named title selectors. The fresh retention passes do not qualify the legacy title-table path.
- Exact wording means XML-decoded logical text; publication metadata omissions are explicit. No claim is made about page layout, visual emphasis or browser visibility.
- The checker makes no network or model calls and imports no production code. It verifies retained consistency, not current law, legal effect, retrieval authenticity, semantic accuracy or a general adversarial resistance rate.
- Git commit identifiers and retrieval timestamps are recorded procedural evidence; this independent checker does not authenticate those events or re-run the protected production extractor.

## Reproduce without writes

```sh
python -B benchmarks/extraction-1.2-2026-12-02/retention_review/evaluation_verify_retention.py
```

Default replay rejects filesystem writes and network/process activity. It regenerates the review in memory and checks the retained JSON and Markdown; report creation requires the explicit initial `--write-review` option and exclusive new-file creation.

Source inventory SHA-256: `b24125989c849fb741c6fb382b713a8c92496521963d0ec6aba233ef73fcd53d`.

Inventory commit as reported before output authorization: `7f8bd36733f6fd5c57cb6591b5f2c871d1905c79`.

Review recorded at: `2026-12-02T19:36:34.878002+00:00`.
