# Extraction profile 1.3 results

December 2, 2026 (America/Halifax) · Government Watch `0.6.0a1`

**Profile 1.3 recovers all three retained development pairs. The fresh
evaluation remains 2/6 under both profiles 1.2 and 1.3.** C-242 and C-282
reconstruct; four selected later-publication requests returned HTTP 302,
leaving incomplete source pairs. There were no parser rejections among the two
complete fresh pairs. Every selection remains counted, and this sample
demonstrates no coverage improvement over profile 1.2.

The [summary](summary.json), [run record](run.json), [selection](selection.json)
and [protocol](PROTOCOL.md) retain the full accounting. No model API calls,
deployment or new legislative findings were generated. This report measures
extraction availability and source consistency. Separate development and fresh
source-first retention reviews are complete within the scopes below.

## Coverage and denominator

All nine pairs select English House-origin publications from Parliament 44,
session 1, comparing first-reading with third-reading publication slots.

| Split | Selected pairs | Complete source pairs | Profile 1.2 available | Profile 1.3 available |
| --- | ---: | ---: | ---: | ---: |
| Known failures used for development | 3 | 3 | 0/3 | 3/3 |
| New evaluation after freeze | 6 | 2 | 2/6 | 2/6 |

“Available” requires both publications to produce a checked extraction bundle.
“Rejected” records an extraction or validation boundary. “Unavailable” means
that two complete publication sources were not retained. None is a no-change
finding or a determination of legal effect. The purposive sample is small and
not a representative coverage estimate; development and fresh counts are kept
separate.

### Development recovery

| Pair | Profile 1.2 first blocker | Profile 1.3 |
| --- | --- | --- |
| [C-241](results/r01_c241/outcome.json) | Unsupported paragraph marginal-note child | Available |
| [C-291](results/r02_c291/outcome.json) | Unsupported defined term in marginal note | Available |
| [C-320](results/r03_c320/outcome.json) | Unsupported external-reference value `standard` | Available |

These cases reuse **12 original HTML/XML files**, with zero fresh development
requests. Their later inline and nested-amendment blockers also informed the
implementation. Recovery does not change their original profile 1.2 outcomes
or turn them into fresh evaluation evidence.

### Fresh evaluation

| Pair | Profile 1.2 | Profile 1.3 | Acquisition outcome |
| --- | --- | --- | --- |
| [C-219](results/e01_c219/outcome.json) | Unavailable | Unavailable | Earlier HTML/XML retained; later request HTTP 302 |
| [C-223](results/e02_c223/outcome.json) | Unavailable | Unavailable | Earlier HTML/XML retained; later request HTTP 302 |
| [C-242](results/e03_c242/outcome.json) | Available | Available | Both publications retained |
| [C-277](results/e04_c277/outcome.json) | Unavailable | Unavailable | Earlier HTML/XML retained; later request HTTP 302 |
| [C-282](results/e05_c282/outcome.json) | Available | Available | Both publications retained |
| [C-323](results/e06_c323/outcome.json) | Unavailable | Unavailable | Earlier HTML/XML retained; later request HTTP 302 |

The fixed list preceded availability lookup and retrieval. Acquisition made
**20 fresh requests** and retained **16 source files**: eight HTML and eight
XML documents. No redirects, retries or replacement selections were used.
The four HTTP responses establish failure under this acquisition policy;
their status alone does not establish publication absence. No partial old-side
source is counted as a complete pair. Across both splits, **28 source files**
are retained, excluding duplicated files inside reconstructed bundles.

## What profile 1.3 preserves

The [XML contract](../../docs/XML_EXTRACTION.md) adds bounded support for a
single leading paragraph marginal note, defined terms inside marginal notes,
insertion markup inside defined terms and definition references, external
reference type `standard`, and one trailing amendment container inside a
paragraph. Required label/text order and amendment scope remain explicit;
duplicate or misplaced notes, mixed amendment/subparagraph suffixes, unknown
values and unsupported nesting reject.

Each decoded source block remains one unchanged, contiguous segment. Separate
generated inline annotations retain the element name, block-local ordinal,
parent ordinal, exact half-open Unicode-code-point span and checked attributes.
Their spans are relative to the source block; ordinary segment offsets locate
the generated marker in canonical text. This distinguishes repeated terms,
definitions from references, nested from adjacent insertions and reference
types without breaking wording adjacency.

