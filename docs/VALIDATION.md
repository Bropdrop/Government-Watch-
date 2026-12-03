# Alpha validation record

## Milestone 6: version 0.6.0a1

December 2, 2026 (America/Halifax; fresh request records use UTC December 3).
**312 offline tests pass locally.** Profile 1.3 recovers C-241, C-291 and C-320
with bounded marginal-note placement, defined-term insertion annotations,
external-reference values and paragraph-contained amendment scope. Exact
logical text blocks remain contiguous; separately typed generated context
records inline roles, Unicode spans, parent ordinals and checked attributes.
Profiles 1.0–1.2 retain their historical reconstruction behavior.

| Split | Complete source pairs | Profile 1.2 reconstructed | Profile 1.3 reconstructed |
| --- | ---: | ---: | ---: |
| Three retained failures used for development | 3/3 | 0/3 | 3/3 |
| Six new pairs retrieved after freeze | 2/6 | 2/6 | 2/6 |

**The fresh sample does not demonstrate increased extraction coverage.**
C-242 and C-282 are available under both profiles. C-219, C-223, C-277 and C-323
remain unavailable after later-publication HTTP 302 responses. These failures
are counted in the six-case denominator and do not establish publication
absence. No redirects, retries or replacements were used. There are no parser
rejections among the two complete fresh pairs; incomplete pairs received no
complete-pair extraction assessment. Acquisition retained **20 fresh requests
and 16 source files**. Development reused twelve prior files without requests.
No model API calls or new legislative findings were generated.

Selection was committed at `d0c2c390d0ce40d85eb065d6a262933b5706ea76` before
availability lookup or retrieval. Runtime and 23 protected files are bound to
`6c6a3ebb91905bcb731117953cfff2d5b6a03a68`. The execution record was committed at
`1f526941beb16be838c281827e0bd6759a3c45cd` before new requests. The fresh source
inventory was sealed at `26d1f6203a4bdb5370d9bcfe9396d84678158fa5` before fresh
extraction/output inspection. Protected code was not changed after evaluation.
The [execution record](../benchmarks/extraction-1.3-2026-12-02/execution.json),
[run](../benchmarks/extraction-1.3-2026-12-02/run.json),
[summary](../benchmarks/extraction-1.3-2026-12-02/summary.json) and
[results](../benchmarks/extraction-1.3-2026-12-02/RESULTS.md) retain these bindings.

### Separate source retention

The development source inventory was sealed at
`9be175568d131b06b591d54778d5000db300cae6` before its reviewer saw outputs.
The final frozen-bundle review passes **400 exact source blocks, 650/650
substantive direct slots, 706 rendered nodes, 137 inline annotations and 104
projected attributes**. Source wording totals **32,979 code points**. It
separately accounts for 69 publication-metadata slots, 108 metadata elements and
45 metadata attributes retained in checked raw XML. Ten semantic mutation
controls detect their intended error without relying on hash rejection.
The original exploratory review remains unchanged and a new
[final report](../benchmarks/extraction-1.3-2026-12-02/retention_review/development-final-review.md)
binds the actual frozen artifacts. The verifier uses standard-library logic
and source-derived expectations, without importing production parsing code.

The fresh inventory covers **all six selections, eight XMLs and eight HTMLs,
1,388 XML elements, 1,106 direct text/tail slots and 218 attributes**. Its SHA-256
is `e2a4316ae4929f67d0dcd295bff5ca6ca2fb6f005d3a58e8f7b91b30c1f015fb`.
Every lexical node/text range was reproduced before output inspection. The
completed [fresh review](../benchmarks/extraction-1.3-2026-12-02/retention_review/evaluation-review.md)
passes **4,396 source-bound checks** with zero failures. Across the four
successful source versions it verifies **100 exact reading blocks, 176
structural nodes, 28 inline annotations and 509 canonical segments**. All 20
marginal notes, eight heading scopes and six amendment containers preserve
their ownership and full ancestry. The four incomplete pairs retain null
retention scores; their partial sources contribute no positive pair result.

