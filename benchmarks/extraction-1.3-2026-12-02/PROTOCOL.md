# Extraction profile 1.3 follow-up

Baseline: `e9c19efec10aff0d03888ab35b5dc976cc0ee1f6` (version 0.5.0a1).
All previous corpora, source bytes, outcomes, runners and scores remain unchanged.
Both earlier six-pair fresh evaluations remain **2/6**. Recovery of known
failures in this milestone cannot revise those scores.

## Selection fixed before retrieval

C-241, C-291 and C-320 become development cases, reusing the exact retained
HTML/XML and original retrieval records from the profile 1.2 corpus. Development
can inspect these sources and add bounded grammar, annotation and scope support.

The new evaluation selects six English House-origin bills from Parliament 44,
session 1: **C-219, C-223, C-242, C-277, C-282 and C-323**, each first-reading to
third-reading publication. This small, purposive list is fixed before looking
up availability, retrieving or inspecting their publications. It is not random,
representative, or a claim about exclusion from model training. No unavailable
or rejected case may be replaced; every selected case stays in the denominator.

C-318's availability investigation is separate and has no evaluation score in
this run. The earlier HTTP 302 establishes an unsuccessful selected request,
not publication absence. New official status or diagnostic evidence must be
retained separately and cannot change the earlier record. Production redirect
policy is outside this extraction milestone.

## Freeze and execution

1. Commit this protocol and `selection.json` before new evaluation retrieval.
2. Qualify development support, focused security controls and a separate
   source-first retention review. Seal source inventories before output review.
3. Commit final runtime, packaged resources, runner and verifier code. Record
   actual committed bytes and selection ancestry in `execution.json`.
4. Commit that execution freeze before any evaluation request. Preserve the
   freeze, request counts, sanitized failures, source bytes and per-case results.
5. Compare explicit profiles **1.2 and 1.3** on identical retained sources, with
   no protected-code edits or retries/replacements after seeing new results.
6. Seal a fresh source-first evaluation inventory before its reviewer accesses
   outputs. Review successful new-profile bundles; failures remain unscored.
7. Complete reproducible offline replay and commit-specific Python 3.11–3.13 CI
   before merge. If a defect is found after freeze, retain this run and record
   any later repair as a distinct execution with a new selection.

## Representation and boundaries

The new profile must preserve exact logical source wording, inline adjacency,
ordering, block ancestry, heading levels, marginal-note roles and the enclosing
conditional paragraph around nested amendment text. Newly accepted defined-term,
definition-reference, insertion and external-reference annotations must remain
distinguishable as separately typed generated context bound to exact text spans.
Generated context is not parliamentary wording. Historical profiles 1.0–1.2
must reconstruct their saved bundles without changing canonical bytes.

Accept only explicit bounded placement, nesting and attribute values supported
by the development evidence. Duplicate/misplaced notes, ambiguous ordering,
unknown children or attributes, deletion markup, marker impersonation, malformed
input and resource-limit violations must fail explicitly. Focused checks include
positive controls, negative controls, structure-collision comparisons and exact
resource boundaries. No universal adversarial-safety claim follows from them.

## Measurement and preservation

Source acquisition retains raw HTML/XML, URLs, original metadata, hashes,
observed timestamps and failures independently of XML extraction. Availability
means a complete verified extraction bundle; rejection means a validation
boundary; unavailability means no complete retained source pair. None means
no substantive change or determines a bill's legal effect.

Development recovery and fresh evaluation counts remain separate. Both profiles
run as retained conventions in the frozen new code; historical software is
replayed separately at its original revision. Verify previous corpora and
runners byte-for-byte, then verify legacy reconstruction with current code.
Source-first reviews are procedurally separate assistant reviews, not independent
human or legal qualification. Hashes and Git/time-order checks establish record
consistency, not authenticated publisher signatures or clocks.

No model API spending, deployment or new legislative findings are authorized
for this milestone. Extraction coverage and source consistency do not establish
semantic precision/recall, current law, legal accuracy or general attack resistance.
