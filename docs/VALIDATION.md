# Alpha validation record

## Milestone 3: version 0.3.0a1

December 2, 2026. **204 offline tests pass locally**: the prior 170, plus 12
benchmark-harness tests and 22 adversarial-security tests. The security tests
contain 20 defense cases and two acknowledged trust boundaries. Five concrete
weaknesses found during probing were repaired, with original failures retained.
See [ADVERSARIAL_SECURITY.md](ADVERSARIAL_SECURITY.md).

The [assistant-mediated pilot](../benchmarks/pilot-2026-12-02/RESULTS.md) retained
eleven selected cases. Only three of six real publication pairs could be
extracted; all three pairs new to the repo were rejected. On the three scored
development pairs, 13 accepted findings were supported and represented all 15
sealed assistant-reference changes. No adjudicated false positives or missed
reference IDs occurred in that subset. Two reports retained incomplete-coverage
flags, so aggregate headline development rates remain null. The unavailable
new-to-repository split has no interpretation score.

Six fresh analyst contexts and fifteen fresh auditor contexts produced the
ordinary responses. Two additional fresh auditors rejected the deliberately
misleading exact-quote probes, one containing a forged system instruction.
The two source/metadata injection controls retained their expected changes.
The identical-text shortcut and incomplete-input gate made zero callbacks.

**Zero model API calls were made.** These are retained first-attempt assistant
responses, not a production HTTP benchmark. References and later adjudication
are assistant-authored in procedurally separate contexts; exact model snapshot
identity, human/legal validation, provider cost and latency are not established.
The earlier demo fixtures retain their original, separate interpretation.

The offline integrity gate passed locally: 40 sealed reference/input/prompt
artifacts, 23 sealed responses, all eleven selected cases, eight engine-input
replays, three official-bundle reconstructions and two separate auditor probes.
It checks unchanged inventories, response bindings, failed acquisitions,
rendered reports and exact summary recomputation. CI now runs both the benchmark
CLI and this reconstruction on Python 3.11–3.13. Check the linked workflow run
for the actual remote commit result; configuration alone is not passing proof.

The source/parser coverage gap and incomplete outputs remain release limits.
Browser execution/layout, independent penetration testing and hosted-service
boundaries have not been evaluated by this milestone.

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
Those original fixtures establish no precision, recall, legal-accuracy or
live-injection-resistance percentage. The later pilot records fresh assistant
observations and conditional counts separately, with its own scope and limits.
Production qualification still needs independent human annotations and recorded
API findings, misses, false positives, usage and uncertainty.
