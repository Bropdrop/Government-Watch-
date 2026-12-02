# Government Watch · C\-234

Source wording, review outcomes, and limitations in one place.

**Supplied text · Supplied review · Alpha 0\.3\.0a1**

User-supplied analyst and auditor responses were checked. This is not a live model run.

## No findings passed the configured checks

No accepted findings were produced within the supplied scope. This does not establish that the bill is unchanged.

| Review count | Total |
| --- | ---: |
| Proposed candidates | 0 |
| Accepted by checks | 0 |
| Held or rejected | 0 |
| Unreviewed candidates | 0 |

## The compared versions

| Metadata | Earlier version | Later version |
| --- | --- | --- |
| Version | As amended by committee | Third Reading |
| Published | 2022\-11\-23 | 2023\-03\-29 |
| Bill | C\-234 | C\-234 |
| Parliament | 44 | 44 |
| Session | 1 | 1 |
| Language | en | en |
| Supplied completeness | complete | complete |

Earlier source: [Open supplied source URL](<https://www.parl.ca/Content/Bills/441/Private/C-234/C-234_2/C-234_E.xml>)

Later source: [Open supplied source URL](<https://www.parl.ca/Content/Bills/441/Private/C-234/C-234_3/C-234_E.xml>)

**Declared scope:** full\_bill · Supported official XML publication: title, substantive introduction and complete legislative body; duplicate table of provisions and publication metadata are documented separately in the extraction record\.

The recorded source bundle was reconstructed from retained Parliament HTML and XML. Hashes check consistency; they do not authenticate a publisher signature or recorded retrieval time, or establish the law currently in force.

Completeness covers the supported XML publication structure; extraction details and explicit omissions are recorded below. Accepted findings compare bill wording; they do not establish legal effects.

## No accepted findings to display

Check the review status, coverage, and rejected candidates before drawing a conclusion.

## Coverage and limitations

- Supplied scope marked complete: **Yes**.
- Analyst reported coverage complete: **Yes**.
- Candidate limit reached: **No**.
- Semantic review records were supplied by the caller\. Hash binding checks consistency, not reviewer identity or independence\.
- This compares wording within the supplied scope\. It does not determine current law, constitutionality, legal effect, intent, or personal consequences\.
- Publication labels, dates, source URLs and completeness are supplied metadata\. The comparison engine does not independently download or authenticate the sources\.
- Exact quotation checks establish text membership, not semantic correctness\. A semantic review may share an analyst's blind spots and does not establish recall\.
- No verified findings means that no candidate passed the configured checks; it is not proof that there are no significant changes\.
- Clause labels are analyst annotations; source spans are computed from the supplied text\.

## Record and provenance

Hashes identify the supplied bytes or structured records used by this run; they do not authenticate the source or prove an interpretation.

- Comparison ID: ca\-44\-1\-c\-234\-en\-second\-reading\-to\-third\-reading
- Pair SHA-256: efcf737eaa12f6b95494256eb46c8bd33b1a10c91062189cb03da7acf6920ed9
- Earlier source SHA-256: 4945cef35a9d829f16dd142938250f7e193fdbcc53e8c10de96de61016443d71
- Later source SHA-256: 4d75972987b77be9ebd1a472d69fa0847ab5b4517ad80129d72d32e1a2b35d3b
- Schema / tool version: 1\.0 / 0\.3\.0a1

### Run metadata

```text
{
  "analyst_response_sha256": "899232f968e0298d21b1b14900d68e59da8217d9f052e643306c74d0381ab8f2",
  "auditor_responses": [],
  "callback_counts": {
    "analyst": 1,
    "auditor": 0
  },
  "context_separation": "Fresh contexts were instructed to read only assigned instructions, schema, and input; not an OS access boundary",
  "execution_commit": "9be78c0f70b0f65a0a979370b1cd7b77578431d2",
  "execution_kind": "assistant_mediated",
  "method": "Fresh assistant-context responses, reconstructed through supplied-review callbacks",
  "model_api_calls": 0,
  "model_identity_authenticated": false,
  "model_label": "ChatGPT delegated assistant contexts (exact model snapshot not authenticated)",
  "native_api_structured_decoding_exercised": false,
  "prompt_sha256": {
    "analyst": "3a67a6e0791ffda2c7559c08c04aab307608b125d1262c3f8061d41c92e45e99",
    "auditor": "8b6ebde7be422f72619bece91ec0f124465dede6d93f4c96345e8cf8248a95f8"
  },
  "reference_seal_sha256": "0136bee6e8cfa4fa52a163fdfce9dbe7bca7e7ea2646d95d6fd140d9e7170e6c",
  "schema_sha256": {
    "analyst": "bf603368352fc7d48d18839b54ddfc806eff0db289fb2cfc4564edf18c96391c",
    "auditor": "cebdee5170a8ea7b351e0c92eb5812532ff43fc1104f3f279ec6fe48565bef97"
  },
  "source_acquisition": {
    "integrity": "source hashes, publication metadata and extracted pair verified",
    "limitations": [
      "Offline reconstruction checks saved bytes, metadata and extraction consistency; it does not authenticate a publisher signature or the recorded retrieval time.",
      "Publication stages describe these documents, not current law or commencement.",
      "The extractor supports a bounded, documented XML vocabulary and rejects unsupported structures.",
      "No semantic analysis, independent review or model accuracy measurement occurs during acquisition."
    ],
    "manifest_sha256": "1ff36cd1c288d6b078ddea9e0c68af2dac11b1ad79e61ded7148dac36565dc5f",
    "method": "offline reconstruction of retained Parliament HTML and XML",
    "publisher_signature_verified": false,
    "retrieval_records_authenticated": false,
    "sources": {
      "new": {
        "document_url": "https://www.parl.ca/documentviewer/en/44-1/bill/C-234/third-reading",
        "extraction": {
          "chapter": null,
          "counts": {
            "canonical_text_chars": 3503,
            "comments_ignored": 0,
            "definitions": 2,
            "elements": 124,
            "page_breaks": 0,
            "preambles": 0,
            "schedules": 0,
            "sections": 2,
            "segments": 47,
            "source_text_chars": 3534
          },
          "included_sections": [
            "Identification/LongTitle",
            "Introduction/Summary",
            "Introduction/Enacts",
            "Body"
          ],
          "limitations": [
            "Only the documented observed English House bill XML vocabulary is supported.",
            "Unsupported schedules, tables, images, formula markup, deletion markup, and other structures fail closed.",
            "Publication metadata and the navigational table of provisions are excluded from the canonical substantive text and listed explicitly.",
            "XML line-ending and entity decoding applies; structural indentation, comments, and empty page-break markers are not substantive text.",
            "The parser checks supplied bytes and metadata consistency; it does not fetch or authenticate a live source.",
            "An assent-stage publication does not by itself determine current consolidated law or commencement of every provision."
          ],
          "limits": {
            "max_bytes": 2000000,
            "max_depth": 64,
            "max_elements": 50000,
            "max_source_text_chars": 2000000,
            "max_text_chars": 100000
          },
          "method": "parliament_bill_xml",
          "omitted_sections": [
            {
              "element_count": 1,
              "path": "/Bill/Identification[1]/BillNumber[1]",
              "reason": "publication metadata, represented separately from substantive text"
            },
            {
              "element_count": 7,
              "path": "/Bill/Identification[1]/Parliament[1]",
              "reason": "publication metadata, represented separately from substantive text"
            },
            {
              "element_count": 1,
              "path": "/Bill/Identification[1]/ShortTitle[1]",
              "reason": "publication metadata, represented separately from substantive text"
            },
            {
              "element_count": 1,
              "path": "/Bill/Identification[1]/RunningHead[1]",
              "reason": "publication metadata, represented separately from substantive text"
            },
            {
              "element_count": 6,
              "path": "/Bill/Identification[1]/BillHistory[1]",
              "reason": "publication metadata, represented separately from substantive text"
            },
            {
              "element_count": 1,
              "path": "/Bill/Identification[1]/BillRefNumber[1]",
              "reason": "publication metadata, represented separately from substantive text"
            }
          ],
          "publication_slot": "third-reading",
          "scope": "full_bill",
          "short_title": "",
          "source_sha256": "20d7d808d780e8c2d3fd0c4af0d14a23f3f8a9efa95f5f1e0c417520d41406fc",
          "stage": "third-reading-house",
          "stage_text": null,
          "text_convention": "Logical XML text; inline adjacency preserved; block segments joined by two LF characters plus one final LF.",
          "text_sha256": "4d75972987b77be9ebd1a472d69fa0847ab5b4517ad80129d72d32e1a2b35d3b",
          "title": "An Act to amend the Greenhouse Gas Pollution Pricing Act",
          "version": "1.0"
        },
        "recorded_retrieved_at_utc": "2026-12-02T16:51:43.437097+00:00",
        "xml_sha256": "20d7d808d780e8c2d3fd0c4af0d14a23f3f8a9efa95f5f1e0c417520d41406fc",
        "xml_url": "https://www.parl.ca/Content/Bills/441/Private/C-234/C-234_3/C-234_E.xml"
      },
      "old": {
        "document_url": "https://www.parl.ca/documentviewer/en/44-1/bill/C-234/second-reading",
        "extraction": {
          "chapter": null,
          "counts": {
            "canonical_text_chars": 3502,
            "comments_ignored": 0,
            "definitions": 2,
            "elements": 128,
            "page_breaks": 0,
            "preambles": 0,
            "schedules": 0,
            "sections": 2,
            "segments": 47,
            "source_text_chars": 3732
          },
          "included_sections": [
            "Identification/LongTitle",
            "Introduction/Summary",
            "Introduction/Enacts",
            "Body"
          ],
          "limitations": [
            "Only the documented observed English House bill XML vocabulary is supported.",
            "Unsupported schedules, tables, images, formula markup, deletion markup, and other structures fail closed.",
            "Publication metadata and the navigational table of provisions are excluded from the canonical substantive text and listed explicitly.",
            "XML line-ending and entity decoding applies; structural indentation, comments, and empty page-break markers are not substantive text.",
            "The parser checks supplied bytes and metadata consistency; it does not fetch or authenticate a live source.",
            "An assent-stage publication does not by itself determine current consolidated law or commencement of every provision."
          ],
          "limits": {
            "max_bytes": 2000000,
            "max_depth": 64,
            "max_elements": 50000,
            "max_source_text_chars": 2000000,
            "max_text_chars": 100000
          },
          "method": "parliament_bill_xml",
          "omitted_sections": [
            {
              "element_count": 1,
              "path": "/Bill/Identification[1]/BillNumber[1]",
              "reason": "publication metadata, represented separately from substantive text"
            },
            {
              "element_count": 7,
              "path": "/Bill/Identification[1]/Parliament[1]",
              "reason": "publication metadata, represented separately from substantive text"
            },
            {
              "element_count": 1,
              "path": "/Bill/Identification[1]/ShortTitle[1]",
              "reason": "publication metadata, represented separately from substantive text"
            },
            {
              "element_count": 1,
              "path": "/Bill/Identification[1]/RunningHead[1]",
              "reason": "publication metadata, represented separately from substantive text"
            },
            {
              "element_count": 7,
              "path": "/Bill/Identification[1]/BillHistory[1]",
              "reason": "publication metadata, represented separately from substantive text"
            },
            {
              "element_count": 2,
              "path": "/Bill/Identification[1]/BillSponsor[1]",
              "reason": "publication metadata, represented separately from substantive text"
            },
            {
              "element_count": 1,
              "path": "/Bill/Identification[1]/BillRefNumber[1]",
              "reason": "publication metadata, represented separately from substantive text"
            }
          ],
          "publication_slot": "second-reading",
          "scope": "full_bill",
          "short_title": "",
          "source_sha256": "9446960d19c3b1728486354327908280cdeb4262942a9ede8f2e9b87688fdfdd",
          "stage": "report-house",
          "stage_text": "Reprinted as amended by the Standing Committee on Agriculture and Agri-Food as a working copy for the use of the House of Commons at Report Stage and as reported to the House on November 23, 2022",
          "text_convention": "Logical XML text; inline adjacency preserved; block segments joined by two LF characters plus one final LF.",
          "text_sha256": "4945cef35a9d829f16dd142938250f7e193fdbcc53e8c10de96de61016443d71",
          "title": "An Act to amend the Greenhouse Gas Pollution Pricing Act",
          "version": "1.0"
        },
        "recorded_retrieved_at_utc": "2026-12-02T16:51:37.178778+00:00",
        "xml_sha256": "9446960d19c3b1728486354327908280cdeb4262942a9ede8f2e9b87688fdfdd",
        "xml_url": "https://www.parl.ca/Content/Bills/441/Private/C-234/C-234_2/C-234_E.xml"
      }
    }
  }
}
```

Government Watch alpha · A reproducible wording review, not a legal-effect determination. All approved findings remain visible in this report.
