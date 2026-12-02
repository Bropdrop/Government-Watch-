# Government Watch 🔎

**Follow changes to proposed law. Inspect the evidence.**

Government Watch retrieves supported official Canadian federal bill publications,
compares two versions, and
produces a report about changes to powers, duties, privacy, oversight,
eligibility, definitions, penalties and commencement. Every accepted finding
includes exact quotations. Code checks the quotations; a separate reviewer
assesses their meaning and context.

**Version `0.3.0a1`: development benchmark and adversarial hardening.** A fresh
assistant-mediated pilot now has retained source-first references, generated
responses and measured results. The production model API and independent human
accuracy have not been evaluated. The original demos remain expected fixtures.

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

## Benchmark and security results

The [December 2 pilot](benchmarks/pilot-2026-12-02/RESULTS.md) preserves all eleven
selected cases, including failures. On the three real development pairs that
loaded, 13 accepted findings were supported and covered all 15 assistant-reference
changes. **Two outputs retained incomplete-coverage flags. All three selected
new-to-repository pairs failed extraction.** Headline real-bill accuracy rates
therefore remain unestablished; the conditional counts are not a general accuracy
claim. Only 3 of 6 selected real pairs reached analysis.

Twenty defined code-defense cases pass after fixing deep-JSON crashes, invalid
Unicode handling, blocking file reads, directional-control display spoofing and a
direct-provider input-guard bypass. Two additional trust-boundary observations
are kept outside that count. Fresh auditor contexts rejected both misleading
exact-quote probes, including one with forged system instructions; two separate
source/metadata injection controls retained their real changes. These are small,
targeted observations, not a guarantee against adversarial attacks.

```sh
government-watch benchmark benchmarks/pilot-2026-12-02 --out out/pilot-summary.json
python scripts/verify_benchmark_pilot.py
```

These commands reconstruct the retained pilot without model calls. All references
and adjudications are assistant-authored; exact model identity and independent
human review are not established. No production model API credits were used.
Read the [method](docs/BENCHMARK_METHOD.md), [security findings](docs/ADVERSARIAL_SECURITY.md)
and [machine-readable results](benchmarks/pilot-2026-12-02/summary.json).

## Retrieve an official bill

These commands make bounded requests to Parliament. They use no model API or
inference credits. Choose a new output directory for each acquisition.

```sh
government-watch versions --parliament 44 --session 1 --bill C-234

government-watch acquire --parliament 44 --session 1 --bill C-234 \
  --old first-reading --new third-reading --out out/c234

government-watch verify-bundle out/c234
government-watch diff out/c234 --out out/c234-diff.json
government-watch prepare out/c234 --out out/c234-prepared
```

The bundle retains original HTML/XML bytes, extracted text, exact XML-to-text
segments, source URLs, retrieval records and hashes. Verification reconstructs
the pair offline and rejects inconsistent or changed records. Reports and
prepared requests retain the checked acquisition provenance when given a bundle
directory.

**Automatic extraction currently supports the documented English House-origin
`C-` bill formats.** Schedules, tables, formulas, deletion markup, French and
Senate-origin XML are unsupported; encountering one rejects the complete
extraction. No oversized or unsupported bill is silently shortened.

Publication slots and legislative events can differ: C-234's `second-reading`
URL serves an **As amended by committee** publication dated November 23, 2022.
The importer checks actual document metadata, including the XML stage and date.
It does not infer current law from a URL or an assent label.

Try the [retained official acquisition](examples/acquired/c234/README.md)
offline. See [network boundaries](docs/ACQUISITION_SECURITY.md) and
[XML extraction rules](docs/XML_EXTRACTION.md).

## Implemented

| Capability | Behavior |
| --- | --- |
| Acquisition | Bounded official HTTPS; XML exports must be advertised by matching Parliament pages. |
| Reconstruction | Source bytes, metadata, canonical text, segments and pair hashes checked offline. |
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
| Evaluation | Hash-bound manual annotations; unknown or unfinished accuracy rates stay unscored. |
| Benchmark | Frozen selection, retained failures, separate split counts and reproducible offline aggregation. |
| Hardening | Bounded JSON trees, regular-file inputs, inert reports and visible directional controls. |

The first five findings receive prominence; **all accepted findings remain
visible**. Reaching the separate candidate ceiling marks coverage incomplete.
Reports display version/stage labels from the supplied pair or reconstructed
source bundle. They do not establish current legislative status or whether a
provision is in force.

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