Generated block-attribute records retain insertion and other checked source
annotations. Complete block boundaries retain the conditional paragraph around
C-320's nested replacement. These markers describe XML context; they do not
classify every formatting annotation as a substantive legislative change.
They count toward the existing 100,000-character canonical limit. Profiles
1.0–1.2 retain their historical representations and outcomes.

## Freeze and source ordering

| Checkpoint | Git revision |
| --- | --- |
| Previous merged baseline | `e9c19efec10aff0d03888ab35b5dc976cc0ee1f6` |
| Fixed selection | `d0c2c390d0ce40d85eb065d6a262933b5706ea76` |
| Development source inventory seal | `9be175568d131b06b591d54778d5000db300cae6` |
| Frozen runtime and runners | `6c6a3ebb91905bcb731117953cfff2d5b6a03a68` |
| Committed execution freeze | `1f526941beb16be838c281827e0bd6759a3c45cd` |
| Fresh source checkpoint | `bb9d052e913b17d281053cf9755e64d39c7aabfd` |
| Fresh inventory seal before evaluation | `26d1f6203a4bdb5370d9bcfe9396d84678158fa5` |

The [execution record](execution.json) binds committed runtime, packaged
resources, runners and review records. Its freeze timestamp is
`2026-12-03T01:44:28.960314+00:00`, still December 2 in Halifax. The committed
freeze precedes fresh retrieval; the fresh inventory was sealed before
extraction-output review. Protected code was not tuned after fresh results.

Both profiles execute as conventions in the same frozen new runtime. Separate
historical replay checks previous releases at preserved revisions. Git ancestry,
hashes, import-location checks and recorded chronological ordering establish
consistency within this environment; they do not authenticate clocks,
publisher signatures, dependencies or external network events.

## Separate source-first retention review

### Completed development review

The [final development review](retention_review/development-final-review.md)
binds the frozen output artifacts to the source requirements sealed before
output inspection. Its standard-library verifier does not import production
parsing code. No discrepancy was found within the stated substantive projection.

| Reviewed development evidence | Count |
| --- | ---: |
| XML documents / exact source blocks | 6 / 400 |
| Included direct text/tail occurrences checked exactly | 650/650 |
| Rendered structural nodes | 706 |
| Inline annotations / inline attributes | 137 / 39 |
| Rendered block attributes | 65 |

The review checks occurrence-specific wording, complete ancestry and order,
note ownership, conditional amendment scope, annotation spans, title provenance,
canonical offsets and source/output hashes. It separately accounts for
publication metadata: 108 elements, 69 direct text slots and 45 attributes are
retained in raw XML and explicitly outside the substantive projection. It does
not claim every XML slot appears in canonical text.

All **10 reviewer mutation checks** detected their intended loss or association
change after bypassing ordinary serialized-file/hash gates. These exercise the
reviewer's semantic projection checks, not ten additional production attacks.
This remains procedurally separate assistant review, without independent human
or legal qualification.

### Completed fresh-output retention review

The [independent fresh review](retention_review/evaluation-review.md) passes
**4,396 source-bound checks with zero failures** and reproduces its JSON and
Markdown reports byte-for-byte. It derives expectations from the sealed source
inventory using only standard-library logic, without production parser imports.

The [fresh source inventory](retention_review/evaluation-source-notes.md)
covers all eight retained XMLs and eight HTML files, including incomplete pairs:
**1,388 XML elements, 1,106 direct text/tail slots and 218 attributes**. Successful
pair retention passes for C-242 and C-282; the four unavailable pairs remain
null/unscored. No first reading alone is treated as a successful pair.

| Reviewed fresh evidence, across four source versions | Count |
| --- | ---: |
| Exact canonical reading blocks | 100/100 |
| Structural block elements with full ancestry | 176/176 |
| Inline annotations with correct ownership, roles and spans | 28/28 |
| Canonical segments with checked offsets and hashes | 509/509 |
| Marginal notes / heading scopes / amendment containers | 20 / 8 / 6 |
| Unexplained non-whitespace omissions | 0 |

The review distinguishes **146** non-whitespace source occurrences retained
exactly in canonical text from **46** metadata occurrences retained only in raw
XML. Of 63 source attributes, 33 appear in canonical annotations and 30 belong
to archived metadata/root identity. Archive recoverability is not counted as
canonical retention. C-242's discovery title and publication long title retain
their separate provenance, and C-282's stable operative wording retains
distinct source annotations and surrounding structure.

