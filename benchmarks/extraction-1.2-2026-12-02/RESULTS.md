# Extraction profile 1.2 results

December 2, 2026 · Government Watch `0.5.0a1`

**Profile 1.2 recovers all four development pairs, but the six new evaluation
pairs show no coverage increase: both profiles reconstruct 2/6.** Three new
pairs are rejected for unsupported XML and one is unavailable after an HTTP 302
response. Every selected pair remains counted. This is an extraction and source
consistency benchmark; no model API calls or new legislative findings were
generated.

The [summary](summary.json), [run record](run.json), [selection](selection.json)
and [protocol](PROTOCOL.md) retain the complete result and its declared scope.
The original [profile 1.1 benchmark](../extraction-2026-12-02/RESULTS.md) remains
unchanged, including its original 2/6 additional-pair outcome.

## Coverage

| Split | Selected pairs | Complete sources | Profile 1.1 available | Profile 1.2 available |
| --- | ---: | ---: | ---: | ---: |
| Development recovery | 4 | 4 | 0/4 | 4/4 |
| New evaluation after freeze | 6 | 5 | 2/6 | 2/6 |

For each profile, the new split contains two available pairs, three rejected
pairs and one unavailable pair. The denominator remains six, including the
failed source request. The development and evaluation denominators are not
pooled to claim performance on new sources. This small, purposive selection is
not a representative coverage estimate or a claim that model training excluded
the selected documents.

“Available” means that both selected source publications produced a checked
extraction bundle. “Rejected” means that retained sources encountered a parser
or cross-source validation boundary. “Unavailable” means that two complete
publication sources were not retained. None of these statuses means that the
bill has no substantive changes, has become law or has a particular legal effect.

### Development recovery

These four pairs were the failures in the preceding milestone. Both publications
and their original retrieval records were copied byte-for-byte into this corpus:
**16 retained HTML/XML files and zero new requests**. They informed development
and cannot serve as fresh evaluation evidence.

| Pair | Selected publications | Profile 1.1 first stopping condition | Profile 1.2 |
| --- | --- | --- | --- |
| [C-226](results/r01_c226/outcome.json) | First reading → royal assent | Unsupported attribute | Available |
| [C-228](results/r02_c228/outcome.json) | First reading → royal assent | Unsupported attribute | Available |
| [C-295](results/r03_c295/outcome.json) | First reading → third reading | Unsupported parent-child structure | Available |
| [C-321](results/r04_c321/outcome.json) | First reading → third reading | HTML/XML bill titles disagree | Available |

The recovery adds bounded presentation/inline forms, amendment fragments and
continued definitions, and uses selected-publication title evidence rather than
requiring its wording to equal the page's general display title. The broader
historical failure diagnoses remain in the
[preceding corpus](../extraction-2026-12-02/failure_diagnosis.md); its original
outcomes were not edited.

### New six-pair evaluation

All selections are English House-origin bills from Parliament 44, session 1,
comparing the `first-reading` and `third-reading` publication slots. They were
fixed before retrieval or inspection. Availability was not assumed and no
replacement was allowed.

| Pair | Profile 1.1 | Profile 1.2 | Recorded first stopping condition |
| --- | --- | --- | --- |
| [C-241](results/e01_c241/outcome.json) | Rejected | Rejected | 1.1: unsupported attribute. 1.2: unsupported parent-child structure. |
| [C-275](results/e02_c275/outcome.json) | Available | Available | None. |
| [C-280](results/e03_c280/outcome.json) | Available | Available | None. |
| [C-291](results/e04_c291/outcome.json) | Rejected | Rejected | Both: unsupported parent-child structure. |
| [C-318](results/e05_c318/outcome.json) | Unavailable | Unavailable | Later-publication request returned HTTP 302; redirects and retries were disabled. |
| [C-320](results/e06_c320/outcome.json) | Rejected | Rejected | 1.1: unsupported parent-child structure. 1.2: unsupported attribute value or publication stage. |

