# Diagnosis of the retained evaluation failures

The fixed six-pair evaluation remains **2 available, 3 rejected and 1 unavailable under both profiles**. This diagnosis explains the four unsuccessful cases. It does not change any source, outcome, production code or score. The full paths, hashes, exact raw XML excerpts, first-error locations and later static observations are in [failure_diagnosis.json](failure_diagnosis.json).

## First blockers and later constraints

| Pair | Retained result | First profile 1.2 blocker | Additional observed constraints |
| --- | --- | --- | --- |
| C-241 | Rejected | `Paragraph` contains `MarginalNote` | That leading note also violates the current `Label`, `Text` ordering rule. |
| C-291 | Rejected | `MarginalNote` contains `DefinedTermEn` | The old text also nests `Ins` inside defined terms and definition references. Both publications use `XRefExternal reference-type="standard"`. |
| C-318 | Unavailable | The selected third-publication request returned HTTP 302; the client did not follow it | Only the old HTML/XML were retained. There is no complete pair to extract. |
| C-320 | Rejected | `XRefExternal reference-type="standard"` | Both publications later nest `AmendedText` inside a paragraph, outside the qualified child and order rules. |

Sources: [C-241 outcome](results/e01_c241/outcome.json), [C-291 outcome](results/e04_c291/outcome.json), [C-318 outcome](results/e05_c318/outcome.json), [C-320 outcome](results/e06_c320/outcome.json). The additional constraints come from retained XML compared with the unchanged validator, as recorded in the diagnostic JSON.

### C-241: a marginal note inside a paragraph

The first unsupported node is the paragraph at `/Bill/Body[1]/Section[1]/Subsection[1]/AmendedText[1]/SectionPiece[1]/Paragraph[1]`. It begins with this exact source substring:

```xml
<MarginalNote>Tradesperson’s travel expenses</MarginalNote>
```

Both publications have the structure. Profile 1.1 stops earlier in the old publication at `AmendedText change="ins"`; profile 1.2 supports that annotation and reaches the paragraph. Allowing the marginal-note child alone would still leave an ordering failure: the current paragraph contract begins with `Label`, then `Text`. A future implementation needs a bounded decision about the note's position and its rendered ancestry, including negative cases for duplicate or misplaced notes and labels. [Retained old XML](evaluation_sources/e01_c241/sources/old.xml) · [retained new XML](evaluation_sources/e01_c241/sources/new.xml)

### C-291: defined-term context and inline insertions

Both profiles first stop at `MarginalNote→DefinedTermEn`. Later source constructs include `DefinedTermEn→Ins` and `DefinitionRef→Ins` in the old publication, and the unsupported external-reference value `standard` in both publications. A future development task must cover those separate structures and preserve adjacent wording, insertion context and the distinction between defining a term and referring to it. The inventory of later mismatches is a static observation, not a promise that accepting those forms would make the whole pair pass. [Retained old XML](evaluation_sources/e04_c291/sources/old.xml) · [retained new XML](evaluation_sources/e04_c291/sources/new.xml)

The old HTML also illustrates why publication-specific titles matter. Its general display title includes “and exploitation”, while its selected publication title and XML long title do not. A separate diagnostic using the frozen profile 1.2 title reader succeeds and matches the publication title to the XML. That title result does not recover the rejected pair or qualify source retention. [Retained old HTML](evaluation_sources/e04_c291/sources/old.html)

### C-320: reference value, followed by nested amendment scope

The first profile 1.2 error comes from `/Bill/Body[1]/Section[3]/Subsection[1]/Text[1]/XRefExternal[1]`, whose exact source is:

```xml
<XRefExternal reference-type="standard">An Act to Bring Fairness for the Victims of Violent Offenders</XRefExternal>
```

The public error says “unsupported attribute value or publication stage”. Here the offending value is the reference type. The retained XML stage values match their requested first- and third-reading slots; the diagnostic did not find a stage mismatch.

Later, both publications have `Paragraph→AmendedText` at `/Bill/Body[1]/Section[3]/Subsection[2]/Paragraph[2]/AmendedText[1]`. This child and the paragraph ordering remain unsupported. Qualifying the reference attribute alone would therefore leave another blocker. Any later support must preserve the amendment's enclosing conditional paragraph, its labels and its structural boundaries. Profile 1.1 stops earlier at `SectionPiece→Subparagraph`, a form already supported by profile 1.2. [Retained old XML](evaluation_sources/e06_c320/sources/old.xml) · [retained new XML](evaluation_sources/e06_c320/sources/new.xml)

### C-318: incomplete retrieval

The retained manifest reports HTTP 302 for the selected later-publication request, with redirects and retries disabled. It retains the old HTML and XML, and no new publication documents. The old discovery record lists only the first-reading slot. These facts establish unavailability in this run; they do **not** establish that a third-reading publication does not exist. No redirect target or unretained response body is available in this record. [Source manifest](evaluation_sources/e05_c318/manifest.json)

Availability discovery belongs in a subsequent task. This selection and its denominator must remain unchanged. Any later redirect support would require bounded destination validation and fresh retained evidence; an arbitrary redirect or replacement pair would not resolve this benchmark case.

## Method and limits

This was a post-evaluation assistant review of source snapshots, outcomes and frozen code. It is separate from the source-first retention review. For the three rejected pairs, the unchanged structural validator was called on each retained XML and the failing node was located through its exception traceback. The benchmark itself stops on the old publication; new-publication diagnostics are additional observations, not rescoring. Later mismatches were read from the vocabulary and paragraph-order contracts without disabling any guard.

Frozen profile 1.2 title discovery succeeded on all seven retained HTML documents inspected here. Their publication titles matched XML under the existing narrow comparison rule, and their XML stage values matched the requested slots. Those limited comparisons do not qualify complete extraction, an unavailable pair, publisher authenticity, legal meaning or semantic model accuracy.

No network requests or model API calls were made for this diagnosis. The protected runtime revision is `27dde1823af4dbe19b1db9d71167f09e444674ca`; its freeze record was committed at `9afcb41f8cf1789aa986c55b88052c159f239845`. Rejections preserve unsupported content as explicit failures instead of silently dropping it. They are not a general attack-resistance measurement.

These cases can become development inputs for the next milestone. Changes require a new code freeze and a new evaluation selection while preserving this run's outcomes.
