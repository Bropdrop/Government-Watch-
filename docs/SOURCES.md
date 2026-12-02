# Sources, scope, and evidence limits

Government Watch's alpha compares supplied versions of a Canadian federal bill
in one language. A source URL is metadata, not authentication. Unless a caller
has independently acquired and checked a document, the application establishes
only whether quotes match the supplied text. A document's `completeness` field
is the supplier's assertion about the declared scope.

## Included historical example

The real example uses two official Parliament of Canada publications of
Bill C-234, 44th Parliament, first session:

| Source | What was checked | Use in this repository |
| --- | --- | --- |
| [First reading](https://www.parl.ca/documentviewer/en/44-1/bill/C-234/first-reading) | Header identifies first reading on February 7, 2022; clause 1(1) text inspected | Old selected-clause input and saved source snapshot |
| [House-passed third reading](https://www.parl.ca/documentviewer/en/44-1/bill/C-234/third-reading) | Header identifies passage by the House of Commons on March 29, 2023; clause 1(1) text inspected | New selected-clause input and saved source snapshot |
| [LEGISinfo historical record](https://www.parl.ca/legisinfo/en/bill/44-1/c-234) | Bill identity and historical House-stage dates cross-checked | Context and source discovery; not a current-law determination |

The selected scope is the complete amendment instruction in clause 1(1) plus
its proposed paragraph (b.1). The comparison does not include the rest of the
bill, the underlying Act, later Senate changes, or current consolidated law.
The published source pages contain additional provisions; a narrower scope is
deliberate and remains visible in the pair and report.

See [the real example notes](../examples/real/README.md) for extraction details,
and [its source manifest](../examples/real/source_manifest.json) for actual
retrieval metadata and SHA-256 hashes. The offline
`examples/real/verify_sources.py` check reproduces the canonical excerpts from
the committed official HTML snapshots. This makes local text provenance
inspectable; it is not cryptographic authentication by Parliament.

## Synthetic example

[The synthetic example](../examples/synthetic/README.md) is invented. Its bill
identifier, dates, text, and `example.invalid` links are explicitly test data.
One candidate intentionally omits a negation while still quoting a literal
substring. Its expected audit rejects that candidate.

## Candidate and audit provenance

Both included examples contain assistant-authored expected candidate and audit
responses. No independent human reviewer or paid model API evaluated them.
They exercise deterministic checks and replay behavior. They do not establish
real-world precision, recall, independence, or a model's legal reasoning
accuracy. Review mode and source limitations must remain visible in generated
reports.

Hashes bind the exact pair, finding, and replay response relationship. They
detect a stale or mismatched local replay envelope; they do not prove truthful
analysis, authenticated acquisition, or a trusted reviewer identity.

## Evidence conventions

- Quotes are character-for-character matches to the canonical supplied UTF-8
  text after JSON decoding.
- Source offsets are Python Unicode code points, with start inclusive and end
  exclusive. They are not byte offsets, PDF coordinates, or browser UTF-16
  offsets.
- Exact quote matches do not prove that surrounding context was preserved.
  Negation, definitions, exceptions, cross-references, and commencement rules
  need separate semantic review.
- Absence claims are limited to the complete declared scope. Missing input is
  not evidence of a deletion.
- Finding verification does not establish that all changes were detected.
- A bill version comparison describes proposals. No finding in these examples
  establishes current legal obligations or operative law.

Parliamentary text is attributed to its official source. The repository's
software licence covers project-authored material and does not purport to
relicense third-party source documents.
