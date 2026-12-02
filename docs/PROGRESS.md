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
There are now **231 local tests**. This remains a developer alpha with limited
source coverage, without production model API or independent human qualification.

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

Later documentation/report checkpoints are recorded in Git history.

## Next

1. Use the four retained additional-pair failures as the next development inputs.
   The [read-only diagnosis](../benchmarks/extraction-2026-12-02/failure_diagnosis.md)
   identifies bounded presentation/inline forms, nested amendment clauses,
   continued definitions and publication-specific title matching. Add explicit
   retention, ancestry and ambiguity fixtures; freeze a new execution before
   retrieving a new evaluation list. Preserve this milestone's 2/6 result unchanged.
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
