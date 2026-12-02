# Manual evaluation: evidence before accuracy claims

The evaluation harness checks a manually adjudicated comparison against an
explicit expected-change inventory. It does not invent ground truth, call a
model, or treat overlapping quotations as proof that two changes mean the same
thing. No measured model-accuracy result is supplied by this feature.

Public Python API:

```python
from government_watch.evaluation import prepare_evaluation, score_evaluation

annotation = prepare_evaluation(report)
# A separate reviewer completes the inventory, judgments and provenance.
result = score_evaluation(report, annotation)
```

CLI integration:

```sh
government-watch evaluation-template out/review/report.json --out annotations.json
government-watch evaluate out/review/report.json --annotations annotations.json --out out/evaluation
```

## A source-first review process

1. Give an external human reviewer the two source versions and the exact
   declared scope. Keep model findings hidden during this first pass. Record
   the reviewer, date, relationship to the generation process, and method.
2. Ask the reviewer to inventory every expected substantive change in that
   scope. Each entry needs a stable ID, description, exact old/new evidence,
   and a manual explanation. An addition can have a null old quote; a deletion
   can have a null new quote. The explanation must address the claimed absence
   within the available scope. It must not infer that a changed disclosure is
   a newly occurring real-world event.
3. Confirm whether the inventory is complete for the supplied scope. An empty
   inventory is valid for an independently reviewed no-change case. Leaving
   the inventory blank without confirmation is not a no-change result.
4. Reveal the accepted findings. Judge each as `supported_change`,
   `false_positive`, or `unjudged`, with a reason. A supported finding must be
   accurate as a whole, including its context and claimed significance; a
   partly unsupported claim should not receive a full true-positive judgment.
5. For each supported finding, manually list the expected-change IDs that it
   actually covers. A shared quotation does not establish a match. Leave a
   false positive or unjudged finding with no matches. Resolve disagreements
   with a second reviewer and preserve the adjudication record.
6. Mark adjudication complete only when no judgment remains unresolved. Run
   the scorer against the unchanged report and retain the report, annotation,
   result, source scope, and their hashes together.

For a credible evaluation, sample across no-change pairs, reorganized and
renumbered text, changed exceptions and negation, commencement dates,
definitions and cross-references, genuine additions/deletions, omitted changes,
partial extraction, candidate ceilings, and adversarial document instructions.
Keep test/qualification cases separate from development examples. Report the
case-selection method, failures and abstentions, not only successful examples.
External legal expertise may be needed to adjudicate substantive significance;
the harness does not supply that expertise.

## Annotation contract

`prepare_evaluation` emits all unreviewed decisions as null. Its top-level keys
are:

| Key | Meaning |
| --- | --- |
| `schema_version` | `1.0`. |
| `report_sha256` | Canonical hash of the complete report. |
| `pair_sha256` | Hash of the unchanged supplied pair. |
| `scope` | Exact copied `kind` and `description` from the pair. |
| `review_provenance` | Reviewer declaration described below. |
| `inventory` | Completeness confirmation, scope note and expected changes. |
| `adjudication_complete` | Null until the reviewer finishes; then true. |
| `judgments` | Exactly one row for each accepted finding, bound by ID and hash. |

Provenance contains `reviewer_id`, `reviewer_kind` (`human`, `assistant`, or
`test_fixture`), `independence_declared`, `independence_basis`, `reviewed_at`, and
`method`. Dates accept `YYYY-MM-DD` or an ISO timestamp with a timezone. Methods
are `blinded_source_first`, `source_first_unblinded`, `retrospective`, or
`synthetic_fixture`. Describe the actual procedure; do not label a retrospective
review as blinded.

The inventory has `complete`, `scope_note`, and `expected_changes`. Each expected
change has `expected_id`, `description`, `old_quote`, `new_quote`, and `reason`.
At least one quote is required. Non-null evidence must appear verbatim in its
specified supplied source. That check establishes text membership only. The
reviewer remains responsible for the change's meaning, scope and absence claim.

Each finding judgment has `finding_id`, `finding_sha256`, `disposition`,
`expected_change_ids`, and `reason`. Unknown/missing/duplicate finding IDs,
duplicate mapping entries, unknown expected IDs, mismatched hashes, changed
scope, extra schema keys, and stale report bindings are rejected with
`ContractError`. Repeated expected IDs and identical repeated expected-change
records are also rejected. Semantic duplicates with different descriptions
still require human inventory cleanup; software cannot prove that two entries
describe different changes.

Valid but unfinished annotations return `status: unscored`, explicit reasons,
and null metric values. Missing complete-inventory confirmation, unresolved
judgments, absent reasons, or incomplete independence provenance cannot produce
a scored result. An unknown expected-inventory denominator remains null.

## Two units, two denominators

**Finding precision** counts accepted findings:

`supported accepted findings / all accepted findings`

**Expected-change recall** counts distinct expected substantive changes:

`expected changes covered by at least one supported finding / all expected changes`

A finding can cover more than one expected change. More than one accurate
finding can cover the same expected change. Each accepted finding counts once
for precision, and each expected change counts once for recall. The number of
mapping edges is never used as a numerator. These are different annotation
units, so the harness does not combine them into an F-score.

An empty denominator produces a null value with an explanation, never 100%.
For example, an adjudicated no-change case with no accepted findings has
undefined precision and undefined recall. A complete expected inventory with
three changes and no accepted findings has undefined precision and zero recall.
These examples explain arithmetic; they are not measured product results.

The result exposes numerators, denominators, units, false-positive finding IDs,
missed expected-change IDs, and the declared source scope. It also repeats the
report's status, coverage flags, candidate-limit state, reviewer mode and
unreviewed-candidate count. When a run is truncated, incomplete, failed or
otherwise unresolved, any rates describe the **observed partial output** only.
They must not be presented as the quality of a completed analysis.

## Independence and benchmark limits

`independence_declared: true` is required for a scored result, together with a
reviewer identity, kind, basis, date and method. The result always states
`declared_not_authenticated` and `authenticated: false` when that declaration is
present. Hashes establish consistency; they do not authenticate a reviewer or
prove that independent review actually occurred.

Assistant adjudication is labeled assistant-authored, not external human
review. It may share the generating model's errors. A `test_fixture` reviewer
or `synthetic_fixture` method remains unscored: synthetic harness annotations
cannot establish independent adjudication. Synthetic input is also identified
even if someone declares human review of it.

Every result has `non_benchmark: true`. A single report's descriptive score does
not establish general model accuracy, representative coverage, or legal
correctness. Replay reports cannot measure live model detection. Any larger
benchmark requires its own independently reviewed corpus, sampling protocol,
model/prompt version record, and treatment of failed and incomplete runs.

The files in `examples/evaluation/` are explicitly synthetic **harness fixtures**.
They demonstrate the template and unscored guard, not AI accuracy. Unit tests
use simulated reviewer declarations to exercise arithmetic and failure gates;
those declarations do not refer to real human adjudication.
