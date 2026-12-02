# Independent evaluation source-retention review

**No concrete source-retention gap was detected in the four XML outputs from
the two successfully extracted evaluation pairs.** The other four selected
pairs were rejected by extraction and receive no retention pass. This is a
bounded assistant review of retained source fidelity, not a legal review,
semantic model benchmark or attack-resistance percentage.

## Source-first procedure

The reviewer initially read only the frozen selection and protocol. After the
root worker confirmed that source retrieval followed the execution freeze, the
reviewer inventoried all twelve evaluation XML documents and bound each to its
source manifest, original bytes and hashes. The inventory stores every element
once, with attributes, parent path, source order and ordered direct text/child
slots. It does not derive expected source content from extraction output.

The source-only builder uses a bounded Expat reader, rejects DTDs, entity
declarations, external entities and processing instructions, and imports no
Government Watch production modules. XML-decoded text includes ordinary XML
newline and entity handling.

The inventory was sealed before extraction-output access:

- File: [evaluation-source-inventory.json](evaluation-source-inventory.json).
- SHA-256: `d099fff14dd12aced0123f34772d581cf48b9de32bd47323a3bc3a3fc7506d1a`.
- Size: 460,499 bytes.
- Committed seal: `b7458feb1639066bc7ff4d1ac1816686d1a16d36`.
- Frozen execution: `076350824f9cc6f58cb03e4a677126856793330d`.

Only after acknowledgement of that committed seal did the reviewer read the
six outcomes and successful bundles. The reviewer did not read or import the
production parser or acquisition implementation. This chronology is a recorded
procedural declaration; it does not authenticate an independent human identity.

## All selected pairs remain visible

Both publications were retrieved for every selected pair. These statuses are
the frozen profile 1.1 outcomes, not revised attempts.

| Pair | Profile 1.1 result | Retention judgment |
| --- | --- | --- |
| C-226, first reading to assent | Rejected: unsupported attribute. | Unscored; no complete accepted bundle. |
| C-228, first reading to assent | Rejected: unsupported attribute. | Unscored; no complete accepted bundle. |
| C-244, first reading to assent | Available. | Both XML outputs pass the bounded retention checks. |
| C-284, first to third reading | Available. | Both XML outputs pass the bounded retention checks. |
| C-295, first to third reading | Rejected: unsupported parent-child structure. | Unscored; no complete accepted bundle. |
| C-321, first to third reading | Rejected: HTML and XML titles disagree. | Unscored; no complete accepted bundle. |

The source inventory independently confirms the C-321 title discrepancy in the
first publication: its XML long title refers to “health care professionals,”
while the HTML discovery record uses “persons who provide health services.” The
later XML long title agrees with the latter wording. This observation does not
override the frozen acquisition rejection. The other rejection reasons are
reported exactly at the level retained by the benchmark; this review does not
claim to have diagnosed every unsupported feature in those documents.

## Successful outputs checked

| Output | Original-wording segments | Source characters | Generated segments | Heading levels |
| --- | ---: | ---: | ---: | ---: |
| C-244 first reading | 28 | 2,427 | 107 | 1 |
| C-244 assent | 27 | 2,172 | 103 | 1 |
| C-284 first reading | 57 | 4,094 | 190 | 4 |
| C-284 third reading | 57 | 4,427 | 190 | 4 |
| **Total** | **169** | **13,120** | **590** | **10** |

Every original-wording segment equals the corresponding logical XML subtree
text, including inline adjacency, whitespace and Unicode characters. Source
paths appear once and follow source order. Every direct XML character-data slot
is accounted for exactly once as retained wording, declared publication metadata
or structural whitespace. No operative or introductory wording is excused merely
because the parser claims to omit it.

The expected visible block context is derived independently from each source
block's actual parent chain. Generated begin/end markers reproduce that complete
ancestry, name the correct XML role, and nest correctly. Every rendered heading
has its original level represented once. Generated context remains marked as
generated, and original wording remains separately typed.

Segment offsets reproduce exact canonical slices. The entire canonical text is
accounted for by segments and declared separators. Raw-source hashes, source
URLs and retrieval metadata, extraction hashes, pair text, manifest metadata
and retained outcome file inventories agree. The JSON record contains all
per-document checks, character accounting and omission paths.

## Reproduce without rewriting evidence

From the repository root:

```sh
python benchmarks/extraction-2026-12-02/retention_review/evaluation_verify_retention.py
```

The default command is read-only. It checks the fixed source-inventory SHA,
recomputes that inventory from all retained evaluation sources, verifies the
original builder hash, checks all six outcome/status records, and independently
rechecks the successful outputs. It compares the result with
[evaluation-review.json](evaluation-review.json). Network connection and DNS
calls are denied; no model calls occur. An optional `--write-new` records a new
observation only at a nonexisting filename.

## Limits

Only two of six selected pairs reached this retention review. Their successful
checks do not make the four rejected pairs supported, nor establish a general
coverage rate for a representative population. Inline annotation identities
and non-heading XML attributes are retained in source/inventory records but are
not separately encoded in canonical text. This review checks exact logical
wording, rendered block roles and hierarchy; it does not claim that every XML
feature or page-layout property is reproduced.

These positive source fixtures do not test malicious-input rejection or prove
that a model will interpret the preserved distinctions correctly. No production
model API, independent human/legal validation, publisher-signature verification
or authenticated retrieval-time verification is part of this review.
