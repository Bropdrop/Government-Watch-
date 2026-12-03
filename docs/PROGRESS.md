# Government Watch handoff

Updated December 2, 2026.

## Direction

Government accountability through evidence-linked Canadian federal bill-version
comparisons. Repository: https://github.com/Bropdrop/Government-Watch-.
Current release: local developer alpha and readable evidence reports, with the
same standards for every party.

## Completed

Contracts; legislative analyst/auditor prompts; exact unique quote spans;
context evidence; all-checks acceptance; hash-bound replay; clear coverage and
failure states; CLI; JSON/Markdown/HTML; optional bounded Responses adapter;
synthetic and historical C-234 source fixtures; Python 3.11–3.13 CI.

Milestone 2 adds official publication discovery, bounded HTML/XML acquisition,
identity/stage/date/title checks, canonical XML segments, source bundles and
offline reconstruction. Three real acquisitions completed. The manual
evaluation harness prepares bound annotations and leaves incomplete or
unauthenticated review claims explicit.

Milestone 3 adds a frozen, assistant-mediated benchmark with two independent
source-first reference passes, consensus references sealed before generation,
fresh analyst/auditor outputs, retrospective mappings and offline reconstruction.
All eleven selections remain visible. Three of six real pairs loaded; none of
the three new-to-repository pairs did. On the development subset, 13 accepted
findings covered all 15 reference changes with no adjudicated false positives or
misses, while two incomplete-coverage flags remained. Headline real-bill rates
remain null. The full evidence is in [the pilot results](../benchmarks/pilot-2026-12-02/RESULTS.md).

Five concrete adversarial weaknesses were fixed and preserved as before/after
observations. Twenty code-defense cases pass; two trust boundaries remain
explicit. Two fresh auditors rejected misleading exact quotes, including a
forged system override, and two source/metadata injection controls retained the
real changes. That milestone passed 204 local tests.

Milestone 4, version **0.4.0a1**, recovers the three earlier acquisition failures
using explicit XML profile 1.1. It retains exact source wording and separately
generated context for the complete rendered block tree. Three structural
collisions found in an intermediate patch were fixed before freezing execution;
five targeted comparisons and the archived intermediate parser preserve the
evidence. The independent assistant development review checked all six XML
snapshots, 429 source segments and 1,500 generated segments without detecting
a retention gap within the documented scope.

The six additional bill pairs were selected before retrieval and fetched only
after code freeze. **Two of six reconstruct: C-244 and C-284.** C-226 and C-228
reject unsupported attributes, C-295 rejects an unsupported parent-child shape,
and C-321 fails the HTML/XML title cross-check. The frozen code and all failures
remain unchanged. Profile 1.0 reconstructs none of these nine selected pairs;
profile 1.1 reconstructs all three development pairs plus the two additional
pairs. The splits remain separate in the [extraction results](../benchmarks/extraction-2026-12-02/RESULTS.md).
The additional source-first review inventoried all twelve XML snapshots before
reading outputs and found no retention gap in the four successful outputs;
the four rejected pairs remain unscored for retention.
That milestone passed **231 local tests**. It remained a developer alpha with limited
source coverage, without production model API or independent human qualification.

Milestone 5, version **0.5.0a1**, recovers those four rejected development pairs
with profile 1.2. Narrowly supported amendment fragments, inline forms,
continued-definition associations and publication-title contexts retain exact
logical source wording and separately identified generated context. Profiles
1.0 and 1.1 preserve their historical reconstruction behavior. The source-first
development review checked eight XMLs, 453 source segments, 38,428 source
characters, 1,608 generated segments, 23 heading levels, 16 Clause blocks, one
continuation relation and eight publication-title pairs. No concrete retention
gap was detected within that scope.

The next six pairs were fixed before retrieval and fetched after the execution
freeze. **Both profiles 1.1 and 1.2 reconstruct 2/6: C-275 and C-280.** C-241,
C-291 and C-320 reject unsupported XML. C-318 is unavailable after the selected
later-publication request returned HTTP 302; the client did not follow it, and
publication absence is not established. The 23 fresh requests retained 22
source files. Every selection remains counted. **The development recovery does
not demonstrate increased coverage on the new sample.** See the
[profile 1.2 results](../benchmarks/extraction-1.2-2026-12-02/RESULTS.md).

