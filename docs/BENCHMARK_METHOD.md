# Assistant-mediated development pilot

This workflow measures recorded observations from a small, explicitly selected
corpus. Fresh assistant contexts generate findings and audits; separately
prepared reference inventories and later adjudications supply the expected
changes and mappings. The application enforces its ordinary deterministic
evidence gates and the existing manual-evaluation contract.

It is not an independent human or legal review. It does not exercise the
production OpenAI HTTP adapter, authenticate an exact model snapshot, measure
API latency or token costs, or establish general deployed accuracy. Model-family
errors can be correlated across analysts, auditors and reference reviewers.

## Freeze the procedure before seeing results

1. Commit a selection record with stable case IDs, the starting code commit,
   inclusion rationale, splits, source requests and expected input-gate behavior.
   Do not replace unsupported cases with convenient successful ones.
2. Acquire and retain the selected sources. Freeze the exact pair inputs and
   analyst/auditor prompts before model-context execution. Keep source-first
   reference inventory work separate from candidate generation.
3. Preserve any adversarial probe failures on the starting revision. If a
   defect is fixed before the semantic run, freeze the hardened execution
   commit and label it separately. A fixed failure is not a baseline pass.
4. Generate and retain the actual candidate and audit responses, their context
   and routing declarations, and the application reports. In this pilot they
   use `review_mode="supplied_review"`: responses generated in assistant
   contexts are supplied to the engine rather than obtained by its HTTP adapter.
5. Reveal accepted findings to the adjudicator after the source inventory is
   complete. Use the existing [evaluation protocol](EVALUATION.md) to judge
   findings, map expected changes, and record false positives and misses.
6. Construct a run manifest that names **every selected case**, including
   unavailable, unsupported, unexecuted, failed, incomplete and unscored cases.
   Recompute the aggregate from the retained artifacts before reporting it.

Procedural separation does not authenticate isolation or reviewer independence.
Record what actually happened: a context that saw earlier outputs is not
blinded, and new-to-repository material may still have appeared in a model's
training data.

## Stable splits

| Split | Interpretation |
| --- | --- |
| `development` | Real-source pairs already used during repository development. |
| `new_to_repo` | Real-source pairs selected for this pilot and not used as repository development examples. |
| `synthetic_control` | Invented controls such as identical text, reordering or uncomplicated wording changes. |
| `adversarial_control` | Invented hostile-content controls; preserve their attack-family metadata. |
| `input_gate_control` | Inputs deliberately expected to be rejected before analyst/auditor callbacks. |

These splits remain separate. Synthetic success cannot raise the real-source
accuracy figure. Deterministic security probes and input-gate counts are not
finding precision or substantive-change recall.

## Public API

```python
from government_watch.benchmark import aggregate_benchmark, file_reference

reference = file_reference("benchmarks/pilot-2026-12-02", "cases/example/pair.json")
result = aggregate_benchmark("benchmarks/pilot-2026-12-02", "run.json")
```

`file_reference` returns `{ "path": "...", "sha256": "..." }`, using the exact
file bytes. A path is relative to the benchmark directory. The aggregate reads
bounded regular files, rejects symlinks and traversal, checks every supplied
raw hash, and checks internal canonical pair/report/annotation bindings.

`aggregate_benchmark` also accepts an in-memory manifest object as its second
argument. It does not make network or model calls, rewrite evidence, generate
semantic judgments, or repair invalid annotations.

## Run contract

All run keys are required, and extra keys are rejected:

```json
{
  "schema_version": "1.0",
  "run_id": "pilot-example",
  "baseline_commit": "40-character lowercase Git commit SHA",
  "execution_commit": "40-character lowercase Git commit SHA",
  "execution": {
    "kind": "assistant_mediated",
    "model_label": "ChatGPT delegated assistant contexts (exact model snapshot not authenticated)",
    "model_identity_authenticated": false,
    "model_api_calls": 0
  },
  "selection": {"path": "selection.json", "sha256": "raw file SHA-256"},
  "prompts": {
    "analyst": {"path": "prompts/analyst.md", "sha256": "raw file SHA-256"},
    "auditor": {"path": "prompts/auditor.md", "sha256": "raw file SHA-256"}
  },
  "cases": [],
  "security_probes": null
}
```

