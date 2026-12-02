# Targeted structural-context review

This directory preserves an **assistant-authored review of an intermediate,
pre-freeze extraction 1.1 patch**. It is not a penetration-test certificate,
model-accuracy result, or estimate of an attack success rate.

An initial review concluded that the selected heading and amendment-subsection
relocations were handled. A subsequent Section/Subsection counterexample
demonstrated that this conclusion was too broad. **That earlier no-blocking
conclusion is superseded.** The implementation was revised before the execution
revision was frozen or new evaluation sources were inspected.

## Concrete failure

Two synthetically modified C-234 development XMLs contained the same ordered
source strings:

- One placed a subsection inside an amended section.
- The other placed the subsection as that section's following sibling within
  the amendment container.

The intermediate implementation accepted both as complete and produced the same
canonical-text hash:

`1873b174d1260993f3b7447293531bcaa07ca73a949c9268f318a7ea5e093fef`

Consequently, the analysis engine's identical-text shortcut could miss the
different parentage. Additional probes demonstrated the same failure for a
Text/MarginalNote role reversal and summary-versus-operative placement.

The exact intermediate parser is retained as
`reviewed_before_parliament_xml.py`, with SHA-256
`08a3b9716a2a340fc3f0e126a2ccd076495caf31a9e615b71fda0d1827415300`.
It is archived review evidence, not a production module.

## Revised behavior

The revised 1.1 parser represents the complete rendered block ancestry and
source-block roles through explicitly flagged generated context segments. Exact
legislative source strings remain separate source segments. Inline formatting
and documented publication/navigation omissions retain their stated treatment;
this is not a claim to reproduce every XML or page-layout feature.

[results.json](results.json) records five bounded structural comparisons:

| Comparison | Archived intermediate patch | Revised parser |
| --- | --- | --- |
| Section/Subsection parentage | Same canonical text | Different canonical text |
| Text/MarginalNote role reversal | Same canonical text | Different canonical text |
| Summary/operative placement | Same canonical text | Different canonical text |
| Amended/body heading relocation | Already different | Remains different |
| Amended/outer subsection relocation | Already different | Remains different |

All five preserve the ordered source-string sequence across each pair and both
parser implementations. Every revised source segment has its exact XML ancestry
visible in the generated context. Source-text membership, generated marker
labels, nesting and offsets are checked against the source XML. The record also
checks all six authorized development publications for complete source-block
ancestry. No new evaluation sources are used.

The JSON retains input recipes, fixture and mutated-input hashes, both canonical
hashes, source-sequence hashes, archived/current code hashes and explicit review
limitations. Changing context visibility does not prove that a model will
correctly interpret the distinction.

## Reproduction

From the repository root, with the package installed or `PYTHONPATH=src`:

```sh
PYTHONPATH=src python benchmarks/extraction-2026-12-02/security_review/reproduce_structural_probes.py
```

To retain a new observation, use `--out` with a new filename. Existing output
files are refused. The runner loads the exact archived intermediate parser,
constructs the bounded mutations, and compares it with the current explicit
1.1 profile. Network connection and resolution calls are denied during
measurement. No model calls occur. The production files are never modified.

The committed result identifies the exact production-file hashes observed at
the time of review. Later code changes require a new observation; the historical
record is not silently rewritten into a later qualification claim.
