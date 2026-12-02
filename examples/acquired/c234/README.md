# Officially acquired C-234 publication pair

This bundle was created by the Government Watch acquisition command on
December 2, 2026, using live HTTPS requests to Parliament. The precise retrieval
times, URLs, content types, byte counts and hashes are retained in
`manifest.json`.

It compares the supported complete XML publications for **C-234, 44th
Parliament, first session**:

| Earlier publication | Later publication |
| --- | --- |
| First Reading, February 7, 2022 | Third Reading, March 29, 2023 |
| [Official page](https://www.parl.ca/documentviewer/en/44-1/bill/C-234/first-reading) | [Official page](https://www.parl.ca/documentviewer/en/44-1/bill/C-234/third-reading) |

These historical publications do not establish the bill's current status or
current law. The later publication is the House-passed text, not a later Senate
amendment record.

## Reproduce offline

From the repository root after installation:

```sh
government-watch verify-bundle examples/acquired/c234
government-watch diff examples/acquired/c234 --out out/c234-diff.json
government-watch prepare examples/acquired/c234 --out out/c234-prepared
```

Verification reads the preserved HTML/XML without network access. It checks
matching metadata, advertised XML exports, raw-source hashes, canonical text,
XML segment locations, and the complete pair. A changed or unsupported source
must fail instead of producing a partial comparison.

The [raw difference record](raw-diff.json) was generated without a model. It
contains wording differences, including formatting and structural changes; it
does not classify materiality or establish legal effects. No analyst findings,
audit approvals or accuracy scores have been generated for this bundle.

## Files and interpretation

- `sources/` retains the exact retrieved HTML and XML bytes.
- `text/` contains canonical XML text, with documented block separators.
- `extraction/` records exact canonical spans, XML paths, metadata and explicit
  omissions such as the duplicate table of provisions.
- `pair.json` is the analysis input; `manifest.json` binds its sources.

This whole-publication XML example has different text and hashes from the
earlier selected-clause HTML example in `examples/real/`. Its old candidate or
audit records must not be reused here. A bundle directory retains acquisition
checks; passing only its detached `pair.json` treats it as a supplied file.

Hashes and reconstruction establish consistency. They do not provide a
Parliament digital signature, authenticate a saved retrieval timestamp, or
prove a semantic interpretation. Parliament's source material retains its
applicable terms and attribution.
