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
unauthenticated review claims explicit. There are now 170 local tests.

## Preservation

| Commit | Content |
| --- | --- |
| `ec7f90bca7db43f8a574af1ad1c4a279c46fcdbb` | Scope and evidence standards. |
| `bb1400baeb178bc672d2376932cca78e5067babd` | Runnable engine, prompts, provider, fixtures, reports, tests and CI. |
| `25a6309810bfc7b7349767b7262e312646a02aa6` | Merged initial alpha with passing CI. |
| `5e3aeabf84fba93d2897aab6525fc21f889507eb` | Official acquisition milestone acceptance criteria. |
| `faa0d10806e046b9979a627d08455df2f072d2e5` | Official acquisition, reconstruction, evaluation and real source bundle checkpoint. |

Later documentation/report checkpoints are recorded in Git history.

## Next

1. Live model qualification with configured key, explicit model and budget.
   No API requests or credits were used during this build.
2. Desktop/mobile visual inspection; build environment lacked a usable browser.
3. Broader XML support: schedules, tables, French and Senate-origin formats,
   followed by safe handling of bills beyond the current comparison size bound.
4. Independently annotated real-world evaluation using the new annotation workflow.
5. Separate existing-law effect mode with statutory definitions/references.
6. Amendment dispositions and recorded votes.
7. Canada Gazette and Nova Scotia adapters.

Supplied pair files retain caller assertions. Supported source bundles add
official retrieval records and checked reconstruction. The tool does not
authenticate publisher signatures or saved retrieval times, establish current
law, or infer political intent. Hashes bind records; they do not prove meaning.
Fixture success is not AI accuracy evidence. See
[VALIDATION.md](VALIDATION.md).
