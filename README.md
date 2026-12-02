# Government Watch 🔎

**Follow changes to proposed law. Inspect the evidence.**

Government Watch compares two supplied versions of a Canadian federal bill and
produces a report about changes to powers, duties, privacy, oversight,
eligibility, definitions, penalties and commencement. Every accepted finding
includes exact quotations. Code checks the quotations; a separate reviewer
assesses their meaning and context.

**Version `0.1.0a1`: runnable, offline-tested developer alpha.** Live model
accuracy has not been evaluated. Bundled candidate and review responses are
assistant-authored expected fixtures, not independent legal review.

## Try it

Requires Python 3.11+. These commands work in a Linux terminal, including
Chromebook Linux. Installation downloads dependencies; the demo uses no
network, API key or inference credits.

```sh
git clone https://github.com/Bropdrop/Government-Watch-.git
cd Government-Watch-
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
government-watch demo --out out/demo
```

Open `out/demo/report.html`. Expected result: **5 candidates, 4 accepted findings,
1 deliberately rejected misleading quotation**. Replaying recorded responses
tests the application gate; it does not measure model detection accuracy.

Read committed reports:

- [Synthetic example](examples/synthetic/report.md)
- [Historical Bill C-234 example](examples/real/report.md)
- [Historical source scope and reconstruction](examples/real/README.md)

## Implemented

| Capability | Behavior |
| --- | --- |
| Identity | Matching Parliament, session, bill number and language required. |
| Scope | Full bill or named clauses, with explicit supplied completeness. |
| Raw diff | Unreviewed wording differences without a model. |
| Analyst | Versioned legislative prompt proposes substantive changes. |
| Evidence | Exact unique quotations, computed offsets and context quotes. |
| Review | Separate checks for meaning, negation, scope, absence claims and neutrality. |
| Acceptance | Every required check must pass; an approve string cannot override failure. |
| Replay | Canonical hashes bind reviews to the pair and complete finding. |
| Reports | JSON, Markdown and standalone HTML; rejected and unreviewed counts remain visible. |
| Limits | Input, candidate, API-call and output bounds; no silent truncation. |

The first five findings receive prominence; **all accepted findings remain
visible**. Reaching the separate candidate ceiling marks coverage incomplete.
The report displays supplied version/stage labels. It does not independently
establish current legislative status or whether a provision is in force.

## Historical C-234 example

The repository preserves Parliament HTML snapshots for **C-234, 44th Parliament,
first session**, at first reading on February 7, 2022 and as passed by the House
of Commons on March 29, 2023. Only clause 1(1), including proposed paragraph
(b.1), is compared. The finding describes changed building-use wording; it
does not establish new tax eligibility, the whole Act's effect or current law.
See [the source record](docs/SOURCES.md).

```sh
python examples/real/verify_sources.py
government-watch verify examples/real/pair.json \
  --candidates examples/real/candidates.json \
  --audits examples/real/audits.json \
  --out out/real
```

The source check reconstructs exact excerpts from saved HTML and verifies
hashes. Review records are assistant-authored expected fixtures. Replaying
them is not independent semantic review.

## Commands

Prefix each command with `government-watch`.

| Command | Purpose |
| --- | --- |
| `demo --out out/demo` | Packaged synthetic replay, offline. |
| `validate PAIR.json` | Check supplied identity, dates and completeness. |
| `diff PAIR.json` | Print unreviewed wording differences. |
| `prepare PAIR.json --out out/prepared` | Export prompts, schemas and bound input. |
| `verify PAIR.json --candidates CANDIDATES.json --audits AUDITS.json --out out/review` | Validate and replay supplied responses. |
| `analyze PAIR.json --model MODEL --out out/live` | Bounded analyst/auditor API calls. |
| `schemas --out out/schemas` | Export public JSON schemas. |

Use [the synthetic pair](examples/synthetic/pair.json) as an input template.
Prepared requests separate trusted instructions from an `input` data object
containing `pair` and `candidate_limit`. Preparation performs no analysis.

## Optional model analysis

Configure `OPENAI_API_KEY` in your local environment using your preferred secret
manager. Keep it out of source files, pairs, issues and commits. Choose a model
available to your account that supports Responses structured outputs.

```sh
government-watch analyze examples/real/pair.json \
  --model YOUR_RESPONSES_MODEL \
  --candidate-limit 5 \
  --max-calls 6 \
  --max-output-tokens 3000 \
  --out out/live
```

This sends the supplied material to OpenAI and uses API credits. Calls are
separate and stateless, with strict JSON schemas, no tools, `store=false`, no
redirects and no automatic retries. Document content is untrusted data.

Defaults: 20 candidates; 21 API attempts; 5,000 output tokens/call; 220,000
serialized request characters; 60-second network-operation timeout. Failed
requests may incur charges. **These are resource limits, not a dollar-spend cap
or total wall-clock guarantee.** Separate calls can share model blind spots.

## Evidence and exit status

Output: `report.json`, `report.html`, `report.md`, `pair.json`, `manifest.json`.
A valid analyst response also produces `candidates.json` and hash-bound
`audits.json`. JSON retains all candidates, including rejected ones.

Offsets use Unicode code points: start inclusive, end exclusive. Quotes match
retained text exactly after JSON decoding. Text hashes cover UTF-8; structured
hashes use sorted-key compact JSON with `ensure_ascii=False`.

Exit `0`: completed within supported scope. Exit `2`: invalid input, failure,
incomplete coverage or a report needing attention. Completed reports can have
accepted and rejected candidates; inspect counts and coverage. Use a fresh
output directory for separate runs and check the exit code. Old files do not
prove that a new run succeeded.

## Validation and limits

```sh
python -m unittest discover -s tests -v
python examples/real/verify_sources.py
```

**77 offline tests** cover contracts, evidence, provider mocks, CLI and report
rendering. CI runs them and both demos on Python 3.11–3.13. See
[validation](docs/VALIDATION.md) and [the handoff log](docs/PROGRESS.md).

- Source URLs and completeness flags are supplier assertions. General source
  acquisition/authentication is not implemented.
- The historical fixture has a reproducible, scoped extraction recipe.
- English-to-English and French-to-French inputs are accepted. Bundled examples
  are English, and explanation prompts produce English prose.
- Exact matching cannot prove an interpretation. Semantic review can fail and
  cannot detect every omitted finding.
- Prompt/data separation and inert output are tested. Live-model resistance to
  adversarial document instructions has not been established.
- Current-law determination, constitutional analysis, personal legal advice,
  political intent and predictions are outside the comparison contract.

## Next milestones

Official acquisition, independently annotated evaluation, live-model
qualification, amendment/vote links, proposed regulations and provincial
adapters. These are future work. The same evidence standards apply to every
party and government.

MIT-licensed software. Parliament source material retains its applicable terms
and attribution; the software licence does not relicense third-party documents.
