# Independent profile 1.2 development source-retention review

**No concrete retention defect was detected in the eight reviewed development
outputs within the stated scope.** All four selected development pairs have
complete profile 1.2 bundles; their retained profile 1.1 outcomes remain rejected.
This is an assistant source-fidelity review, not independent human/legal
validation, a semantic accuracy measurement or an attack-resistance rate.

## Source-first record

The reviewer first read only the eight original XML/HTML snapshots and their
acquisition manifests for C-226, C-228, C-295 and C-321. An independent bounded
Expat reader inventoried every XML element, attribute, parent relationship,
source-order position and direct text/child slot. It also recorded the source
context of Clause and ContinuedDefinition elements. A separate HTMLParser
recorded lexical context for named long-title nodes. No Government Watch
production module is imported by either inventory or retention checker.

The inventory was sealed before extraction-output access:

- [development-source-inventory.json](development-source-inventory.json)
- SHA-256: `c55853abefd65b3b3c762eb82ac7902e6a573e9d3febc4650e3cd706114410b6`
- Size: 782,599 bytes; eight XMLs containing 1,041 elements.
- Seal commit: `e7c76fe1df16b6fa858e7be8a1be580d24b1f689`.

After the seal was committed, the reviewer was authorized to inspect only the
exploratory development bundles at `out/xml12-development-review/`, their
outcomes and the new corpus's copied source manifests. Before opening those
outputs, the reviewer independently located the two legacy HTML title pairs
using the XML source long titles and then inspected their English table rows,
publication containers and preceding bill labels. These legacy title contexts
were not enumerated as named nodes in the original inventory; their original
HTML bytes and hashes were already sealed. The inventory was not rewritten.

The reviewer had task context and the stated representation requirements. No
profile 1.2 production code, tests, security reviews or additional evaluation
sources were read during this review. This records procedural separation; it
does not establish complete contextual blindness or an authenticated human
reviewer identity.

## Measurements

| Source publication | Source segments | Source characters | Generated segments | Heading levels | Clause blocks | Continuation relations |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| C-226 first reading | 57 | 4,572 | 190 | 4 | 0 | 0 |
| C-226 assent | 57 | 4,572 | 190 | 4 | 0 | 0 |
| C-228 first reading | 104 | 9,190 | 367 | 5 | 8 | 0 |
| C-228 assent | 91 | 7,578 | 327 | 5 | 8 | 0 |
| C-295 first reading | 60 | 4,833 | 214 | 1 | 0 | 1 |
| C-295 third reading | 54 | 4,799 | 194 | 2 | 0 | 0 |
| C-321 first reading | 15 | 1,389 | 63 | 1 | 0 | 0 |
| C-321 third reading | 15 | 1,495 | 63 | 1 | 0 | 0 |
| **Total** | **453** | **38,428** | **1,608** | **23** | **16** | **1** |

Every source segment equals its corresponding logical XML text exactly,
including inline adjacency, whitespace and Unicode characters. Source blocks
occur once and in original order. Every direct XML character-data slot is
accounted for as retained wording, identified publication metadata or structural
whitespace. Omission permissions are derived from the source scope rather than
accepted solely from the parser's omission list.

Generated begin/end markers preserve every rendered source block's actual XML
ancestor chain and role. Heading markers reproduce the source levels. Original
wording remains separately typed. Segment offsets reproduce the exact canonical
slices, and the entire canonical text is accounted for by segments and the
declared separators.

### Continued definition

The first C-295 source places ContinuedDefinition immediately after
Definition[2] in the same SectionPiece. The independently inventoried English
defined term is `manager`. The continuation retains exactly:

> It does not include a person who is employed on a casual basis. (gérant)

The generated `definition_continuation` marker occurs immediately inside that
ContinuedDefinition block and its `continues_xml_path` points to the preceding
Definition[2]. The target definition has already closed in source order. The
relation is checked against the source sibling order, not accepted merely
because the output supplies a target path. The negation and limiting wording
remain original source text; the relation marker remains generated context.

### Publication-title evidence

All eight cover/body title pairs bind to the retained HTML and XML long titles.
Six publications use named `en-LongTitle-cover-mem` and `en-LongTitle-body`
markers. The two old C-226/C-228 publications use the independently observed
English table layout with a preceding `BILL C-…` label. Modern cover titles are
bound to their containing label node, and modern body titles to the preceding
label row. Assent labels agree with the XML chapter number.

The checker confirms exact decoded HTML title text, lexical source paths,
publication-container ancestry, namespace context and observed language context.
Only whitespace collapse and U+2019-to-ASCII-apostrophe normalization are used
when comparing HTML titles to XML. The HTML and XML source strings themselves
remain unchanged. This accounts for the apostrophe typography difference in
both C-228 publications.

The old C-321 display title retains the newer “persons who provide health
services” wording. Its selected publication cover/body titles and XML retain
“health care professionals.” The discovery record preserves both title layers,
and the selected publication title supplies the cross-source match. This
observation does not establish why the website presents different title layers.

## Bound records and replay

[development-review.json](development-review.json) records source, extraction,
canonical-text and complete discovery hashes, per-document checks, title paths,
continuation context, omissions and source-character accounting. It also binds
the original exploratory outcome, bundle manifest and copied source manifest.
All bundle file inventories and manifest/pair hashes reconcile with those
outcomes. Copied sources match the original sealed bytes and retrieval metadata.

The original exploratory review remains immutable. Once the final development
results exist, the default read-only CI command is:

```sh
python benchmarks/extraction-1.2-2026-12-02/retention_review/development_verify_retention.py
```

To recheck the original exploratory bundles:

```sh
python benchmarks/extraction-1.2-2026-12-02/retention_review/development_verify_retention.py \
  --bundle-root out/xml12-development-review
```

The checker recomputes the sealed source inventory and verifies its original
builder hash. For either bundle root it independently rechecks the full source
retention measurements and each run's own outcome/manifest bindings. Source,
extraction, canonical-text and discovery hashes must equal the original review.
Run-specific timestamps and outcome hashes are not rewritten into the original
record. Network connection and resolution calls are denied, and no model calls
occur. Default replay makes no writes.

The source inventory replay, fresh exploratory measurement and bound exploratory
replay all passed. The final-result comparison is available through the same
command; its later execution should be reported separately from this original
observation.

## Limits

These development sources informed the implementation. A retention pass here
does not estimate coverage on new sources. Inline annotation identities and
XML attributes other than heading levels are retained in the source inventory
but are not separately represented as canonical markers. Exact wording,
rendered roles and ancestry, and the observed continuation association do not
establish legal interpretation, current law or model accuracy.

HTML context is lexical parser evidence rather than a browser layout or
visibility proof. These positive source checks do not test the complete
malicious-input rejection policy or publisher authentication. No production
model API, independent human/legal qualification or authenticated retrieval-time
verification is included.
