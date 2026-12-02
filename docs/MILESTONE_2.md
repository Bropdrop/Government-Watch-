# Milestone 2: official acquisition and evaluation preparation

Started December 2, 2026. Baseline: `25a6309810bfc7b7349767b7262e312646a02aa6`.

Implementation checkpoint: `faa0d10806e046b9979a627d08455df2f072d2e5`.
Local validation: 170 tests pass; three live official-source acquisitions
reconstruct offline. The complete C-234 first/third bundle is retained in the
repository. See [validation](VALIDATION.md) and [run records](ACQUISITION_RUNS.json).
Review annotations remain unscored until completed; no model calls were made.

## Acceptance criteria

1. List available publication versions for an explicitly identified Canadian
   federal bill using its official Parliament page.
2. Retrieve two supported versions through the XML exports advertised on those
   pages. Validate identity, language, version and date before creating a pair.
3. Preserve original HTML/XML bytes, canonical extracted text, source metadata
   and hashes. Reject unsupported structures, incomplete inputs and oversized
   documents; never silently drop content to fit the analysis limit.
4. Verify a saved acquisition bundle offline by reconstructing the pair from
   its source snapshots. Existing analysis commands accept either a supplied
   pair file or a checked bundle directory.
5. Prepare a hash-bound reviewer annotation template. Calculate descriptive
   evaluation metrics only from completed reviewer judgments and an explicit
   expected-change inventory. Keep author identity and independence claims
   distinct from authentication.
6. Run local tests, real official-source acquisition and CI; preserve progress
   in Git and merge the completed milestone after the required checks pass.

## Source and interpretation boundaries

The network client is restricted to the official Parliament host and the
selected bill's advertised XML exports. It does not execute page content or
follow redirects. XML extraction preserves substantive text with documented
separators; quotations refer to this retained canonical text.

A successful HTTPS retrieval and consistent saved hashes establish a recorded
acquisition path and reproducibility. An offline bundle is not a signed
publisher attestation. A publication stage is not a determination of current
law or commencement.

The evaluation workflow prepares independent review; it does not manufacture
one. Synthetic fixtures, assistant annotations and model mocks do not establish
live precision or recall. No model API calls are part of this milestone's
offline checks or official-source retrieval.

## Work areas

- Bounded HTTPS transport and official version/XML discovery.
- Pure XML identity validation and text extraction with source fixtures.
- Acquisition bundle creation, reconstruction and CLI integration.
- Manual annotation preparation and transparent metric calculation.
- Documentation, adversarial regression checks and integration verification.
