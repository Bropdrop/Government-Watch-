# Profile 1.3: bounded parser and benchmark-record review

This procedurally separate assistant review found two concrete consistency gaps
in the intermediate benchmark harness. The primary worker repaired them before
the execution freeze. The preserved reproducer observes the earlier acceptance
and the revised rejection, while retaining positive controls. **No concrete
parser defect was found in the 38 parser controls described below.** That is a
bounded observation, not general adversarial qualification.

## Findings repaired before freeze

### Failed attempts lacked sufficient recorded chronology

The intermediate `execute_case` compared the execution timestamp only with
successful retained source timestamps. If both requests failed, there were no
source timestamps to compare. A synthetic unavailable case with a recorded
execution in 2000 was accepted against a declared 2026 freeze. An entirely
missing acquisition attempt had the same gap. Failed side records also had no
mandatory start/finish times.

The repair retains and checks side-attempt start and finish times, including
failures. These must follow the recorded freeze/checkpoint, occur in the
recorded order, and enclose successful response timestamps. Execution must
follow the freeze even with zero documents, and must follow completion of every
retained attempt. It rejects missing, reversed or overlapping attempt metadata.
The preserved inputs use synthetic timing records and local retained fixtures;
they do not make or invent actual external retrievals.

### Successful retained sources could claim zero fresh requests

The intermediate `load_sources` accepted a local synthetic record containing
four complete retained HTML/XML files while declaring zero network requests.
Its integer/range and aggregate checks did not require the count to account for
the retained documents.

The repair requires two fresh requests for a successful publication. A failed
publication attempt must account for one or two requests, retain at most one
document, and declare at least as many requests as retained documents. Earlier
development-source reuse declares zero fresh requests. These are consistency
checks on records; they do not authenticate external network activity.

The exact intermediate benchmark and fetch scripts are preserved as
[before_binding_benchmark.py](before_binding_benchmark.py) and
[before_binding_fetch.py](before_binding_fetch.py). The executed before/after
probes invoke the benchmark script. The fetch archive preserves the earlier
record-writing behavior; it is not rerun against the network.

## Executed controls

[results.json](results.json) binds the reviewed production and runner bytes,
archived script bytes, parser observations and before/after harness results.

| Group | Executed observations | What they check |
| --- | ---: | --- |
| Parser, annotation and resource controls | 38 | Exact Unicode wording/offsets, repeated-word association, nesting, structure distinctions, malformed new forms, reserved-marker impersonation, resource boundaries and three bounded scaling inputs. |
| Harness before/after controls | 12 | Nine inconsistent record variants accepted by the intermediate code now reject. Three valid complete, failed and missing-attempt cases retain their recorded outcomes. |
| Import-origin controls | 2 | Matching loaded package locations bind successfully; a mismatched reported module source location rejects. |
| Focused regression test methods | 14 | Parser, chronology, request-accounting and import-origin controls run in the ordinary offline test suite. |

These counts include expected acceptances, expected rejections and structural
comparisons. They are not an attack-resistance percentage and are not pooled
with earlier milestones' security totals.

The reviewer also identified an import-consistency concern by inspection:
hashing this checkout's files alone does not establish that the imported package
came from those files. The primary worker added a location guard for loaded
`government_watch` modules before computing the freeze inventory. Two controls
exercise the matching location and a deliberately altered `__file__` value on
an already loaded benign module. **No external shadow package was imported and
no full shadow-package execution bypass is claimed.** This guard does not
attest the interpreter, dependencies or loaded bytecode. The observation record
before this guard is retained as
[before_import_origin_guard_results.json](before_import_origin_guard_results.json).

A final pre-freeze integration correction makes the historical wrapper run both
the profile 1.2 benchmark and its source-hash-bound security reproducer under
their preserved `e9c19ef` code. Running that historical security record against
profile 1.3 production bytes would correctly fail its old hash bindings. The
reviewer inspected this small wrapper change: its two script targets are fixed
literals, and both run in the temporary preserved checkout with its existing
network restrictions and per-process timeout. The preceding observation record
is retained as
[before_historical_replay_results.json](before_historical_replay_results.json).
The final record refreshes the reviewed wrapper hash after rerunning the same
bounded controls; their scope and counts are unchanged. No historical artifact
was edited to accommodate the integration change.