`PAIR` can be a supplied JSON file or an acquisition bundle directory. Directory
inputs are reconstructed before use; a detached `pair.json` is treated as a
supplied file without the bundle's source checks.

| Command | Purpose |
| --- | --- |
| `demo --out out/demo` | Packaged synthetic replay, offline. |
| `validate PAIR.json` | Check supplied identity, dates and completeness. |
| `diff PAIR.json` | Print unreviewed wording differences. |
| `prepare PAIR.json --out out/prepared` | Export prompts, schemas and bound input. |
| `verify PAIR.json --candidates CANDIDATES.json --audits AUDITS.json --out out/review` | Validate and replay supplied responses. |
| `analyze PAIR.json --model MODEL --out out/live` | Bounded analyst/auditor API calls. |
| `schemas --out out/schemas` | Export public JSON schemas. |
| `versions --parliament N --session N --bill C-N` | List official publication tabs. |
| `acquire --parliament N --session N --bill C-N --old SLOT --new SLOT --out DIR` | Retrieve a fresh official source bundle. |
| `verify-bundle DIR` | Reconstruct a saved bundle offline. |
| `evaluation-template REPORT.json --out ANNOTATIONS.json` | Prepare an unreviewed annotation template. |
| `evaluate REPORT.json --annotations ANNOTATIONS.json --out DIR` | Score completed manual adjudication, or return unscored. |
| `benchmark DIR --out SUMMARY.json` | Reconstruct a retained assistant-mediated pilot; make no model calls. |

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

Comparison exit `0`: completed within supported scope. Exit `2`: invalid input, failure,
incomplete coverage or a report needing attention. Completed reports can have
accepted and rejected candidates; inspect counts and coverage. Use a fresh
output directory for separate runs and check the exit code. Old files do not
prove that a new run succeeded.

## Evaluate the analysis honestly

```sh
government-watch evaluation-template out/demo/report.json --out annotations.json
government-watch evaluate out/demo/report.json \
  --annotations annotations.json --out out/evaluation
```

The untouched template returns **unscored** with null rates and exit `2`.
A separate reviewer must inventory expected changes from the sources and judge
the accepted findings. Complete, declared independent adjudication is required
before calculating descriptive precision and recall. Reviewer independence is
recorded as a declaration, not authenticated. Assistant or synthetic annotations
are identified explicitly; a single scored report is not a product benchmark.

The [evaluation protocol](docs/EVALUATION.md) explains blinded source review,
misses, false positives, many-to-many matches, empty denominators and incomplete
runs. [Harness examples](examples/evaluation/README.md) deliberately remain
unscored. The separate [pilot](benchmarks/pilot-2026-12-02/RESULTS.md) has completed
assistant adjudications, explicit partial outputs and acquisition failures.
It does not establish production API accuracy.

## Validation and limits

```sh
python -m unittest discover -s tests -v
python examples/real/verify_sources.py
```

The 204 offline tests cover contracts, evidence, provider mocks, CLI, rendering,
official-source acquisition, XML extraction, manual evaluation, benchmark
accounting and adversarial code boundaries. CI also reconstructs the pilot,
both original demos and retained sources on Python 3.11–3.13. See
[validation](docs/VALIDATION.md) and [the handoff log](docs/PROGRESS.md).

- Supplied pair files retain caller assertions. Supported acquisition bundles
  add checked official retrieval records and reproducible extraction; offline
  hashes do not authenticate publisher signatures or recorded retrieval times.
- The historical fixture has a reproducible, scoped extraction recipe.
- English-to-English and French-to-French inputs are accepted. Bundled examples
  are English, and explanation prompts produce English prose.
- Exact matching cannot prove an interpretation. Semantic review can fail and
  cannot detect every omitted finding.
- Prompt/data separation, inert output and targeted assistant-context attacks
  are tested. General or production API attack resistance is not established.
- Current-law determination, constitutional analysis, personal legal advice,
  political intent and predictions are outside the comparison contract.

## Next milestones

Broader XML structure/language support, independent human annotations,
production-model qualification, amendment/vote links, proposed regulations and
provincial adapters. These are future work. The same evidence standards apply
to every party and government.

MIT-licensed software. Parliament source material retains its applicable terms
and attribution; the software licence does not relicense third-party documents.