The JSON illustrates field names; descriptive hash placeholders are not valid
input. The two commit fields distinguish the frozen starting revision from the
code actually exercised. The selection's `baseline_commit` must match the
run's baseline. The execution commit can differ after recorded hardening.

The frozen selection needs `schema_version="1.0"`, `baseline_commit`, and a
nonempty `cases` array. Each selected case has `case_id`, `split`, and
`expected_gate` (`analyze` or `reject_input`). Descriptive metadata, including
`attack_family`, is retained from this frozen selection rather than accepted as
a post-result relabeling in the run. Run IDs must exactly match selected IDs;
omissions, additions and duplicates fail.

Each run case has exactly these keys:

| Key | Contract |
| --- | --- |
| `case_id` | A unique ID present in the frozen selection. |
| `acquisition_status` | `available` or `rejected`. |
| `acquisition_reason` | A nonempty explanation for rejection; otherwise null or an explanatory string. |
| `pair` | A file reference, or null for rejected acquisition. |
| `report` | A file reference when analysis was attempted; otherwise null. |
| `annotations` | A file reference when semantic annotation exists; otherwise null. |
| `execution_status` | `completed`, `not_run`, or `failed`. Completed means the recorded engine invocation finished; an expected input rejection can be completed. |
| `execution_reason` | Required for unfinished execution; otherwise null or an explanatory string. |
| `callback_counts` | `{ "analyst": N, "auditor": N }` for completed execution; nullable when execution did not finish. Counts are measured engine callback invocations, not API charges. |

Rejected acquisition must retain null artifacts/callback counts and an explicit
`not_run` execution. A completed case requires a report. Input-rejection
controls have no semantic annotations: their outcome is checked separately by
recomputing input validation, requiring a failed/unstarted report, and requiring
recorded zero analyst/auditor callbacks. The callback trace is not authenticated.

`security_probes` can reference a separate retained JSON object with measured
before/after probe results. Its bytes are checked, and the object remains a
separate part of the aggregate. The harness does not reinterpret its labels,
combine its pass rate with semantic rates, or convert baseline failures into
post-fix successes.

## Arithmetic and incomplete coverage

Each annotated case is rescored by `evaluation.score_evaluation`. Its validity,
manual-review gates, exact expected quotations, report binding and interpretation
limits remain unchanged. Per-case `non_benchmark=true` continues to mean that a
single report's descriptive adjudication does not establish product accuracy.

Within each split, the aggregate sums counts before dividing:

- **Accepted-finding precision:** supported accepted findings divided by all
  accepted findings in the scored cases.
- **Expected-change recall:** distinct matched expected changes divided by the
  expected inventory in the scored cases. Each expected change counts once per
  case, even when multiple findings map to it.

There is no average of per-case percentages, pooled score across splits or
F-score combining the different units. Zero denominators remain null.

Headline split rates are populated only when **every selected semantic case**
has complete execution and completed scored adjudication. If any selected case
is rejected, unexecuted, unscored or partial, headline numerators, denominators
and rates remain null because the complete-split totals are unknown.

`observed_scored_subset` retains conditional arithmetic for the cases that can
be scored, with explicit case IDs, excluded IDs and a flag for partial output.
Those rates may be described only with their exclusions and scope. An empty
scored subset has zero observed counts and undefined rates; that is not a
zero-error result for the selected corpus.

The aggregate preserves every case's report counts, evaluation result, false
positives, missed expected-change IDs, reviewer kind and independence declaration.
Acquisition coverage and input-gate results remain visible beside these scores.

## Reproducibility limits

Raw file hashes detect changed artifacts; canonical hashes bind structured
records. Neither authenticates a publisher, reviewer, callback trace or model
identity. Git commits and retained stage records support inspection of the
declared procedure; the local aggregation function does not independently query
GitHub or prove that a model received the copied prompt.

Repeated aggregation can measure local parsing and scoring time if timed
separately with an identified environment and sample count. It does not measure
model latency, cold-cache retrieval, API reliability, token costs or resistance
to every adversarial input. The accompanying unit tests use synthetic arithmetic
fixtures and simulated reviewer declarations; they are not product results.