### Wording and structural context

The positive Unicode control combines a Greek letter, a non-BMP character,
repeated English words, a Chinese character, nested term insertions, a definition
reference, tails, and a zero-width page-break element. Independently specified
code-point spans, ordinals and parent ordinals must agree with the unchanged
source block. Every canonical segment offset must reproduce its full text.

Six paired controls retain the identical ordered source-word strings while
requiring different canonical context for insertion relocation, nested versus
adjacent insertion, definition versus reference, external-reference type,
block insertion attributes and an amendment inside versus outside its enclosing
conditional paragraph. Leading paragraph notes with nested defined-term
insertions also have a positive control.

Negative controls cover duplicate or misplaced marginal notes, duplicate text,
duplicate/misordered/mixed amendments, unqualified term/reference/insertion
nesting, empty meaningful annotations, absent/unknown reference types, reference
URL attributes, deletion markup and structural-marker impersonation split
across inline elements or XML character references. All reject the complete
extraction. These controls do not authorize arbitrary nested XML forms.

### Resource boundaries

| Gate | At the default boundary | Immediately beyond |
| --- | --- | --- |
| Raw XML bytes | 2,000,000 bytes accepted, using inert comment padding | 2,000,001 bytes rejected |
| XML depth | Valid nested structure at depth 64 accepted | Depth 65 rejected |
| Canonical code points | 100,000 accepted, including all generated markers/separators | 100,001 rejected |
| XML element count | The tree-parser stage accepts exactly 50,000 elements | 50,001 rejected |

The element-count observation is explicitly a tree-parser boundary. It does
not claim successful full extraction of 50,000 annotation elements; the separate
canonical-size ceiling prevents such an output. The decoded-source-text limit
is not separately reached at default settings: the equal raw-byte ceiling and
nonzero XML markup already constrain these UTF-8 inputs.

For 100, 200 and 400 repeated defined-term/insertion pairs, all expected inline
annotations are retained. Instrumentation counts subtree-element visits through
the parser's `_text` helper:

| Pairs | Inline annotations | Counted visits | Canonical code points |
| ---: | ---: | ---: | ---: |
| 100 | 200 | 919 | 14,950 |
| 200 | 400 | 1,819 | 29,350 |
| 400 | 800 | 3,619 | 58,150 |

This is linear behavior on three bounded synthetic inputs. The gate uses
deterministic counts, without a hardware-dependent time threshold. It does not
establish an asymptotic guarantee for every accepted XML tree or service load.

## Reproduction

From the repository root, with the project installed:

```sh
python benchmarks/extraction-1.3-2026-12-02/security_review/reproduce_v13_security.py
python -m unittest discover -s tests -p test_extraction_v13_security.py -v
```

The first command is read-only by default. It re-derives and compares the
retained observation record. The second runs the focused regression methods.
Both execute locally with zero network and model API calls. Temporary fixture
and replay directories are cleaned up.

## Scope and provenance

The reviewer inspected the new parser and harness separately from the worker
implementing them, reported the two observed harness gaps, and independently
replayed their repairs. This is assistant review, not an independent human
penetration test or legal qualification. No newly selected profile 1.3 evaluation
sources were read to create or tune these controls. The harness probes reuse
earlier retained C-275 bytes only inside temporary synthetic records.

The current-source bindings in the observation record identify reviewed bytes.
They do not authenticate the interpreter, installed dependencies, Git storage,
local clock or the reviewer's identity. This review does not exercise model
prompt injection, arbitrary browser content, hosted upload services, external
deployment, publisher signatures, all XML grammars or every Git trust boundary.
The existing historical corpus and frozen scores remain unchanged.
