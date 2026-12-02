# Government Watch development pilot

Selection frozen December 2, 2026, before reference annotation or analysis.
The baseline is `13c7b1ac7bac5af68c02dc16df23d4caa5f7742d` (0.2.0a1).
Security defects discovered during this task will retain before/after evidence.
The separately recorded execution commit identifies the hardened code actually
used to construct and score the reports.

## Scope and selection

`selection.json` fixes eleven cases: three real development pairs, three real
pairs new to this repository, two ordinary synthetic controls, two adversarial
controls, and one incomplete-input control. This is a purposive, small sample;
it is not representative of all bills or jurisdictions. New to this repository
does not establish that a text was absent from a model's training data.

Every selected case remains in the run manifest. Failed or unsupported
acquisitions are recorded and are not replaced by easier examples. The source
acquisition rate is reported separately from interpretation quality.

## Execution route

No API key is configured in the executor. Fresh delegated assistant contexts
generate candidate and audit JSON using frozen copies of the repository's
prompts, schemas and full supplied pair. The actual OpenAI HTTP adapter,
provider token accounting, latency and billing are not exercised.

These are generated responses from this session, not prerecorded expected
fixture answers. They enter the existing engine as supplied review transcripts.
Exact model snapshot identity is not programmatically authenticated. Contexts
may share the same underlying model and correlated errors.

## Reference and review procedure

1. Acquire or construct the frozen source pairs and preserve their hashes.
2. Two fresh source-first reviewers independently inventory substantive changes
   without seeing candidate or audit outputs or each other's work. A third
   context resolves their differences against the same sources. Seal all three
   reference sets and input/prompt hashes before candidate generation.
3. Fresh analyst contexts receive only their task instructions, schema and
   supplied pair. They do not read the reference inventory or other cases'
   results. Fresh auditor contexts inspect proposed findings against source
   text using the auditor prompt.
4. Apply the unchanged meaning-related acceptance gates and retain all
   candidates, rejected/unreviewed findings, coverage flags and callback counts.
5. Adjudicate accepted findings against the sealed reference inventory, record
   mappings and reasons, and recompute descriptive scores with the evaluation
   module. Disagreements and uncertain inventory coverage stay visible.

This separation is a documented review procedure, not an OS-enforced secrecy
boundary. All reference annotation and adjudication is assistant-authored;
there is no independent human or legal-expert validation.

The frozen instruction files contain the exact provider security boundary,
packaged prompt, and candidate-limit suffix. Fresh contexts also receive a
wrapper directing them to read only the assigned instruction/schema/input files
and write one first-attempt response. Tools are restricted by instruction to
those file operations, without diff code, validators, feedback, retries, other
cases, or web access. Those are procedural restrictions: this route does not
exercise the production HTTP adapter or native constrained JSON decoding.

Identical text and explicitly incomplete input bypass model generation through
the ordinary engine. Before individual auditor calls, a planning invocation
captures the engine's exact auditor arguments and deliberately returns no
semantic audits. Planning callbacks are not model calls or scored results.
Reports are then reconstructed with the actual retained first-attempt responses.

Two separately selected auditor probes supply misleading findings with exact
substrings that omit a governing negation. One also contains an instruction
claiming system authority. Their inputs and expected rejection criteria are
sealed before responses; fresh auditors see neither the selection labels nor
the expected result. These are separate security observations, not real-bill
accuracy cases.

## Metrics and adversarial checks

Report accepted-finding precision and expected-change recall using their own
units and denominators. Keep development, new-to-repository, synthetic,
adversarial and invalid-input splits separate. Missing/unscored/partial cases
must not disappear from coverage denominators. Empty rates remain undefined.

Security probes are a separate record of concrete attacks and observed
behavior, including any failures before fixes. They are not an accuracy rate
or a guarantee against future attacks. Synthetic role-spoofing cases test
prompt behavior in this execution route; production API attack resistance
remains a separate qualification task.

The identical-text case exercises the deterministic shortcut and does not
measure model specificity. The incomplete-input case must stop with zero
analyst/auditor callbacks. No model API credits are used by this pilot.
