# Government Watch 🔎

**Follow changes to proposed law. Inspect the evidence.**

Government Watch retrieves supported official Canadian federal bill publications,
compares two versions, and
produces a report about changes to powers, duties, privacy, oversight,
eligibility, definitions, penalties and commencement. Every accepted finding
includes exact quotations. Code checks the quotations; a separate reviewer
assesses their meaning and context.

**Version `0.6.0a1`: marginal notes, inline annotations and nested amendment scope.**
Profile 1.3 recovers all three previously rejected development pairs. On six
newly selected pairs, both profiles 1.2 and 1.3 reconstruct **2/6**: two complete
pairs pass and four remain unavailable after later-publication HTTP 302
responses. **The fresh sample does not demonstrate a coverage increase.**
Every failure remains counted and all earlier scores are preserved. This is a
bounded developer alpha; production model API accuracy and independent human
accuracy have not been evaluated.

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

### Profile 1.3 extraction benchmark

The [latest extraction report](benchmarks/extraction-1.3-2026-12-02/RESULTS.md)
compares profiles 1.2 and 1.3 on identical retained sources:

| Selected split | Complete source pairs | Profile 1.2 reconstructed | Profile 1.3 reconstructed |
| --- | ---: | ---: | ---: |
| Three earlier failures used for development | 3/3 | 0/3 | 3/3 |
| Six new pairs after committed freeze | 2/6 | 2/6 | 2/6 |

The recovered development cases are **C-241, C-291 and C-320**. Bounded leading
paragraph marginal notes, defined terms containing insertion markup,
`reference-type="standard"` and paragraph-owned amendments now retain their
exact wording and structural context. New generated annotations identify inline
roles, exact source-block character spans, parent relationships and checked
attributes. They remain distinct from unchanged parliamentary wording.

The fresh selections were fixed before availability lookup or retrieval.
**C-242 and C-282** reconstruct under both profiles. **C-219, C-223, C-277 and
C-323** retain their earlier publications and unsuccessful later requests;
their HTTP 302 responses do not prove publication absence. The client made
20 requests and retained 16 source files, with no redirects, retries or
replacement cases. The protected runtime and execution record were committed
before retrieval, and no protected code changed after the fresh results.

The separate source-first development review passes **400 exact text blocks,
650 substantive text/tail slots, 706 rendered nodes, 137 inline annotations
and 104 projected attributes**. Publication metadata retained only in verified
raw XML is explicitly accounted for. The final frozen artifacts have their own
[retention binding](benchmarks/extraction-1.3-2026-12-02/retention_review/development-final-review.md),
separate from the preserved exploratory review. The separately sealed
[fresh retention review](benchmarks/extraction-1.3-2026-12-02/retention_review/evaluation-review.md)
passes **100 exact reading blocks, 176 structural nodes, 28 inline annotations
and 509 canonical segments** in the two complete pairs, with no unexplained
wording omissions. The four incomplete pairs retain null retention scores.
The complete fresh pairs contain no conditional amendment ancestor, nested
inline wrapper, paragraph marginal note, defined-term annotation, `Ins` element
or `SectionPiece` block; they do not independently qualify those features.

The [bounded security review](benchmarks/extraction-1.3-2026-12-02/security_review/README.md)
passes 38 parser controls, 12 harness before/after controls and two import-origin
controls. It reproduced and repaired two intermediate benchmark-record gaps:
failed attempts lacked sufficient chronology, and complete fresh sources could
claim zero requests. All controls are local and include positive cases; their
counts are not a general attack-resistance rate.

C-318 has a [separate availability investigation](benchmarks/extraction-1.3-2026-12-02/availability_c318/README.md).
Fresh evidence retains an error-route redirect and official LEGISinfo records
listing only first reading and incomplete third reading. The original result
remains unchanged; this investigation is not a replacement benchmark case.