The inventoried cohort contains **no amendment container under a conditional
ancestor**. C-242 has conditional wording in a section without such a container.
Consequently this evaluation supplies no fresh source opportunity to qualify
conditional amendment-container scope. The complete pairs also have no nested
inline wrappers, paragraph marginal notes, defined-term annotations, `Ins`
elements or `SectionPiece` blocks. Partial-source inventories cannot qualify
these complex forms as successfully extracted pairs. All such zero-opportunity
features remain explicitly unexercised in the fresh retention review.

## Bounded security findings

The [separate review](security_review/README.md) found two intermediate harness
gaps and independently replayed their pre-freeze repairs. Failed or missing
attempts previously allowed insufficient execution chronology checks; complete
fresh sources could also declare zero fresh requests. The revised harness
checks freeze/attempt/execution ordering, including failures, and binds request
counts to retained publication records. These are record-consistency checks.

The retained [observations](security_review/results.json) contain **38 parser
controls, 12 harness before/after controls and two import-origin controls**.
The harness set includes nine repaired rejections and three valid controls.
The import controls check loaded-module location agreement; they do not claim
a full external shadow-package execution test. No concrete parser defect was
found within the 38 controls.

Parser controls include wording, annotation and scope distinctions, malformed
new forms and marker impersonation. Default boundary checks cover raw XML at
2,000,000/2,000,001 bytes, depth 64/65 and canonical text at
100,000/100,001 code points. The 50,000/50,001-element observation concerns
tree construction, not a full 50,000-annotation extraction. Three bounded
scaling inputs show linear counted visits for 100/200/400 insertion pairs.
These mixed positive/negative observations are not an attack-resistance rate.

## C-318 availability investigation

The [separate diagnostic](availability_c318/README.md) made four direct official
requests and retained four complete response bodies. A fresh third-reading
request again returned HTTP 302; the newly retained target was Parliament's
`/ErrorPage/Default.aspx` route, and no redirect was followed. The earlier HTML
matched the old snapshot byte-for-byte and advertised only first reading.
Official LEGISinfo HTML/JSON also listed one first-reading publication and
recorded third reading as not completed, with the order discharged on
April 30, 2024.

Together, those retained observations support unavailability on the inspected
official surfaces. They do not prove absence from every possible archive. The
new redirect target is a fresh observation, not recovered evidence from the
old response. C-318's previous unavailable result and six-case denominator
remain unchanged; this diagnostic has no score in the new evaluation and
changes no production redirect policy.

## Replay, preservation and acceptance

**312 offline tests pass locally.** The new verifier checks **nine pairs,
18 profile outcomes, 28 source files and seven successful bundles**. Those seven
bundles are three development bundles plus two fresh pairs under both profiles;
they are not seven independent source-pair successes.

The preserved-history wrapper checks **535 unchanged files** and reconstructs
**13 saved historical bundles**, while replaying the profile 1.2 benchmark and
its bound security record at the preserved baseline. A separate historical
wrapper replays profile 1.1 at its original revision. Both previous fresh
evaluation scores remain **2/6**. The original analysis-pilot records also
remain unchanged.

```sh
python -m unittest discover -s tests -v
python scripts/verify_extraction_v13.py
python scripts/verify_preserved_extraction.py
python scripts/verify_historical_extraction.py
python benchmarks/extraction-1.3-2026-12-02/retention_review/verify_retention.py --mutation-checks
python benchmarks/extraction-1.3-2026-12-02/retention_review/evaluation_review.py verify-review
python benchmarks/extraction-1.3-2026-12-02/security_review/reproduce_v13_security.py
python benchmarks/extraction-1.3-2026-12-02/availability_c318/verify_diagnostic.py
```

Replay uses complete local Git history and retained bytes, without network or
model calls. The source-retention reports provide their separate replay
procedures. Python 3.11–3.13 CI passed at both the frozen runtime and retained
outcome checkpoints. The completed fresh review is included in subsequent CI;
final branch and merge checks are linked from
[PR #6](https://github.com/Bropdrop/Government-Watch-/pull/6). Acceptance requires
all gates at the final branch commit before merge. Local success or workflow
configuration alone does not establish remote success.

This remains a developer alpha. Semantic precision/recall, independent human
accuracy, legal effect, current law, publisher authentication, hosted-service
security and general adversarial safety remain unestablished. Development
recovery improves the documented supported grammar; the unchanged fresh 2/6
result provides no broader coverage claim.