The fresh source inventory was sealed before output review. The four successful
profile 1.2 publications pass source retention: 206 exact source segments,
18,451 source characters, 336 rendered blocks, 680 generated segments and eight
heading levels. The other four pairs remain unscored. No fresh XML contains
Clause or ContinuedDefinition, and all successful titles use named selectors;
these passes do not qualify those XML forms or legacy title tables.

Security review reproduced quadratic work in continuation checks, repaired
with a per-section term index. Fourteen XML controls, twenty-two title controls
and three scaling inputs pass; ten Git/record-binding regressions also pass.
The separate reviewer was interrupted by an automated content check before
final Git sign-off; the primary worker completed the defensive changes and
checks. No final independent security sign-off is claimed. Local validation is
**268 tests**, and the new offline verifier replays ten pairs, twenty profile
outcomes, 38 retained source files and eight successful bundles. It uses zero
network or model calls. The old corpora and three old extraction runners stay
byte-identical, with the earlier 2/6 result unchanged; a pinned-history wrapper
verifies them and current code reconstructs all five prior 1.1 bundles.

## Current checkpoint

### Milestone 6: extraction profile 1.3, version 0.6.0a1

The continuation starts from verified `main`
`e9c19efec10aff0d03888ab35b5dc976cc0ee1f6` (PR #5 merged). The prior submitted
head passed 268 tests on Python 3.11–3.13. Working branch:
`feat/xml-coverage-profile-1-3`.

The [new protocol](../benchmarks/extraction-1.3-2026-12-02/PROTOCOL.md) and
[selection](../benchmarks/extraction-1.3-2026-12-02/selection.json) fix three
development failures (C-241, C-291, C-320) and six new first-to-third pairs
(C-219, C-223, C-242, C-277, C-282, C-323). The six fresh selections were fixed
before their retrieval or inspection; the development sources were already retained.
The development task covers marginal-note placement, defined-term insertion
annotations, external-reference values and nested amendment scope. C-318
availability is investigated separately. All previous sources and scores remain
unchanged; both earlier fresh evaluations stay at 2/6.

The milestone gates are development implementation, separate source-first retention and
focused security review, committed runtime/freeze, fresh retrieval/evaluation,
fresh source-first review, reproducible replay and exact-head CI before merge.
No model API spending or deployment. No new evaluation source has been fetched
at this selection checkpoint.

#### Development checkpoint

[Draft PR #6](https://github.com/Bropdrop/Government-Watch-/pull/6) tracks this
milestone. Selection is committed at
`d0c2c390d0ce40d85eb065d6a262933b5706ea76`. A separate assistant inventoried all
six development XMLs and six HTMLs before seeing outputs. The inventory covers
951 elements, 719 direct text/tail slots and 149 attributes, and is sealed at
`9be175568d131b06b591d54778d5000db300cae6` before output review.

The new profile reconstructs all **3/3 development pairs** in an exploratory
offline run; profile 1.2 still rejects all three. Version 0.6.0a1 preserves
contiguous exact wording and adds explicit inline annotation spans/parentage,
reference types and rendered block attributes. The first integrated run passed
**298 tests**. New source-retention and security reviews are still in progress;
this is not the final frozen benchmark or a fresh-source coverage result.

The preserved-history wrapper checks **535 unchanged files**, replays the prior
profile 1.2 run at the merged baseline and reconstructs all **13** historical
extraction bundles using current code. The original scores remain unchanged.

C-318 now has separately retained official status/availability evidence. Its
fresh 302 points to Parliament's error route; no redirect was followed. The
official LEGISinfo record lists only First Reading and marks third reading
incomplete, with the third-reading order discharged April 30, 2024. This supports
unavailability on the inspected surfaces; it does not alter the earlier failure.

Focused review also reproduced two pre-freeze record-consistency gaps: failed
requests lacked attempt timestamps, and a fresh source manifest could claim
zero requests despite retaining documents. Fixes add attempt-time bounds and
explicit request accounting; separate before/after replay is being completed.

#### Pre-freeze qualification complete

The integrated offline suite now passes **312 tests**. The separate development
retention verifier passes all six outputs: **400 exact source blocks, 650/650
substantive direct text/tail slots, 706 rendered nodes, 137 inline annotations
and 104 projected attributes**. The 69 omitted publication-metadata slots,
108 metadata elements and 45 metadata attributes are explicitly accounted for
in verified raw sources. Ten semantic mutation probes are detected. The
exploratory review is preserved separately from the later frozen-run binding.

The separate security reproducer passes **38 parser controls, 12 harness
before/after controls and 2 import-origin controls**. The two record-consistency
gaps are repaired, positive controls remain accepted, and module locations
are checked against the protected source tree. These are bounded assistant
observations, not human or general adversarial qualification.

The first implementation CI checkpoint exposed an integration mistake: the
historical profile 1.2 security checker binds its old production source hashes
and cannot run against profile 1.3 files. The preserved-revision wrapper now
runs both the old extraction benchmark and old security checker at the exact
merged baseline. No historical record changed. Local replay passes the old
20 outcomes, 38 source files and 8 bundles, its 14 XML/22 title/3 scaling
controls, and all 13 current-code legacy reconstructions.

Next: commit the protected runtime and execution freeze before retrieving the
six fixed evaluation pairs. No selected evaluation source has been retrieved
at this pre-freeze qualification checkpoint.

#### Committed runtime and execution record

The protected runtime and runners are committed at
`6c6a3ebb91905bcb731117953cfff2d5b6a03a68`. The new
[execution record](../benchmarks/extraction-1.3-2026-12-02/execution.json)
binds their actual source bytes, the committed selection and the pre-freeze
retention/security records. The freeze must be committed and checked before
any selected evaluation request. Future evaluation sources and their source-first
review will be retained separately; this checkpoint has no new-source result.

#### Fresh acquisition retained after freeze

The execution freeze is committed at
`1f526941beb16be838c281827e0bd6759a3c45cd`, after runtime commit
`6c6a3ebb91905bcb731117953cfff2d5b6a03a68` and before all fresh requests.
[Implementation CI 47013997746](https://github.com/Bropdrop/Government-Watch-/actions/runs/47013997746)
passed on Python 3.11–3.13. The later final head still needs its own full gates.

All six fresh source attempts are retained: **20 requests, 16 source files**.
C-242 and C-282 have both publications. C-219, C-223, C-277 and C-323 retain the
first publication and an unsuccessful later request (HTTP 302, no redirect or
retry). These request failures do not prove publication absence. No selections
were replaced. The complete denominator remains six.

The frozen development rerun again reconstructs **3/3** under profile 1.3 and
**0/3** under profile 1.2. Its new final retention report passes against the same
sealed source requirements; the earlier exploratory report is preserved.
A fresh separate assistant is inventorying all available evaluation XML/HTML
before extraction-output access. No evaluation extraction outcome exists at
this source-acquisition checkpoint. Protected runtime and runners are unchanged.

#### Frozen evaluation result

The fresh inventory is sealed at
`26d1f6203a4bdb5370d9bcfe9396d84678158fa5` before evaluation execution and
output review. It covers all six selections, eight XMLs, eight HTMLs, 1,388
XML elements, 1,106 direct text/tail locations and 218 attributes.

**Profiles 1.2 and 1.3 both reconstruct 2/6 fresh pairs: C-242 and C-282.**
C-219, C-223, C-277 and C-323 remain unavailable after the retained later-request
failures. There are no parser rejections among the two complete pairs. The
fresh sample therefore demonstrates no coverage increase. Development remains
0/3 under profile 1.2 versus 3/3 under profile 1.3; the splits are separate.

The [run](../benchmarks/extraction-1.3-2026-12-02/run.json) and
[summary](../benchmarks/extraction-1.3-2026-12-02/summary.json) preserve all nine
selections and eighteen profile outcomes. The offline verifier passes **28
source files and seven successful bundles**, with zero network/model calls.
Both old six-pair scores remain 2/6. Protected code is unchanged from the freeze.

#### Completed fresh retention and final integration

The separate fresh reviewer completed **4,396 source-bound checks with zero
failures**, reproducing its JSON/Markdown reports byte-for-byte. C-242 and
C-282 pass; the other four selections retain null retention scores. The review
checks **100 exact reading blocks, 176 structural nodes, 28 inline annotations,
509 canonical segments, 20 marginal notes, eight heading scopes and six
amendment containers** across the four successful source versions. It
explicitly separates 146 canonical non-whitespace source occurrences from
46 archived metadata occurrences and finds no unexplained wording omission.
The sealed inventory and source notes remain unchanged. The final review hash
is `b346f6641e273f28b5633bb994dd12191da755d6d8d9ad77b3cde127fc5a2b5e`.

The complete fresh pairs provide zero examples of conditional amendment
ancestry, nested inline wrappers, paragraph marginal notes, defined-term
annotations, `Ins` elements or `SectionPiece` blocks. Development/control
evidence must not be described as fresh qualification of those features.

The new [results report](../benchmarks/extraction-1.3-2026-12-02/RESULTS.md)
and [validation record](VALIDATION.md) collect the completed observations.
The final workflow includes the independent fresh review as a read-only gate:
`python benchmarks/extraction-1.3-2026-12-02/retention_review/evaluation_review.py verify-review`.
Outcome checkpoint `58e678c310a09703e67396bc0135262c717a651d` passed
[CI 47015379202](https://github.com/Bropdrop/Government-Watch-/actions/runs/47015379202)
on Python 3.11–3.13. Subsequent branch and merge checks are recorded through
[PR #6](https://github.com/Bropdrop/Government-Watch-/pull/6). Merge requires all
gates at the final branch commit and preserves selection/freeze ancestry.
No protected runtime changed after evaluation; no model API spending or
deployment occurred.

### Preserved milestone 5 checkpoint

Working branch: `feat/xml-coverage-profile-1-2`. The protected runtime is frozen
at `27dde1823af4dbe19b1db9d71167f09e444674ca`; freeze commit
`9afcb41f8cf1789aa986c55b88052c159f239845` precedes retrieval. All development and
new evaluation sources/outcomes are committed at
`2549f27d1b45cddbc50eee0378772300b9696b8a`. Resume from the
[execution record](../benchmarks/extraction-1.2-2026-12-02/execution.json),
[run bindings](../benchmarks/extraction-1.2-2026-12-02/run.json) and
[summary](../benchmarks/extraction-1.2-2026-12-02/summary.json), keeping the two
splits and all failures intact. Do not alter frozen runtime or old benchmark
records to change this result. The [final evaluation-retention review](../benchmarks/extraction-1.2-2026-12-02/retention_review/evaluation-review.md)
and its read-only checker are complete and pass locally. The workflow adds four
new gates for extraction replay, both retention checks and the XML/title
reproducer. This documentation checkpoint records completed local validation;
commit-specific remote integration and merge status remain in the
[Actions history](https://github.com/Bropdrop/Government-Watch-/actions) and
[pull-request history](https://github.com/Bropdrop/Government-Watch-/pulls?q=is%3Apr).

The fresh evaluation source inventory is sealed at
`7f8bd36733f6fd5c57cb6591b5f2c871d1905c79` before output review. It includes all
eleven retained XMLs and eleven HTML files, including rejected cases and C-318's
earlier publication. None of these XMLs has Clause or ContinuedDefinition
nodes, so this new sample cannot independently qualify those added forms.
Replay the review without writes using
`python -B benchmarks/extraction-1.2-2026-12-02/retention_review/evaluation_verify_retention.py`.

## Preservation

| Commit | Content |
| --- | --- |
| `ec7f90bca7db43f8a574af1ad1c4a279c46fcdbb` | Scope and evidence standards. |
| `bb1400baeb178bc672d2376932cca78e5067babd` | Runnable engine, prompts, provider, fixtures, reports, tests and CI. |
| `25a6309810bfc7b7349767b7262e312646a02aa6` | Merged initial alpha with passing CI. |
| `5e3aeabf84fba93d2897aab6525fc21f889507eb` | Official acquisition milestone acceptance criteria. |
| `faa0d10806e046b9979a627d08455df2f072d2e5` | Official acquisition, reconstruction, evaluation and real source bundle checkpoint. |
| `13c7b1ac7bac5af68c02dc16df23d4caa5f7742d` | Merged official acquisition/evaluation milestone and benchmark baseline. |
| `1d2078f01a452e9ec8d632cadd439fb95990468f` | Frozen pilot inputs/references and initial adversarial hardening. |
| `9be78c0f70b0f65a0a979370b1cd7b77578431d2` | Frozen execution code before fresh pilot generation. |
| `057406b8be6ea486cf925195145bedb061431aff` | Merged analysis benchmark/security milestone; extraction follow-up baseline. |
| `5b4c024ecf45f5ac0da122a6c4e16cf1dd18c6a7` | Fixed three development and six additional extraction selections. |
| `076350824f9cc6f58cb03e4a677126856793330d` | Profile 1.1 production code and extraction scripts frozen before additional source retrieval. |
| `870113c09e89240febd0aa34973f126e6f399f07` | Execution freeze and development source-retention review recorded before evaluation. |
| `9f05c570c2bba4ab50260c643ad5cb3c754dfc48` | Merged profile 1.1 milestone; profile 1.2 baseline. |
| `b4dd86f5690af830bca051240f45cec3f5cda6a6` | Fixed four development and six new profile 1.2 evaluation pairs. |
| `e7c76fe1df16b6fa858e7be8a1be580d24b1f689` | Development source inventory sealed before extraction-output review. |
| `27dde1823af4dbe19b1db9d71167f09e444674ca` | Final profile 1.2 runtime and runners, including packaged-resource bindings. |
| `9afcb41f8cf1789aa986c55b88052c159f239845` | Profile 1.2 execution freeze committed before six new-source retrieval attempts. |
| `2549f27d1b45cddbc50eee0378772300b9696b8a` | All ten profile 1.2 comparison outcomes and 38 retained source files. |
| `7f8bd36733f6fd5c57cb6591b5f2c871d1905c79` | Fresh evaluation source inventory sealed before output review. |
| `e9c19efec10aff0d03888ab35b5dc976cc0ee1f6` | Merged profile 1.2 milestone; profile 1.3 baseline. |
| `d0c2c390d0ce40d85eb065d6a262933b5706ea76` | Fixed three development and six fresh profile 1.3 selections before retrieval. |
| `9be175568d131b06b591d54778d5000db300cae6` | Profile 1.3 development source inventory sealed before output review. |
| `6c6a3ebb91905bcb731117953cfff2d5b6a03a68` | Frozen profile 1.3 runtime and runners after bounded security repairs. |
| `1f526941beb16be838c281827e0bd6759a3c45cd` | Execution freeze committed before fresh retrieval. |
| `26d1f6203a4bdb5370d9bcfe9396d84678158fa5` | All fresh available sources inventoried before extraction-output access. |
| `58e678c310a09703e67396bc0135262c717a651d` | All nine profile 1.3 comparison outcomes retained, with unchanged prior scores. |

Later documentation/report checkpoints are recorded in Git history.

## Next

1. Investigate C-219, C-223, C-277 and C-323 publication availability separately.
   Define any metadata-based selection policy before retrieving new bill
   contents, then commit another fixed selection and execution freeze.
   Preserve all three six-pair 2/6 results and every failed selection. New forms
   without fresh complete-source examples need separate future qualification;
   development recovery stays separate from new-source coverage.
2. Independent human reference annotations and a production-model run with an
   explicit model and bounded budget. No model API requests or credits were used
   during this build; assistant-mediated results are labeled separately.
3. Desktop/mobile visual inspection and hosted-service security review before
   exposing a public upload or automatic publication surface.
4. Tables, schedules, French and Senate-origin formats, followed by safe handling
   of bills beyond the current comparison size bound.
5. Separate existing-law effect mode with statutory definitions/references.
6. Amendment dispositions and recorded votes.
7. Canada Gazette and Nova Scotia adapters.

Supplied pair files retain caller assertions. Supported source bundles add
official retrieval records and checked reconstruction. The tool does not
authenticate publisher signatures or saved retrieval times, establish current
law, or infer political intent. Hashes bind records; they do not prove meaning.
Fixture success is not AI accuracy evidence. See
[VALIDATION.md](VALIDATION.md).
