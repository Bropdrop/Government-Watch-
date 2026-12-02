# Government Watch alpha implementation contract

This describes the developer alpha (2026-12-02). The core pair/finding contracts
remain stable across versions 0.1 and 0.2; the latter adds acquisition bundles
and manual evaluation.

## Scope

Python 3.11+, standard library plus `jsonschema`. Local CLI. Supplied versions of
the same Canadian federal bill, compared in one language. No automatic
publication or execution of document instructions. Optional OpenAI Responses API
adapter, explicit model choice, bounded calls and tokens. Supported official
XML acquisition is a separate bounded adapter. No API calls in tests
or the offline demo. Tests use unittest. This is an alpha, not a legal-effect or
current-law determination.

## Pair input (all keys required; extra keys rejected)

```
{
  "schema_version": "1.0",
  "comparison_id": "example",
  "jurisdiction": "CA-federal",
  "comparison_type": "bill_versions",
  "origin": "synthetic" | "supplied",
  "scope": {"kind": "full_bill" | "selected_clauses", "description": "..."},
  "old": Document,
  "new": Document
}
Document = {
  "parliament": 44, "session": 1, "bill_number": "C-234", "language": "en",
  "version_label": "First reading", "published_at": "YYYY-MM-DD",
  "source_url": "https://...", "text": "...",
  "completeness": "complete" | "incomplete" | "unknown"
}
```

Completeness is the supplier's assertion about the declared scope, not verified
acquisition. Source URLs are metadata; supplying a URL does not prove the text
was downloaded from it. The core preserves this limitation in every report.
Both document identities must match, dates must be ordered, and complete scope
is required. A missing/truncated input is invalid/incomplete, never a deletion.

## Analyst response

```
{"findings": [Finding], "coverage_complete": true, "candidate_limit_reached": false}
Finding = {
  "finding_id": "f1",
  "change_type": "addition" | "deletion" | "rewording",
  "category": Category,
  "review_priority": "high" | "medium" | "low",
  "headline": "...",
  "old_quote": "..." | null,
  "new_quote": "..." | null,
  "old_clause": "..." | null,
  "new_clause": "..." | null,
  "what_changed": "...",
  "why_it_may_matter": "...",
  "context_quotes": [{"side": "old" | "new", "quote": "...", "role": "..."}]
}
```

Category enum: scope_and_definitions, rights_duties_and_permissions,
eligibility_and_benefits, taxes_fees_and_funding, enforcement_and_penalties,
government_powers, oversight_appeals_and_review, privacy_and_disclosure,
commencement_and_transition, other_substantive_change.

The code finds exact quote occurrences. Ambiguous multiple occurrences are held
for review (choose a longer quotation); offsets are computed by code, in Python
Unicode code points, start inclusive/end exclusive. Null quote/clause pairs
must agree and operation types must match. Context quotes obey the same exact
matching rule. Rewordings with identical/format-only quote text are rejected.
Exact counterpart searches are hints only, not proof of semantic equivalence.

## Auditor response (one finding)

```
{"checks": {CheckName: {"pass": true, "reason": "..."}},
 "verdict": "approve" | "reject", "suggested_fix": "..."}
```

Check names: real_change, context_preserved, summary_accurate, category_correct,
priority_defensible, neutral_tone, significance_grounded, scope_and_status,
absence_supported.

The code requires every check and computes acceptance from booleans; an approve
string cannot override a failed check. Auditor text is untrusted. The report
binds every finding and review to pair hash, finding hash, and reviewer mode.
Replay files cannot be mistaken for independently verified live model runs.

## Core API

- `contracts.py`: schemas, strict JSON loading and validation, constants.
- `engine.py`: `analyze_pair(pair, analyst, auditor, *, candidate_limit=20,
  display_limit=5, max_chars=100000) -> dict`; `analyst(pair, limit)` and
  `auditor(pair, finding)` callables. `diff_pair(pair)` returns raw wording diff.
- `cli.py`: `demo`, `diff PAIR`, `prepare PAIR --out DIR`,
  `verify PAIR --candidates FILE --audits FILE --out DIR`,
  `analyze PAIR --model MODEL --out DIR`, `validate PAIR`.

## Report envelope for renderer

```
{
 "schema_version": "1.0", "tool_version": "0.2.0a1",
 "comparison_id": "...", "analysis_status": "complete"|"incomplete"|"failed",
 "outcome": "findings"|"no_verified_findings"|"needs_review"|"failed",
 "review_mode": "fixture_replay"|"supplied_review"|"live_model",
 "pair_sha256": "...", "source_hashes": {"old":"...","new":"..."},
 "pair": Pair,
 "findings": [Finding plus "evidence": {"old": Span|null,"new": Span|null,
                 "context": [Span]}, "finding_sha256":"..."],
 "reviews": [{"finding_id":"...","accepted":true,"deterministic":{},
              "audit": AuditorResponse|null,"reasons":[]}],
 "counts": {"proposed":0,"approved":0,"rejected":0,"unreviewed":0,
            "displayed":0,"not_displayed":0},
 "coverage": {"input_complete":true,"analyst_complete":true,
              "candidate_limit_reached":false},
 "limitations": ["..."], "errors": [], "provenance": {}
}
Span = {"start": 0,"end": 10,"quote":"...","side":"old"|"new"}
```

All approved findings are kept in JSON. The renderer displays the first
`counts.displayed` prominently (configurable from one to five) and the rest separately. No-result phrasing is
always limited to supplied scope; audit rejection/coverage gaps stay visible.

## Supporting modules and fixtures

`parliament_http.py` retrieves and discovers only supported official publication
pages and their exact advertised XML exports. `parliament_xml.py` parses a
bounded observed vocabulary into canonical text and exact segment mappings.
`acquisition.py` creates fresh source bundles and reconstructs them offline.
See [acquisition](ACQUISITION_SECURITY.md) and [extraction](XML_EXTRACTION.md).

The existing CLI pair argument accepts a JSON file or bundle directory. Directory
inputs are reconstructed first; checked source metadata appears under
`provenance.source_acquisition`. Output collision checks protect retained inputs
before file writes or model requests.

`evaluation.py` prepares hash-bound manual annotations and scores completed
adjudication. It does not provide ground truth or authenticate reviewer
independence. See [the evaluation contract](EVALUATION.md).

The versioned instructions live in `src/government_watch/prompts/`. The
`examples/` directory retains source pairs, candidate responses, bound audits
and rendered reports. `docs/SOURCES.md` records source scope and provenance.

`provider.py` exposes `OpenAIReviewer(model, *, max_calls=21, max_input_chars=220000,
max_output_tokens=5000, timeout=60)` with `.analyst(pair, limit)`,
`.auditor(pair, finding)`, `.provenance()`. Its tests use mocked HTTP transport;
no paid calls were made during this build.

`render.py` exposes `render_html(report)->str` and
`render_markdown(report)->str`; design notes are in `docs/REPORT_DESIGN.md`.
HTML is a standalone evidence report
with escaped text, safe https links, no scripts or remote assets. Clear status,
synthetic/replay labels, exact quotes, assumptions, and rejected findings.

The CI workflow runs the offline test suite, source reconstruction and example
replays without model credentials.
