# Historical C-234 example: selected clause 1(1)

This example compares **only clause 1(1), including its proposed paragraph
(b.1)**, in two historical English versions of Canadian federal Bill C-234,
44th Parliament, first session:

| Side | Version identified by the official document header | Header date |
| --- | --- | --- |
| Old | First reading | February 7, 2022 |
| New | As passed by the House of Commons | March 29, 2023 |

Official sources:

- [First-reading text](https://www.parl.ca/documentviewer/en/44-1/bill/C-234/first-reading)
- [House-passed third-reading text](https://www.parl.ca/documentviewer/en/44-1/bill/C-234/third-reading)
- [Historical LEGISinfo record](https://www.parl.ca/legisinfo/en/bill/44-1/c-234)

The two version dates are read from the document headers and used as
`published_at` metadata. They are not asserted to be HTTP publication timestamps.
The newer example is the House-passed text, **not** a later Senate-amended text.

## What the example demonstrates

The proposed building-description wording changes from an illustrative
livestock formulation to wording specifying livestock or crop use. The example
reports that textual change. It does not claim that growing crops became newly
eligible for a tax treatment: the earlier paragraph uses a broad formulation,
and a complete legal-effect assessment requires more context than this scope.

The source pages contain other provisions, including linked changes and
commencement provisions in the later text. They are deliberately outside this
selected-clause comparison. `completeness: complete` means that the declared
clause 1(1) scope was included in full, not that the entire bill or underlying
statute was supplied. No claim is made about enactment, current law, tax
liability, duration of an exemption, later Senate amendments, or later changes
to the underlying Act.

## Evidence and reproducibility

`sources/` contains the retrieved official HTML snapshots and the two extracted
UTF-8 clause texts. `source_manifest.json` records the URLs, retrieval time,
snapshot hashes, extraction hashes, declared scope, and extraction method.

The canonical input consists of the clause 1(1) amendment instruction, two line
feeds, its proposed paragraph (b.1), and one final line feed. The extractor
decodes HTML entities and discards markup by selecting the substantive source
elements. It preserves their text characters, including EN SPACE (U+2002) and
ZERO WIDTH JOINER (U+200D); it does not normalize typography or wording. Screen
reader insertion-decoration labels and site navigation are outside those
elements. Quotes match this canonical supplied text exactly, not raw HTML
bytes.

Run the offline check from the repository root:

```sh
python examples/real/verify_sources.py
```

It reproduces both excerpts from the saved HTML, checks file hashes, confirms
that the pair contains those excerpts, checks quote uniqueness, and verifies
the saved audit bindings. It does not contact Parliament, certify the live
website, establish current legal status, or provide independent semantic review.

## Review provenance

`candidates.json` and `audits.json` are **assistant-authored expected fixture
results**, prepared during development after inspecting the official texts.
They were not produced by an independent human reviewer or a live analyst/API
auditor run. An offline replay proves only that these supplied responses pass
or fail the application checks as expected. Do not use this example as a
precision, recall, legal-accuracy, or independent-model-verification benchmark.

The source documents remain attributed to Parliament of Canada. The project's
software licence does not purport to relicense third-party source material.