```sh
python scripts/verify_extraction_v13.py
python scripts/verify_preserved_extraction.py
python scripts/verify_historical_extraction.py
python benchmarks/extraction-1.3-2026-12-02/retention_review/verify_retention.py --mutation-checks
python benchmarks/extraction-1.3-2026-12-02/retention_review/evaluation_review.py verify-review
python benchmarks/extraction-1.3-2026-12-02/security_review/reproduce_v13_security.py
python benchmarks/extraction-1.3-2026-12-02/availability_c318/verify_diagnostic.py
```

The new benchmark replay checks **nine selected pairs, 18 profile outcomes,
28 retained source files and seven successful bundles**. The historical wrapper
checks **535 unchanged records**, replays the original profile 1.2 benchmark
and its source-bound security checks at the preserved revision, and reconstructs
all **13** historical extraction bundles with current code. Neither previous
2/6 fresh score is changed. No model API calls or new legislative findings were
generated; extraction success does not measure semantic precision, recall or
legal accuracy.

### Preserved profile 1.2 extraction benchmark

The [preserved profile 1.2 report](benchmarks/extraction-1.2-2026-12-02/RESULTS.md)
compares profiles 1.1 and 1.2 on identical retained sources. Development recovery
and newly selected evaluation pairs are counted separately:

| Selected split | Complete source pairs | Profile 1.1 reconstructed | Profile 1.2 reconstructed |
| --- | ---: | ---: | ---: |
| Four earlier failures used for development | 4/4 | 0/4 | 4/4 |
| Six new pairs after code freeze | 5/6 | 2/6 | 2/6 |

The recovered development pairs are C-226, C-228, C-295 and C-321. In the new
split, C-275 and C-280 reconstruct under both profiles; C-241, C-291 and C-320
are rejected under both. C-318 is unavailable because its later-publication
request returned HTTP 302 and the client did not follow the redirect. This
observed request failure does not establish that the publication is absent.
All six selections remain in the denominator; no cases were replaced and no
protected code was tuned after evaluation. See the
[complete outcomes](benchmarks/extraction-1.2-2026-12-02/summary.json).

Profile 1.1 in this comparison is the retained convention running in the frozen
new code. The small, purposive sample measures extraction coverage and source
consistency. No model API calls or new legislative findings were generated;
extraction success supplies no finding-precision, recall or legal-accuracy score.

A separate source-first assistant review checked all eight development XML
outputs: **453 exact source-wording segments**, **38,428 source characters** and
**1,608 generated context segments**, including their ancestry, heading levels,
continued-definition relation and eight publication-title pairs. No concrete
retention gap was detected within that scope. Development sources informed the
implementation; their recovery is not evidence of new-source coverage. See the
[development review](benchmarks/extraction-1.2-2026-12-02/retention_review/development-review.md).

A fresh source-first assistant review checked the four successful profile 1.2
evaluation documents: **206 exact source segments**, **18,451 source characters**,
**680 generated segments** and **8 heading levels**. No retention gap was
detected within that scope; the other four pairs remain unscored. None of the
eleven new XMLs contains Clause or ContinuedDefinition nodes, and the four
successful publications use named title selectors. The fresh passes therefore
do not qualify those XML forms or legacy title tables. See the
[evaluation review](benchmarks/extraction-1.2-2026-12-02/retention_review/evaluation-review.md).

Security review reproduced quadratic repeated work when checking continued
definitions. The repair uses a per-section index; deterministic visits for
100/200/400 definition pairs fell from 10,200/40,400/160,800 to 300/600/1,200.
The [retained reproducer](benchmarks/extraction-1.2-2026-12-02/security_review/README.md)
also passes 14 XML controls, 22 publication-title controls and three scaling
inputs. These include expected acceptances as well as rejections. Ten Git and
record-consistency regressions check the strengthened execution bindings.
The separate security review was interrupted by an automated content check
before final Git sign-off; the primary worker completed the changes and ran the
checks. No final independent security sign-off or general attack-resistance rate
is claimed.

