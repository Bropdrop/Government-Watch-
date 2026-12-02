# Synthetic evaluation harness example — not a benchmark

These files demonstrate how unfinished, non-independent annotations remain
unscored. They contain no measured model accuracy and no external human review.

- `report.json`: a frozen copy of the synthetic offline demonstration report.
- `annotation-template.json`: an untouched template with unreviewed decisions
  and provenance set to null, bound to the report and pair hashes.
- `fixture-annotations.json`: an assistant-authored test-fixture declaration;
  all findings remain explicitly unjudged and independence is false.
- `unscored-result.json`: the expected result, with null metric values,
  `synthetic_fixture: true`, and `non_benchmark: true`.

The expected-change inventory is intentionally unconfirmed. Its empty array
does not mean that there are no substantive changes. Reviewers must create an
independent inventory from the source texts before mapping accepted findings.

Once the evaluation commands are installed:

```sh
government-watch evaluation-template examples/evaluation/report.json \
  --out out/evaluation-template.json
government-watch evaluate examples/evaluation/report.json \
  --annotations examples/evaluation/fixture-annotations.json \
  --out out/evaluation
```

The second command must report `unscored`, not an accuracy percentage. See
[the evaluation protocol](../../docs/EVALUATION.md) for annotation fields,
source-first external review, mapping rules, and metric denominators.

The arithmetic tests in `tests/test_evaluation.py` contain simulated reviewer
declarations solely to exercise code branches. Those declarations are not
actual human evaluations and are not published here as benchmark results.