The review distinguishes 146 non-whitespace occurrences retained exactly in
canonical text from 46 identification-metadata occurrences retained only in
the archived XML. It likewise accounts for 33 canonically annotated attributes
and 30 metadata/root attributes retained in the archive. No unexplained
non-whitespace omission was found. Every inspected version preserves its XML
long title and separate HTML discovery title provenance.

The complete fresh pairs contain no conditional amendment ancestor, nested
inline wrapper, paragraph marginal note, defined-term annotation, `Ins` element
or `SectionPiece` block. Those features have zero opportunities in the reviewed
outputs and remain supported by development/control evidence only. More
complex retained first readings do not qualify a pair whose later source is
unavailable.

These are procedurally separate assistant reviews, not independent human,
legal or production-model qualification. Raw archival recoverability and
canonical substantive retention are distinct claims.

### Bounded security and record consistency

The [separate review](../benchmarks/extraction-1.3-2026-12-02/security_review/README.md)
passes **38 parser controls, 12 harness before/after controls and 2 import-origin
controls**, plus 14 focused test methods in the ordinary suite. Exact default
boundaries are checked at 2,000,000/2,000,001 XML bytes, depth 64/65, canonical
code points 100,000/100,001 and tree-parser elements 50,000/50,001. The last is
not a claim that 50,000 annotations can be fully rendered below the separate
canonical bound. For 100/200/400 repeated term/insertion pairs, deterministic
text-helper visits are 919/1,819/3,619. These bounded observations establish no
universal complexity or attack-resistance rate.

Two concrete intermediate record gaps were reproduced and repaired before
freeze: an unavailable execution could predate the freeze, and a complete
fresh acquisition could claim zero requests. Attempt starts/finishes, source
response times, sequential request timing, execution time and request counts
now reconcile. Positive controls remain accepted. An import-location guard
checks that loaded package modules correspond to the protected source tree;
it does not attest Python, dependencies or loaded bytecode. Exact intermediate
scripts and observations remain archived. Recorded clocks, Git bindings and
hashes establish consistency, not authenticated external activity.

### C-318 availability, kept separate

The [separate diagnostic](../benchmarks/extraction-1.3-2026-12-02/availability_c318/README.md)
retains four bounded direct requests and full raw responses. The selected
third-reading request redirects to Parliament's error route and was not
followed. Official LEGISinfo HTML/JSON list only first reading, mark third
reading incomplete and record that its order was discharged April 30, 2024.
This supports unavailability on the inspected official surfaces; it does not
prove absence from every archive or alter the earlier benchmark result.

### Replay and CI

The new offline verifier passes **9 selected pairs, 18 profile outcomes,
28 retained source files and 7 successful bundles**, with zero network/model
calls. Both previous six-pair 2/6 scores, all original sources and all old
runners remain unchanged. The preserved-history wrapper byte-checks **535
files**, runs the old profile 1.2 benchmark and security checks at merged
revision `e9c19efec10aff0d03888ab35b5dc976cc0ee1f6`, then reconstructs **13**
historical bundles with current code. Profile 1.1 retains its separate original
revision replay. The first implementation CI caught an incorrect attempt to
run the source-hash-bound old security record on new source code; the pinned
wrapper corrected that integration without changing any historical evidence.

