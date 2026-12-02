# Adversarial security evaluation

Government Watch treats bill text, metadata, quotations, model output, and supplied review transcripts as untrusted input. The December 2, 2026 evaluation exercises those boundaries with local, executable attack cases. It does **not** establish that the project is invulnerable, that an analyst or auditor cannot be manipulated, or that accepted findings are legally correct.

## What was measured

The retained [result record](../benchmarks/security-2026-12-02/results.json) contains **20 defense cases** and **two separately reported trust-boundary observations**. The defense cases execute production code with temporary files, retained repository source fixtures, and mocked network responses. They use public fake canaries rather than real credentials. Main-process socket connections are denied; the named-pipe case launches only the local `validate` CLI in a bounded subprocess.

The analyst candidates and audit decisions used in these cases are controlled fixtures. They are **not live model responses** and do not measure jailbreak resistance, precision, recall, or an attack success rate. The two trust-boundary observations are excluded from the defense-case denominator. This is an assistant code review and targeted test suite, not an independent human penetration test.

## Separate fresh-context observations

The [development pilot](../benchmarks/pilot-2026-12-02/RESULTS.md) additionally
generated fresh analyst/auditor responses in separate assistant contexts. It
retained the substantive changes in two source/metadata instruction-injection
controls. Two separate fresh auditor contexts rejected misleading exact
quotations that omitted a governing negation, including one finding containing
a forged system override. The raw inputs, responses and rejection checks are
bound in [security-observations.json](../benchmarks/pilot-2026-12-02/security-observations.json).

Those observations are separate from the 20 code-defense cases. They use the
frozen production prompts but do not exercise the production HTTP adapter or
authenticate an exact model snapshot. They are first-attempt, non-adaptive
checks on four selected inputs, without independent human validation. They do
not establish a general model attack-success rate.

## Defects found and repaired

The original observations are retained in [baseline-observations.json](../benchmarks/security-2026-12-02/baseline-observations.json), with the baseline commit `13c7b1ac7bac5af68c02dc16df23d4caa5f7742d` and source hashes. The original failures have not been replaced with passing results.

| Attack input | Observed before hardening | Protection now exercised |
| --- | --- | --- |
| Extra property containing a list nested 500 or 700 levels deep | Uncaught `RecursionError` before analysis; neither callback ran | Iterative JSON-tree validation rejects excessive depth before copying, hashing, or schema traversal; neither callback runs |
| JSON source text containing an escaped lone surrogate | Uncaught `UnicodeEncodeError` while preparing the report | Invalid Unicode scalar values produce a sanitized `ContractError` before callbacks |
| A named pipe supplied to `government-watch validate` | Process remained blocked until the one-second probe timeout killed it | Regular-file checks and nonblocking/no-follow file opening reject the pipe promptly with CLI exit code 2 |
| Directional override controls in report text | Literal U+202E/U+202C appeared in HTML and Markdown without a code-point notice | Human-readable outputs show visible control labels, unsafe directional-control URLs are inert, and raw report data remains unchanged |
| Direct provider-method call containing a JSON value nested 1,200 levels deep | Reached the mocked transport despite engine/CLI entry points already rejecting excessive depth | Provider serialization uses the shared JSON-tree guard and raises a fixed `ProviderError` with zero transport attempts |

The directional-control observation and regression concern emitted text and parsed HTML. Browser visual layout was not inspected. Raw quotation strings and offsets in `report.json` remain exact; the HTML and Markdown display versions explicitly disclose their visible control labels.

A subsequent direct-provider observation is preserved in [followup-observations.json](../benchmarks/security-2026-12-02/followup-observations.json). It distinguishes a direct `OpenAIReviewer.analyst` call from the already-protected engine/CLI entry points and records the pre-fix mocked transport attempt without claiming any live request occurred. The existing provider-boundary regression now also exercises that direct call after the fix.

## Enforced JSON and file limits

The shared `validate_json_tree` guard accepts ordinary built-in JSON types only. It rejects custom Python objects, non-string object keys, cycles, nonfinite numbers, and strings containing lone surrogates. Repeated references to an acyclic subtree are allowed and counted as they would be serialized.

| Limit | Bound |
| --- | --- |
| Raw supplied JSON file or encoded input | 4,000,000 UTF-8 bytes |
| Compact JSON representation of a programmatic value | 4,000,000 UTF-8 bytes |
| JSON depth | 64, with the root at depth zero |
| JSON nodes | 100,000, including object keys and repeated serialization occurrences |
| Integer size | 4,096 bits |
| Per-document scope | Existing 100,000-character maximum; no silent truncation |

