# Extraction coverage follow-up

The starting revision is `057406b8be6ea486cf925195145bedb061431aff`.
The original `pilot-2026-12-02` corpus, responses, scores and failures remain
immutable. This follow-up measures source acquisition and extraction only; it
does not generate legislative findings or measure semantic model accuracy.

## Fixed selection and development boundary

`selection.json` records three development pairs from the previous pilot's
failed acquisitions, plus six additional historical English House-origin bill
pairs. The additional bill identifiers were absent from the baseline source
fixtures. Selection preceded their retrieval and inspection. The list is
purposive, small and not representative; no claim is made about model training
data or broader jurisdictions. Every selected pair stays in the denominator.

Development may inspect both publications of C-252, C-224 and C-281 and add
focused source-retention, metadata, malformed-structure and adversarial tests.
The earlier retained bytes are reused with their original provenance; missing
later publications are acquired through the bounded official client. No
historical failure record is changed.

After development tests and independent assistant code review, commit and freeze
the production extraction code, selection and acquisition script hashes in
`execution.json`. Only then fetch the six additional pairs. Do not tune the
parser after seeing their results or replace failed cases with easier ones.
Any needed fix discovered by evaluation must be reported separately, with a
new execution version and new evaluation selection rather than revised scores.

## Measurements

Retain exact original HTML/XML bytes, source URLs, observed retrieval times,
hashes, requested versions and sanitized failures. Fetch both selected
publications independently of extraction, so parser rejection cannot erase the
attempted source. Use the ordinary official-origin and resource bounds.

Reconstruct new bundles offline with the frozen extractor. Record successful
pair coverage separately for development recovery and additional evaluation.
Partial or missing source pairs count as unavailable; unsupported structures
count as rejected, never as zero changes. Where bytes are available, compare
the strict retained 1.0 profile with the new 1.1 profile on the same bytes.
These are observed extraction outcomes, not finding precision or recall.

Preserve old bundle reconstruction with explicit profile selection. New
structure support must retain source order, hierarchy relevant to interpretation,
all substantive logical text and exact text offsets. Generated context markers,
if used, must be explicitly distinguished from parliamentary words and recorded
in extraction metadata. Refuse unhandled constructs rather than dropping them.

A separate assistant source-retention review will inspect source XML and
extracted segments independently of the parser's success flag. Automated
reconstruction alone cannot establish completeness of a permissive renderer.
Neither review is independent human or legal validation.

## Release and interpretation

No model API calls or new semantic benchmark scores are part of this milestone.
An extraction success establishes only the stated supported representation and
reconstruction checks. It does not establish current law, legal interpretation,
publisher signatures or authenticated retrieval times. Existing hostile-input
guards, the previous pilot integrity gate and the offline suite must continue
to pass before merge.