[Runtime CI 47013997746](https://github.com/Bropdrop/Government-Watch-/actions/runs/47013997746)
passed on Python 3.11–3.13 at the exact frozen runtime.
[Outcome CI 47015379202](https://github.com/Bropdrop/Government-Watch-/actions/runs/47015379202)
also passed at `58e678c310a09703e67396bc0135262c717a651d`. The completed fresh
output-review gate is included in subsequent workflow runs. Final branch and
merge checks are recorded through
[PR #6](https://github.com/Bropdrop/Government-Watch-/pull/6) and its linked
Actions runs. Local checks or workflow configuration alone do not establish
a passing remote result at another commit.

```sh
python -m unittest discover -s tests -v
python scripts/verify_extraction_v13.py
python scripts/verify_preserved_extraction.py
python scripts/verify_historical_extraction.py
python benchmarks/extraction-1.3-2026-12-02/retention_review/verify_retention.py --mutation-checks
python benchmarks/extraction-1.3-2026-12-02/retention_review/evaluation_review.py verify-review
python benchmarks/extraction-1.3-2026-12-02/security_review/reproduce_v13_security.py
python benchmarks/extraction-1.3-2026-12-02/availability_c318/verify_diagnostic.py
```

All replay commands require the project's retained files; revision checks need
complete local Git history. This remains an extraction and source-consistency
milestone. It does not measure semantic precision/recall, current law, legal
effect, human accuracy, publisher authentication or general adversarial safety.
No model API spending or deployment occurred.

## Milestone 5: version 0.5.0a1

December 2, 2026. **268 offline tests pass locally.** Extraction profile 1.2
recovers all four previously rejected development pairs, preserves narrowly
supported continued-definition and amendment-fragment context, and checks
publication-specific HTML title evidence against XML. Historical profiles 1.0
and 1.1 retain their recorded reconstruction behavior.

The [new extraction report](../benchmarks/extraction-1.2-2026-12-02/RESULTS.md)
keeps development recovery separate from the new evaluation:

| Split | Complete source pairs | Profile 1.1 reconstructed | Profile 1.2 reconstructed |
| --- | ---: | ---: | ---: |
| Four earlier failures used for development | 4/4 | 0/4 | 4/4 |
| Six new pairs retrieved after freeze | 5/6 | 2/6 | 2/6 |

**There is no demonstrated coverage increase on the new six-pair sample.**
C-275 and C-280 reconstruct under both profiles. C-241, C-291 and C-320 reject
unsupported XML. C-318 remains unavailable under both profiles because the
later-publication request returned HTTP 302 and redirects were disabled. This
does not establish publication absence. All ten selections and twenty profile
outcomes remain in the [machine-readable results](../benchmarks/extraction-1.2-2026-12-02/summary.json).
The six new cases required 23 fresh requests and retained 22 source files; the
four development pairs reuse 16 original HTML/XML files without new requests.
The separate [post-evaluation diagnosis](../benchmarks/extraction-1.2-2026-12-02/FAILURE_DIAGNOSIS.md)
locates the actual profile 1.2 blockers: a paragraph marginal note in C-241,
a defined term in a marginal note in C-291, and `reference-type="standard"` in
C-320. The last is an attribute-value failure, not a detected stage mismatch.
Later unsupported forms are recorded separately; no outcome or code changed.

Selection was committed at `b4dd86f5690af830bca051240f45cec3f5cda6a6` before
new-source retrieval or inspection. The final execution revision is
`27dde1823af4dbe19b1db9d71167f09e444674ca`; its 22 protected runtime, packaged
resource and runner files are bound in the [freeze record](../benchmarks/extraction-1.2-2026-12-02/execution.json),
committed at `9afcb41f8cf1789aa986c55b88052c159f239845` before retrieval.
The freeze records `2026-12-02T19:18:34.835475+00:00`. No protected code was
changed after the new evaluation. Recorded Git bindings and UTC ordering prove
record consistency within the checked environment, not authenticated clocks or
external retrieval events. Profile 1.1 runs here as the retained convention in
the frozen new code; it is not a fresh execution of the old release.

### Source retention and publication metadata

The separate source-first development review sealed its inventory before
reading outputs. Across eight XMLs it checked **453 source-wording segments**,
**38,428 source characters**, **1,608 generated segments**, **23 heading levels**,
**16 Clause blocks** and **one continued-definition relation**. Eight cover/body
publication-title pairs, including two legacy layouts, match the retained HTML
and XML evidence. No concrete retention gap was detected within that scope.
See the [source inventory and review](../benchmarks/extraction-1.2-2026-12-02/retention_review/development-review.md).

Canonical wording and generated context remain separately typed. Continued
definitions retain exact limiting language and a checked relation to the
preceding definition. General page display titles remain separate from the
selected publication's cover/body titles. Only whitespace collapse and the
U+2019-to-ASCII-apostrophe rule apply to the metadata comparison; source strings
are unchanged. The title review checks lexical HTML context and source binding,
not browser-rendered visibility. Procedurally separate assistant review does
not establish independent human or legal qualification.

A fresh assistant source inventory covered all eleven retained evaluation XMLs
and eleven HTML files before output access, and was committed at
`7f8bd36733f6fd5c57cb6591b5f2c871d1905c79`. Its subsequent
[evaluation review](../benchmarks/extraction-1.2-2026-12-02/retention_review/evaluation-review.md)
passes the four successful profile 1.2 publications: **463 XML elements**,
**206 exact source segments**, **18,451 source characters**, **336 rendered
blocks**, **680 generated segments** and **8 heading levels**. The read-only
checker reproduces the review without importing production code or making
network/model calls. The three rejected pairs and one unavailable pair remain
null/unscored for retention. Profile 1.1 outcomes are bound for consistency,
but their source retention is not separately scored in this review.

None of the eleven fresh XMLs contains Clause or ContinuedDefinition nodes,
and all four successful publications use named title selectors. These fresh
passes cannot qualify the continued-definition/Clause forms or legacy title
tables; those remain supported by development sources and targeted controls.

### Security observations

An intermediate implementation rescanned sibling definitions for every
continuation. The repair indexes terms once per SectionPiece. The retained
[before/after observation](../benchmarks/extraction-1.2-2026-12-02/security_review/results.json)
reduces deterministic visits for 100, 200 and 400 definition pairs from
10,200/40,400/160,800 to 300/600/1,200. The accepted 100-pair case retains identical
canonical and source-sequence hashes; larger cases still hit the canonical text
limit. All **14 XML controls**, **22 title controls** and **three scaling inputs**
pass the offline reproducer. Positive controls are included; these counts are
not an attack-resistance percentage.

The benchmark now verifies committed code, selection and freeze bindings and
recorded chronological consistency. Git readers disable replacement views,
remove inherited Git routing/configuration, pin the work tree and disable lazy
fetches and global/system configuration. **Ten real-Git/unit regressions** pass.
The [final harness review](../benchmarks/extraction-1.2-2026-12-02/security_review/harness_review_final.json)
distinguishes these tests from the secondary reviewer's reported intermediate
Git-reference bypass. That reviewer's turn was interrupted by an automated
content check before final sign-off. The primary worker completed the fixes and
executed the retained checks. No final independent Git-replacement before/after
replay or independent security sign-off is claimed.

### Offline verification and preservation

The new verifier passes all **10 selected pairs**, **20 profile outcomes**,
**38 retained source files** and **8 successful bundle reconstructions**, with
zero network or model calls. The historical wrapper checks **129 immutable
files**, exports the old frozen revision
`5032e903fd66d58a5a7a16f9adbd60eb4097488f` for its original verifier and separately
reconstructs all five saved profile 1.1 bundles with current code. The original
analysis pilot, prior extraction corpus and three old extraction runners remain
unchanged. In particular, the prior new-source result remains **2/6**.
The preserved-revision replay passes all 18 earlier profile outcomes, 36 source
files and five historical bundle reconstructions; the separate current-code
check also passes those five legacy bundles.

```sh
python -m unittest discover -s tests -v
python scripts/verify_extraction_v12.py
python scripts/verify_historical_extraction.py
python benchmarks/extraction-1.2-2026-12-02/retention_review/development_verify_retention.py
python -B benchmarks/extraction-1.2-2026-12-02/retention_review/evaluation_verify_retention.py
python benchmarks/extraction-1.2-2026-12-02/security_review/reproduce_v12_security.py
```

These revision checks require complete local Git history. The workflow now adds
four gates on Python 3.11–3.13: new extraction replay, development retention,
evaluation retention and the XML/title security reproducer. It uses the
pinned-history wrapper for the previous extraction benchmark. Remote CI results
must be checked at the actual commit; local tests and workflow configuration do
not establish a passing remote run. **No model API calls or new legislative
findings were generated.** This milestone measures bounded extraction coverage
and source consistency, not precision, recall, current law, legal effect,
publisher authentication or general adversarial safety. The new canonical
representation still needs interpretation-layer qualification.

## Milestone 4: version 0.4.0a1

December 2, 2026. **231 offline tests pass locally.** Profile 1.1 extends the
observed XML grammar, checks narrowly supported short-title forms and preserves
the complete rendered block ancestry with separately identified generated
context. Profile 1.0 remains available for exact historical reconstruction;
missing, unknown or mixed extraction profiles fail.

The [extraction follow-up](../benchmarks/extraction-2026-12-02/RESULTS.md) keeps
development recovery separate from the additional evaluation pairs:

| Split | Sources retained | Profile 1.0 reconstructed | Profile 1.1 reconstructed |
| --- | ---: | ---: | ---: |
| Three earlier failures used for development | 3/3 | 0/3 | 3/3 |
| Six additional pairs retrieved after freeze | 6/6 | 0/6 | 2/6 |

C-244 and C-284 reconstruct in the additional split. C-226 and C-228 reject an
unsupported attribute; C-295 rejects an unsupported parent-child structure;
C-321 fails the HTML/XML title cross-check. These are the first recorded stopping
conditions, not an exhaustive diagnosis of each source. No selected pair was
replaced and no production or harness code changed after the freeze.

The fixed selection preceded source retrieval. The execution record binds all
production modules and the three extraction scripts to commit
`076350824f9cc6f58cb03e4a677126856793330d`; the freeze record was committed before
retrieving the six additional pairs. Both profiles were run on identical saved
bytes. Profile 1.0 is the retained convention running in the frozen current code,
not a new live run of version 0.3.0a1. The sample is small and purposive.

A separate assistant source-retention review inventoried the six development
XML snapshots before reading their extraction outputs. All **429 source-wording
segments**, containing **39,403 decoded characters**, matched exactly, and all
**1,500 generated context segments** preserved the reviewed ancestry and roles.
The final development bundles reproduce the reviewed source, extraction and
canonical-text hashes. This is a bounded source-retention check: inline
annotation identities and non-heading XML attributes are not separately encoded
in canonical markers, and these positive fixtures do not establish every
unsupported-shape rejection. See the [review record](../benchmarks/extraction-2026-12-02/retention_review/development-review.md).

A fresh source-first assistant context inventoried all twelve additional XML
documents and sealed that inventory before reading extraction outputs. Its
[retention review](../benchmarks/extraction-2026-12-02/retention_review/evaluation-review.json)
then checked the four successful outputs: **169 source-wording segments**,
**13,120 decoded source characters**, **590 generated structure segments** and
**10 heading levels**. No concrete retention gap was detected within the stated
scope. The four rejected pairs remain unscored for retention; they did not receive
a pass. The independent offline checker reproduces these observations without
importing the production parser or making network/model calls.

Before the freeze, review of an intermediate 1.1 patch found three canonical-text
collisions: section/subsection parentage, operative-text/marginal-note role and
summary/operative placement. The exact intermediate parser and reproduction
recipes remain in the [structural review](../benchmarks/extraction-2026-12-02/security_review/README.md).
The revised parser distinguishes all five targeted structural comparisons while
preserving their ordered source strings. The earlier review's broader no-blocking
conclusion is explicitly superseded. These five comparisons are separate from
the historical 20-case code-defense record; they are not pooled into an attack
resistance percentage.

The original analysis pilot and its recorded failures remain unchanged. Its
offline integrity gate still passes: 40 sealed files, 23 responses, eight input
replays, three bundles and two auditor probes. The new extraction verifier
checks all nine selected pairs and both profile outcomes against the frozen code,
retained source bytes, request traces and exact aggregate results.

**Zero model API calls were made, and no new legislative findings were generated.**
The new canonical representation has not been qualified for model interpretation
accuracy. Extraction success does not establish legal effect, current law,
independent human review, authenticated retrieval times or general resistance
to adversarial attacks. Coverage remains narrow: four of six additional pairs
are rejected. Remote CI results must be checked at the actual commit; workflow
configuration alone is not passing evidence.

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
