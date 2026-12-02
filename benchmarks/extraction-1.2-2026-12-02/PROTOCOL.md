# Extraction profile 1.2 follow-up

Baseline: `9f05c570c2bba4ab50260c643ad5cb3c754dfc48` (version 0.4.0a1).
The prior pilot, extraction corpus, outcomes, source inventories and scores stay
unchanged. In particular, the previous additional-source result remains 2/6.

## Fixed development and evaluation sets

The four previously rejected pairs C-226, C-228, C-295 and C-321 become
development inputs. Reuse both retained publications and original retrieval
records exactly. Development may inspect these sources, add narrowly supported
grammar and publication-title handling, and create focused adversarial tests.

`selection.json` fixes six additional English House-origin pairs from Parliament
44, session 1: C-241, C-275, C-280, C-291, C-318 and C-320, each first-to-third
publication. These identifiers and slots are selected before source retrieval
or inspection. Publication availability is not assumed. This purposive list is
small, not random or representative, and carries no claim about model training
data. Every failure stays in the denominator; no replacement cases are allowed.

Commit the selection before development qualification. After source-retention
and adversarial review, commit the final production code and runners, then
record their hashes and revision in `execution.json`. Commit that freeze record
before fetching any additional evaluation sources. Do not change protected code
after inspecting the new cases. Any needed subsequent fix belongs to another
execution and a new evaluation selection, preserving this run's original result.

## Required representation and security checks

Profile 1.2 must preserve the exact supported logical wording, ordering, rendered
block ancestry, source roles and canonical offsets. Continued definitions must
remain associated with their definition context. New inline forms must retain
adjacency. Generated context must remain separately typed and protected against
source impersonation. Unknown constructs, deletion markup, ambiguous structural
ordering, malformed input and resource-limit breaches must fail explicitly.

Publication-title support must distinguish general display metadata from the
selected publication. It must validate bounded, unambiguous source selectors,
reject conflicting or spoofed title contexts, and retain the existing independent
identity, stage, date and official export-link checks. Legacy profiles 1.0 and
1.1 must keep their documented reconstruction behavior.

Independent assistant reviewers inventory source XML and title contexts before
seeing extraction output, seal those inventories, then compare successful
outputs against them. No rejected pair receives a source-retention pass. Review
records distinguish procedural separation from independent human qualification.

## Measurement and reproducibility

Retrieve each selected publication independently of XML extraction and retain
raw HTML/XML bytes, official URLs, discovery records, observed timestamps,
hashes and sanitized failures. Compare explicit profiles 1.1 and 1.2 on the same
saved sources. Keep development recovery and additional evaluation counts
separate. Unsupported pairs are rejected; missing sources are unavailable;
neither means that the bill had no changes.

Run reconstruction and aggregation offline. Preserve all per-case outcomes,
failed request traces and exact selected-case counts. CI must verify the earlier
frozen benchmark at its preserved code revision and check that its retained
corpus has not changed. Current code must also reconstruct legacy bundles.

This milestone uses no model API and generates no legislative findings. It
measures extraction coverage and source consistency, not precision, recall,
current law, legal effect, authenticated publisher/retrieval records or a general
attack-resistance rate. New source support requires later interpretation-layer
qualification; no outside legal knowledge is used to manufacture findings.
