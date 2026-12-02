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
real changes. There are now 204 local tests. This remains a developer alpha,
without production model API or independent human qualification.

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

Later documentation/report checkpoints are recorded in Git history.

## Next

1. Broaden the XML grammar to address the three retained acquisition failures,
   then evaluate fresh selected sources instead of replacing the failed pilot cases.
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