```sh
python scripts/verify_preserved_extraction.py
python scripts/verify_historical_extraction.py
python benchmarks/extraction-1.2-2026-12-02/retention_review/development_verify_retention.py
python -B benchmarks/extraction-1.2-2026-12-02/retention_review/evaluation_verify_retention.py
```

These commands use retained source bytes without network or model calls and
require the complete local Git history for revision checks. The
[protocol](benchmarks/extraction-1.2-2026-12-02/PROTOCOL.md),
[execution freeze](benchmarks/extraction-1.2-2026-12-02/execution.json) and
[run record](benchmarks/extraction-1.2-2026-12-02/run.json) bind selection,
protected code and all ten pair outcomes. Hashes and recorded time ordering
check consistency; they do not authenticate clocks or publisher signatures.

### Preserved profile 1.1 benchmark

The [earlier extraction report](benchmarks/extraction-2026-12-02/RESULTS.md)
remains unchanged: profile 1.1 recovered its three development pairs and
reconstructed **2/6** additional pairs, C-244 and C-284. Its four rejections
became the profile 1.2 milestone's development inputs. The original sources, outcomes and
three runners remain byte-identical. The historical wrapper checks 129 retained
files, replays the frozen earlier revision and reconstructs all five saved 1.1
bundles with current code. Recovery in the new corpus never rewrites the old
2/6 result or its [source-retention review](benchmarks/extraction-2026-12-02/retention_review/evaluation-review.json).

### Preserved analysis pilot

The [December 2 pilot](benchmarks/pilot-2026-12-02/RESULTS.md) preserves all eleven
selected cases, including failures. On the three real development pairs that
loaded, 13 accepted findings were supported and covered all 15 assistant-reference
changes. **Two outputs retained incomplete-coverage flags. All three selected
new-to-repository pairs failed extraction.** Headline real-bill accuracy rates
therefore remain unestablished; the conditional counts are not a general accuracy
claim. Only 3 of 6 selected real pairs reached analysis.

Those original pilot records remain unchanged. Its three failed pairs became
development inputs for the separate extraction follow-up above.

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

New bundles use profile **1.3**. Its canonical text includes generated markers
for rendered XML ancestry, source-block roles, heading levels and supported
continued-definition associations. The extraction record distinguishes these
markers from unchanged logical source wording. Publication-title evidence is
retained separately from the page's general display title and checked against
the XML. Exact quotations are checked against canonical comparison input;
generated context is not parliamentary wording or raw XML layout. Profile 1.3
also retains inline annotation roles, source-block character ranges, parentage
and checked attributes as separate generated records. Historical **1.0**,
**1.1** and **1.2** bundles reconstruct with their recorded conventions, and
mixed-profile pairs fail.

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
| XML context | Profile 1.3 retains block ancestry, source roles, continuation relations, inline spans/parentage and checked annotation attributes in generated segments. |
| Publication titles | Bounded cover/body title evidence is retained separately from general display metadata and matched to XML. |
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

The 312 offline tests pass locally and cover contracts, evidence, provider mocks, CLI, rendering,
official-source acquisition, XML extraction, manual evaluation, benchmark
accounting and adversarial code boundaries. The new extraction verifier replays
all nine selected pairs and eighteen profile outcomes, checks 28 retained source
files and reconstructs seven successful bundles. The runtime and retained-outcome
checkpoints passed CI on Python 3.11–3.13. The workflow includes the completed
fresh source-to-output review; final branch and merge checks are linked from
[PR #6](https://github.com/Bropdrop/Government-Watch-/pull/6). Local verification
and configuration are distinct from remote results at each commit. See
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

The latest six-pair result is limited by four incomplete acquisitions. A future
milestone should investigate their publication availability separately and
define any metadata-based sampling policy before retrieving new bill contents.
All prior failures and fixed denominators must remain visible. Broader XML structure/language support,
independent human annotations, production-model qualification, amendment/vote
links, proposed regulations and provincial adapters remain future work. The
same evidence standards apply to every party and government.

MIT-licensed software. Parliament source material retains its applicable terms
and attribution; the software licence does not relicense third-party documents.