The final column preserves the parser's generic first error. The subsequent
[read-only diagnosis](FAILURE_DIAGNOSIS.md) identifies C-241's first profile 1.2
blocker as `Paragraph→MarginalNote`, C-291's as `MarginalNote→DefinedTermEn` and
C-320's as `XRefExternal reference-type="standard"`. The C-320 failure is an
attribute value, not a detected publication-stage mismatch. Later unsupported
inline/amendment forms and paragraph-order constraints are recorded in the
[diagnostic JSON](failure_diagnosis.json). That review neither changes outcomes
nor promises that handling one blocker would make a whole pair pass.

Acquisition made **23 fresh requests** and retained **22 source files**: five
complete bill pairs (ten publications) plus C-318's earlier publication,
totalling eleven HTML files and eleven XML files.
The [C-318 manifest](evaluation_sources/e05_c318/manifest.json) retains the
failed later request. Its HTTP 302 response establishes only that this attempt
did not yield the requested source under the client's no-redirect policy; it
does not prove that the publication is absent. Extraction and verification then
used saved bytes with zero network calls. The accepted C-275 and C-280 documents
have identical canonical-text hashes under the two profiles.

## Frozen execution and record boundaries

| Record | Git revision |
| --- | --- |
| Baseline, profile 1.1 milestone | `9f05c570c2bba4ab50260c643ad5cb3c754dfc48` |
| Fixed selection | `b4dd86f5690af830bca051240f45cec3f5cda6a6` |
| Development source inventory seal | `e7c76fe1df16b6fa858e7be8a1be580d24b1f689` |
| Final execution code and runners | `27dde1823af4dbe19b1db9d71167f09e444674ca` |
| Committed execution freeze | `9afcb41f8cf1789aa986c55b88052c159f239845` |
| Retained source and outcome checkpoint | `2549f27d1b45cddbc50eee0378772300b9696b8a` |
| New evaluation source inventory seal | `7f8bd36733f6fd5c57cb6591b5f2c871d1905c79` |

The [execution record](execution.json) binds 22 protected runtime, packaged
resource and runner files to their actual Git blob contents at the declared
execution revision. It records a freeze time of
`2026-12-02T19:18:34.835475+00:00`. The freeze was committed and its code bindings
validated before the six new source retrieval attempts. Protected code and
runners were not tuned after the new results. Later source reviews and diagnosis
do not change this execution or its scores.

The runner checks the committed selection, execution revision, freeze record
and their ancestry. Recorded UTC times must place retrieval after the freeze
and each case execution after its source retrieval. Git reads disable local
replacement views, inherited Git routing/configuration, global/system
configuration and lazy fetches. These checks establish byte and recorded-order
consistency in the checked environment. They do not authenticate local Git
storage, clocks, the publisher or when an external retrieval event occurred.

Both profiles run on identical saved source bytes in this frozen new code.
Profile 1.1 here is the retained extraction convention, not a fresh execution
of the previous software release. The preceding milestone has a separate replay
at its own preserved code revision.

## What profile 1.2 represents

The new XML support is limited to shapes observed in the development sources:
bounded preamble/inline presentation, amendment containers and fragments,
transitional headings, structured definitions and their narrow continuation
form. Exact logical wording and order remain separate from generated markers
for rendered block ancestry, source role and heading level. Unknown shapes,
deletion markup, ambiguous ordering, reserved-marker impersonation and resource
limit violations still reject the complete extraction.

A supported ContinuedDefinition must immediately follow its structured
Definition in the same SectionPiece, with the required unambiguous term and
annotation context. Its generated `definition_continuation` segment records
the preceding definition's XML path. The source's limiting or negative wording
remains unchanged. This association rule does not establish translation or
legal equivalence.

Publication discovery supports bounded paired named English cover/body title
nodes and the observed legacy English title-table layout. Both titles must
agree with each other and the XML under a narrow metadata comparison rule;
bill/chapter labels and publication context must also match. Missing, partial,
duplicate, conflicting or mixed title layouts cannot fall back to general
display metadata. The discovery record preserves the full source evidence.

