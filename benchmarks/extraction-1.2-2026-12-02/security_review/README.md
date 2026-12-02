# Bounded profile 1.2 security review

This record covers retained development sources and bounded synthetic probes.
It is an assistant review, not an external penetration test, legal assessment,
model accuracy result or general attack-resistance percentage. No evaluation
sources were used to develop the fixes or these controls.

## Reproduced resource defect and repair

An intermediate parser rescanned every sibling definition for each continued
definition. The exact implementation is retained in
`before_continuation_index_parliament_xml.py`. The repaired implementation
indexes normalized English terms once per SectionPiece and uses that index to
check continuation ambiguity. It preserves the original association checks.

The retained [results](results.json) compare deterministic term-text visits:

| Definition/continuation pairs | Intermediate visits | Repaired visits |
| --- | ---: | ---: |
| 100 | 10,200 | 300 |
| 200 | 40,400 | 600 |
| 400 | 160,800 | 1,200 |

The 100-pair accepted input has identical canonical and source-sequence hashes
before and after the repair. Both implementations reject the larger canonical
texts at the existing size limit. Wall-clock observations are retained only as
descriptive measurements; CI uses operation counts and deterministic outcomes.

## XML and publication-title controls

The offline reproducer checks fourteen XML controls, twenty-two publication-title
controls, and the three scaling inputs above. These include definition adjacency
and ambiguity, limiting-word retention, fragment ancestry, inline adjacency,
reserved-marker impersonation, bounded attributes, wrong or duplicate title
contexts, hidden/active/foreign descendants, conflicting labels and incomplete
legacy layouts. Expected positive and negative controls remain distinguishable
in the JSON; the counts are not a universal defense rate.

```sh
python benchmarks/extraction-1.2-2026-12-02/security_review/reproduce_v12_security.py
```

The default command is read-only, denies network connection and resolution
calls, and compares deterministic observations with the saved result. A new
observation requires an unused `--write-new` path. The results bind the exact
production and reproducer hashes observed by the primary worker after the fixes.

## Revision and chronology checks

The new benchmark binds every protected source file, JSON schema, prompt and
packaged JSON resource to the declared Git
execution revision, checks the committed selection and its ancestry, and requires
the freeze record itself to be committed before fetching additional sources.
Recorded UTC times must place retrieval after the committed freeze and execution
after retrieval. This establishes consistency of bytes and recorded ordering;
it does not authenticate clocks or prove when an external event actually occurred.

The secondary reviewer also reported that local Git replacement references could
redirect revision reads in an intermediate runner. The two exact intermediate
Git-reading scripts are archived as `before_git_binding_*.py`. The final helpers
force Git's no-replacement mode, remove inherited `GIT_*` routing/configuration,
pin the work tree, disable global/system configuration and disallow lazy fetches.

Ten real-Git/unit regression checks in `tests/test_extraction_v12_freeze.py`
cover fabricated or wrong revisions, replacement code with a rewritten declared
hash, uncommitted/edited freeze records, contradictory recorded ordering,
repository-routing overrides and explicit no-replacement invocation. The saved
[final harness review](harness_review_final.json) distinguishes these executed checks from
the reported intermediate Git-reference finding.
The earlier `harness_review.json` observation remains preserved from before the
protected runtime inventory was expanded to include schemas and packaged data.

## Review provenance and limits

The separate reviewer identified the resource defect, reported the Git-reference
finding, and supplied the XML/title reproducer. Its turn was interrupted by an
automated content check before a final sign-off on the Git changes. The primary
worker completed the defensive Git changes and ran the retained XML/title,
source-retention and regression checks. No final independent Git-replacement
before/after replay or independent security sign-off is claimed.

Local code, Git object stores, stored timestamps and the verification environment
are not authenticated by this review. Existing saved sources can be checked for
consistency, but these checks do not prove publisher identity, browser-rendered
visibility, political intent, current law or model interpretation accuracy.
