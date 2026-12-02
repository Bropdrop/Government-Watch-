# Alpha validation record

## Milestone 2: version 0.2.0a1

December 2, 2026. **170 offline tests pass locally**: CLI 7,
contracts/evidence/replay 34, provider mocks 28, renderer 10, evaluation 19,
acquisition integration 11, HTTP/discovery 28 and XML extraction 33.

Three live acquisition runs completed using bounded official HTTPS requests,
followed by successful offline reconstruction:

| Pair | Observed document labels and dates |
| --- | --- |
| C-234 first to third publication | First Reading, 2022-02-07 → Third Reading, 2023-03-29. |
| C-234 first to committee reprint | First Reading, 2022-02-07 → As amended by committee, 2022-11-23. |
| C-233 first to assent publication | First Reading, 2022-02-07 → Royal Assent, 2023-04-27. |

[Acquisition run records](ACQUISITION_RUNS.json) preserve URLs, observed retrieval
times, content types, byte counts, source hashes and pair/manifest hashes. The
complete first-to-third C-234 bundle is retained in `examples/acquired/c234/`
and reconstructed by CI without network access.

The 0.2.0a1 wheel also built and installed successfully. Its installed commands
reconstructed the retained official bundle and produced an unscored evaluation
template, confirming that the new modules are included in the package.

A separate assistant review inspected actual C-234 XML/canonical text and found
no missing substantive passage in those two outputs. The review identified
input/output collisions, nonregular-file blocking, asymmetric publication-tab
verification and contradictory committee-stage prose. These were fixed with
regression coverage. This is an assistant code review, not an external security
audit or legal review.

The evaluation harness has an unscored synthetic example. No independent human
adjudication or live model accuracy result has been obtained. **Zero model API
calls** were made for this milestone. Browser visual inspection remains
outstanding from the initial alpha.

The CI workflow now also reconstructs the official bundle, prepares its input,
and creates an unscored annotation template on Python 3.11–3.13. Consult
[actual workflow results](https://github.com/Bropdrop/Government-Watch-/actions/workflows/tests.yml)
for the checked commit.

## Initial alpha: version 0.1.0a1

December 2, 2026 · version `0.1.0a1` · Python 3.12.16 · jsonschema 4.26.0.

| Observed local check | Result |
| --- | --- |
| Offline suite | 77 passed: CLI 5, contracts/evidence/replay 34, provider mocks 28, renderer 10. |
| Synthetic replay | 5 proposed / 4 accepted / 1 rejected. |
| Historical C-234 replay | 1 proposed / 1 accepted / 0 rejected. |
| Source reconstruction | Saved HTML reproduces both exact excerpts; hashes and bindings agree. |
| Package wheel | Built successfully with bundled prompts and demo data; installed-package demo checked separately. |
| Live model analysis | Not run; zero paid API calls. |
| Browser visual inspection | Not completed: browser binary unavailable, download blocked. |

HTML construction, escaping and structure were tested. Screenshot/layout
verification remains outstanding.

A separate assistant code review found three issues, fixed with regression
coverage: nonobject audit files crashed; repetitive lines stalled raw diffs;
duplicate JSON keys could inject source-controlled text into error logs.
This was not an external security audit or legal review.

The first remote CI run also caught CRLF-to-LF conversion during snapshot
upload. Source HTML is now uploaded from bytes without newline translation;
`.gitattributes` disables Git text normalization for these snapshots. The
source reconstruction gate checks the original byte hashes after checkout.

## CI

The Evidence checks workflow runs on pushes/PRs using Python 3.11, 3.12 and 3.13.
It runs tests, source reconstruction and both demos without API secrets. Action
commits are pinned and repository permissions are read-only. Consult the
[actual runs](https://github.com/Bropdrop/Government-Watch-/actions/workflows/tests.yml)
for a specific commit; configuration alone is not passing evidence.

## Interpretation

Fixture candidates and audits are assistant-authored expected results. They do
not demonstrate model discovery or independent reviewer agreement. Replaying a
prewritten semantic rejection tests the acceptance gate, not model detection.
No precision, recall, legal-accuracy or live-injection-resistance percentage is
established. A real evaluation needs independent annotations and recorded live
findings, misses, false positives, usage and uncertainty.