Only whitespace collapse and replacement of U+2019 with the ASCII apostrophe
apply when comparing title metadata. Source HTML/XML strings and canonical
wording are not rewritten by that rule. C-228's apostrophe typography is handled
this way. In C-321's earlier publication, the page's general display title says
“persons who provide health services,” while its selected cover/body and XML
titles say “health care professionals.” Both layers remain retained. The record
does not establish why the page contains different title layers. These checks
use lexical HTML context rather than browser-rendered visibility.

### Development source-retention review

A separate assistant context inventoried the eight original development XMLs
and their HTML title context before reading extraction outputs. The inventory
was sealed at the revision above; its original bytes remain unchanged. The
reviewer had task context and representation requirements, so this is
procedural separation rather than complete contextual blindness or independent
human qualification. The [review](retention_review/development-review.md)
records its method, source hashes and limitations.

| Reviewed development evidence | Count |
| --- | ---: |
| XML publications | 8 |
| Exact source-wording segments | 453 |
| Decoded source characters | 38,428 |
| Generated context segments | 1,608 |
| Heading levels checked | 23 |
| Clause blocks checked | 16 |
| Continued-definition relations checked | 1 |
| Publication cover/body title pairs | 8, including 2 legacy layouts |

No concrete retention gap was detected within the stated scope. The checks
cover all direct XML text slots, wording/order, block ancestry and roles,
canonical offsets, the observed continuation association and source-bound title
evidence. Source text, generated markers and identified metadata remain
distinguishable. The final-result checker compares source, extraction,
canonical-text and discovery hashes against the original exploratory review
while checking each run's own manifest/outcome bindings. It does not rewrite
the exploratory record or its timestamps.

### New evaluation source-retention review

The [evaluation source inventory](retention_review/evaluation-source-inventory.json)
was sealed before its reviewer accessed extraction outputs or production code:
SHA-256 `b24125989c849fb741c6fb382b713a8c92496521963d0ec6aba233ef73fcd53d`.
It covers all six selections, eleven XMLs, eleven HTML files, 1,967 XML elements
and 46 candidate HTML title nodes, including the failed/unavailable cases'
retained sources. The subsequent [review](retention_review/evaluation-review.md)
passes source retention for the four successful profile 1.2 publications from
C-275 and C-280. The other four selected pairs remain null/unscored.

| Reviewed fresh profile 1.2 evidence | Count |
| --- | ---: |
| Successful source pairs / publications | 2 / 4 |
| XML elements accounted for | 463 |
| Exact source-wording segments | 206 |
| Decoded source characters | 18,451 |
| Rendered blocks checked | 336 |
| Generated context segments | 680 |
| Heading levels checked | 8 |
| Named cover/body publication-title pairs | 4 |

No concrete retention gap was detected within the stated scope. Expected events
are derived from the sealed source tree and compared with the complete outputs
for wording, inline adjacency, roles, order, ancestry, generated attribution,
offsets and separators. All source elements and non-whitespace direct text slots
are accounted for as retained content or explicit publication metadata. The
review also checks title context, stage/date and identity records, source and
bundle hashes, outcomes and the full six-case denominator. Its read-only checker
passes without importing production code or making network/model calls.
The [review JSON](retention_review/evaluation-review.json) has SHA-256
`c3046bd2cce9a1b490d28edcb011d598c38656f8cf2d53e2079c38ea107a72d4`.

Profile 1.1 outcomes and bundle bytes are bound for consistency; this review
does not separately score their source retention. Rejected and unavailable
pairs receive no retention pass or no-change conclusion.

None of the eleven new XMLs contains a Clause or ContinuedDefinition node.
Consequently this new sample cannot independently exercise the amendment-Clause
or continued-definition support. Evidence for those forms remains the
development review and the separately identified security controls. All four
successful publications use named cover/body title selectors, so these fresh
passes also do not qualify the legacy title-table path.

## Security observations

### Continued-definition work bound

An intermediate parser scanned sibling definitions repeatedly while checking
each continuation. The archived implementation and
[retained observations](security_review/results.json) reproduce this quadratic
work. The repair builds a normalized-term index once per SectionPiece while
preserving the association checks.

| Definition/continuation pairs | Intermediate term-text visits | Final visits |
| --- | ---: | ---: |
| 100 | 10,200 | 300 |
| 200 | 40,400 | 600 |
| 400 | 160,800 | 1,200 |