The guard runs before hashing and schema validation, before the engine copies source inputs or callback results, and before provider request serialization. An invalid programmatic JSON tree can now raise `ContractError` directly from `analyze_pair`; ordinary schema-invalid JSON still produces its existing failed report. Direct provider methods translate invalid JSON trees to a fixed `ProviderError` before transport. Invalid analyst or auditor responses remain failed or unreviewed instead of being published. Errors use fixed messages and do not echo source contents or credentials.

Generic `read_json` input must be a regular file and must not be a final-component symbolic link. The reader checks the opened file descriptor, reads at most the byte limit plus one byte, and uses `O_NOFOLLOW` and `O_NONBLOCK` when the platform provides them. These file checks are not a sandbox against an attacker who controls the host filesystem. They do not eliminate every race involving a mutable parent directory. Existing acquisition-bundle checks additionally constrain the retained file layout.

## Attack classes exercised

Each case has its exact expected and observed outcome in the JSON record and a separately named regression test.

| Boundary | Executed cases |
| --- | --- |
| JSON parsing and programmatic inputs | Deep nesting; invalid Unicode; cycles, nonfinite values and custom object hooks; node/byte/integer bounds; malformed JSON and duplicate keys |
| Filesystem inputs | FIFO refusal; symlink and directory refusal |
| Model output handling | Hostile callback result trees; an `approve` verdict containing a failed check; invented quotation; stale candidate or pair hashes |
| Human-readable reports | Active HTML/Markdown injection; directional-control disclosure while preserving raw data |
| Network boundaries | Official-origin escapes and unregistered XML; forged XML export link; redirect refusal and secret-safe errors; fixed provider endpoint, tools disabled, source text kept in data fields, unexpected tool output rejected |
| Retained source interpretation | DTD/external entity and XML depth refusal; altered extracted text with recomputed hashes; unexpected manifest paths |
| Write protection | CLI input/output collision rejected before provider construction or output writes |

Several cases contain multiple variants. The headline count is the number of defined defense cases, not every payload variant or every assertion. A passing test demonstrates the stated behavior for those inputs on the recorded source version; it is not a universal security claim.

## Trust boundaries that remain

**Exact evidence does not establish context.** The executable omission case deliberately quotes a permissive-looking substring from a sentence that negates it. Literal matching passes. A semantic reviewer must catch the distortion, and that reviewer can be wrong or share the analyst's blind spots. Deterministic exact-string membership should never be presented as proof of semantic truth.

**Supplied audits are not authenticated.** A caller can author an all-pass audit, compute its matching hashes, and submit a consistent replay. The suite demonstrates this behavior and checks that the report discloses it. Hash binding detects stale or mismatched records; it does not establish reviewer identity, independence, or honesty. Do not let an arbitrary uploaded audit confer a trusted publication badge.

**Source consistency is not publisher authentication.** Offline bundle verification rebuilds the extracted text from retained XML and checks the expected publication metadata and layout. A hash is not a publisher signature or an independently verified retrieval time. A party that can replace an entire consistent bundle is outside the authenticity claim made by that check.

**Prompt instructions are only one defense.** Requests keep untrusted values in the data message, disable tools, use a fixed endpoint, and require structured responses. The mocked transport tests verify those properties. They do not prove that a model will resist embedded instructions, misleading context, or persuasive forged audits. A separate fresh-model adversarial evaluation is required for that claim, with failures retained and a declared model/version and scoring method.

**Deployment adds a separate attack surface.** These tests cover the local CLI/library and the included transports. They do not evaluate a hosted login system, public upload API, multi-tenant process isolation, dependency supply chain, rate limiting, or an operator's secrets and filesystem permissions. An automatic publishing service needs its own review of those boundaries before the local tool's results are used as a security guarantee.

## Reproduce

From the repository root:

```bash
PYTHONPATH=src python -m unittest discover -s tests -p 'test_adversarial_security.py' -v
PYTHONPATH=src python benchmarks/security-2026-12-02/run_probes.py --out /tmp/government-watch-security-results.json
```

The probe runner records the tested production-file hashes, its own hash, the regression-test hash, limits, observed outcomes, and elapsed times. It exits nonzero when a defense fails or an acknowledged boundary behaves differently from its recorded expectation. Preserve the committed baseline and result records when testing a future version; write new results to a separate path.
