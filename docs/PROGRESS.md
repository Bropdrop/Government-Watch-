# Government Watch handoff

Updated December 2, 2026.

## Direction

Government accountability through evidence-linked Canadian federal bill-version
comparisons. Repository: https://github.com/Bropdrop/Government-Watch-.
First release: local developer alpha and readable evidence reports, with the
same standards for every party.

## Completed

Contracts; legislative analyst/auditor prompts; exact unique quote spans;
context evidence; all-checks acceptance; hash-bound replay; clear coverage and
failure states; CLI; JSON/Markdown/HTML; optional bounded Responses adapter;
synthetic and historical C-234 source fixtures; 77 local tests; Python 3.11–3.13 CI.

## Preservation

| Commit | Content |
| --- | --- |
| `ec7f90bca7db43f8a574af1ad1c4a279c46fcdbb` | Scope and evidence standards. |
| `bb1400baeb178bc672d2376932cca78e5067babd` | Runnable engine, prompts, provider, fixtures, reports, tests and CI. |

Later documentation/report checkpoints are recorded in Git history.

## Next

1. Live model qualification with configured key, explicit model and budget.
   No API requests or credits were used during this build.
2. Desktop/mobile visual inspection; build environment lacked a usable browser.
3. Official acquisition with source-bound identity and checked extraction.
4. Independently annotated real-world evaluation.
5. Separate existing-law effect mode with statutory definitions/references.
6. Amendment dispositions and recorded votes.
7. Canada Gazette and Nova Scotia adapters.

The engine does not authenticate supplied source URLs/completeness, establish
current law, or infer political intent. Hashes bind records; they do not prove
origin or meaning. Fixture success is not AI accuracy evidence. See
[VALIDATION.md](VALIDATION.md).