The accepted 100-pair input has identical canonical and source-sequence hashes
before and after the repair. Both implementations reject the larger inputs at
the existing canonical-text bound. Wall-clock observations are descriptive;
the reproducible gate uses deterministic visits and outcomes.

The offline reproducer also passes **14 XML controls**, **22 publication-title
controls** and the **three scaling inputs**. They include positive and negative
controls for continuation adjacency/ambiguity, limiting-word retention,
fragment ancestry, inline adjacency, reserved markers, bounded attributes,
duplicate/conflicting titles, hidden/active/foreign title contexts and incomplete
legacy layouts. These are bounded observations, not a universal defense rate.

### Git bindings and review provenance

The separate reviewer reported that local Git replacement references could
redirect an intermediate runner's revision reads. The original scripts remain
archived. The final defensive Git settings and committed-code/selection/freeze
bindings are covered by **ten real-Git/unit regressions**. The
[final harness record](security_review/harness_review_final.json) records those
executed checks separately from the reported intermediate finding; an earlier
harness observation remains preserved.

The separate reviewer's turn was interrupted by an automated content check
before final Git sign-off. The primary worker completed the defensive changes
and executed the retained regressions and XML/title reproducer. **No final
independent Git-replacement before/after replay or independent security
sign-off is claimed.** The [security report](security_review/README.md) retains
this distinction. These checks do not qualify hosted deployment, authenticate
the verification environment or establish model resistance to prompt injection.

## Reproduction and preserved history

From a clone with complete Git history, install the project and run:

```sh
python -m unittest discover -s tests -v
python scripts/verify_extraction_v12.py
python scripts/verify_historical_extraction.py
python benchmarks/extraction-1.2-2026-12-02/retention_review/development_verify_retention.py
python -B benchmarks/extraction-1.2-2026-12-02/retention_review/evaluation_verify_retention.py
python benchmarks/extraction-1.2-2026-12-02/security_review/reproduce_v12_security.py
```

**268 offline tests pass locally.** The new extraction verifier passes with:

| Verification measurement | Observed result |
| --- | ---: |
| Selected pairs checked | 10 |
| Profile outcomes replayed | 20 |
| Retained source files checked | 38 |
| Successful bundles reconstructed | 8 |
| Network calls during replay | 0 |
| Model API calls | 0 |

The eight bundles comprise four development profile 1.2 bundles plus two
evaluation bundles under each profile. Their duplicated profile outputs are
not eight independent source-pair successes.

The historical wrapper first byte-checks **129 immutable files** from the
preceding extraction corpus and its three runners. It exports preserved revision
`5032e903fd66d58a5a7a16f9adbd60eb4097488f` to replay that benchmark at its own frozen
code, then uses current code to reconstruct all **five saved profile 1.1
bundles**. The original analysis pilot and both earlier corpora remain unchanged.
The preserved-revision replay passes 18 profile outcomes, 36 retained source
files and five historical bundle reconstructions. The current-code legacy
check separately reconstructs those same five bundles.
The old direct extraction verifier belongs to its preserved revision; the
wrapper is the supported command from the current checkout.

The CI workflow adds four gates on Python 3.11–3.13: the new extraction replay,
development retention, evaluation retention and the XML/title security
reproducer. It preserves historical replay through the pinned-history wrapper.
Remote CI must be checked at the actual commit. Local results and workflow
configuration alone do not establish that a remote run passed.

## What remains unestablished

This milestone measures supported extraction and reproducible source retention.
It does not measure analyst/auditor precision or recall, independent human/legal
accuracy, current legislative status, existing-law effect, publisher signatures,
authenticated retrieval times, browser visibility or general adversarial
safety. No production model API was called. Supported new canonical context
still needs interpretation-layer qualification.

The next coverage work can use the retained diagnosis to scope the three
rejected XML pairs, investigate the HTTP 302 request separately, and choose
another fixed evaluation list before a new execution. Continued development
must keep known case recovery separate from performance on new sources. Broader formats,
human reference annotations and a bounded production-model benchmark remain
future work.
