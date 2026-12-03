# Profile 1.3 development retention inventory: source-first notes

## Scope and procedural separation

Reviewer: `/root/retention_v13`, assigned independently from implementation.

This inventory was prepared from only the three historical source manifests and the six XML/six HTML files under `benchmarks/extraction-1.2-2026-12-02/evaluation_sources/{e01_c241,e04_c291,e06_c320}`. No production extractor, parser tests, extraction output, or prior result report was read while defining these expectations. No network or model API was used. Historical files were not changed.

The completed source inventory must be committed by the parent before output inspection is authorized. This document records source facts and requirements; it contains no claim that a parser has passed them. `inventory_sources.py` is a standalone standard-library source reader, included so this source inventory can be regenerated without importing production code.

These three pairs are development examples for profile 1.3. Their earlier evaluation designation does not make them an unseen evaluation cohort for this milestone. A fresh evaluation source inventory must be sealed separately before inspecting that cohort's extracted outputs.

## Reproduction and integrity

Run from repository root:

```sh
python benchmarks/extraction-1.3-2026-12-02/retention_review/inventory_sources.py --source-root benchmarks/extraction-1.2-2026-12-02/evaluation_sources --cases e01_c241 e04_c291 e06_c320 --output benchmarks/extraction-1.3-2026-12-02/retention_review/development-source-inventory.json
```

All twelve document byte lengths and SHA-256 values match their frozen source manifests. Manifest file hashes and source URLs are also recorded in the JSON. A separate `xml.dom.minidom` traversal was compared against the generated inventory: every element path, tag, parent, sibling position, attribute map and ordered child list matched; all direct text/tail slot identifiers, owners, anchors and raw values matched. This cross-check covered all 951 elements and 719 slots and did not invoke production code.

Inventory SHA-256: `a36a0247eaa63d7fe09d5b706e37c84febffefa8c9e429ae4406259a7d61cef7`.

### XML inventory counts

Counts include the entire XML document, including identification and introduction. All 719 inventoried direct text slots are non-whitespace. Element and attribute counts include empty elements and structural wrappers.

| Case | Side | Elements | Direct slots | Attributes | AmendedText | MarginalNote | DefinedTermEn | DefinitionRef | Ins | XRefExternal |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| e01_c241 | old | 62 | 40 | 14 | 1 | 2 | 0 | 0 | 0 | 2 |
| e01_c241 | new | 60 | 39 | 12 | 1 | 2 | 0 | 0 | 0 | 2 |
| e04_c291 | old | 306 | 257 | 40 | 19 | 18 | 9 | 11 | 29 | 7 |
| e04_c291 | new | 286 | 212 | 42 | 19 | 20 | 9 | 11 | 0 | 9 |
| e06_c320 | old | 122 | 91 | 21 | 6 | 2 | 0 | 1 | 5 | 8 |
| e06_c320 | new | 115 | 80 | 20 | 6 | 2 | 0 | 1 | 0 | 8 |

Total: 951 elements, 719 direct text slots, and 149 attributes across six XML documents. The JSON records full XML trees as ordered node records, every direct text and tail slot, all reading containers, provision chains, heading scopes, marginal-note ownership, semantic inline nesting and amended-text conditions.

### Frozen raw document hashes

| Source | Bytes | SHA-256 |
| --- | ---: | --- |
| e01_c241/old.xml | 3085 | `b2fd0689be25f6e99bcf5b5d077072b954a17b3dafa5852490ecdc7b8788694e` |
| e01_c241/old.html | 27561 | `1d94d6f7c76278a139e9f8ecbaee7cc1905f864236db9bed9ec872410ca1b3f9` |
| e01_c241/new.xml | 3021 | `0d88b7d9cc7f20ca2804abfd05d51220f8b44df0969baf66bd189d7ca0e0b88a` |
| e01_c241/new.html | 27229 | `531f99238b76f8af2729f7b95daf2d8ce244b9920cafb95f47e798d4a18a5265` |
| e04_c291/old.xml | 18176 | `512412c72e6f408d7c7bec596a849b27a204299c5547e7e8f473065bf9def63e` |
| e04_c291/old.html | 62326 | `9eae84a0f47c06901c2f2bb7dc16963164a44fc2c8eed4212c6b4e16872d2c0a` |
| e04_c291/new.xml | 19482 | `a5e7a0cad35c1ac5e55385c85a727c6322d430adbb1097cef9b0e32ba72b1ec0` |
| e04_c291/new.html | 62308 | `883e2a1fbea2e1802d322abf057ed37df7ec6afe2db2d3221022ba2cb18e911a` |
| e06_c320/old.xml | 6371 | `e42aabec6c708ae2b4806547a9f677b1d1b95341a16b1f583722cd91193661df` |
| e06_c320/old.html | 34775 | `5f29a1ebb45c1384ba26e418967b77871f3295ec9d9880d0892ccefe10f6ded7` |
| e06_c320/new.xml | 6248 | `fa821cbe883feccb5113708d28d87055838634e7fbf923ab38a3e7b9566ff361` |
| e06_c320/new.html | 34392 | `21eb2875be6d3548c17464c61fa0973239244b9c3a0a2dd10faaa68c41285c94` |

## Source-derived acceptance requirements

1. **Identity and title provenance.** A representation must identify the exact source bytes, version and URL. XML `Identification/LongTitle` is the version-specific title. HTML page title, Open Graph/description metadata and discovery title are separate contextual evidence. A page-level title disagreement must remain explicit rather than silently overwriting the title printed within the version.
2. **Direct text retention by occurrence.** Every meaningful `.text` and `.tail` value must remain recoverable with its exact raw value, order, anchor and owning element. Count totals, whole-document substring presence, or finding equivalent words in a different occurrence cannot establish this. A child tail belongs to the parent's mixed content; it is not part of the child's inline semantic value.
3. **Readable content and source evidence are distinct checks.** Exact raw provenance supports the audit. The primary reading representation must also retain body labels, marginal notes, headings, operative text and inline wording under the right provisions. Merely storing an untouched source blob would not show that the extracted reading representation is complete or correctly associated.
4. **Tree and attributes.** Source tags, paths, parent-child relationships, child order and attributes must remain auditable. Wrappers such as `AmendedText` and `SectionPiece`, empty `ShortTitle`, explicit `type`, `level`, `reference-type`, `change`, `style`, `svc`, and identification attributes must not be conflated with absent attributes.
5. **Annotation ownership.** Each marginal note belongs to its immediate heading or provision owner, with its source position retained. A note that precedes the owner's label must not disappear, become detached, or be assigned to a following subparagraph.
6. **Inline roles and nesting.** `DefinedTermEn`, `DefinitionRef`, `XRefExternal`, `Ins`, `Keep`, and `Emphasis` have separately inventoried roles and parent relationships. Their values include their descendants in order, but exclude their own tail. Insertion markup nested inside a defined term or definition reference must remain demonstrable.
7. **External reference values.** Each occurrence must preserve its full visible title and exact `reference-type`. These sources supply no URL target attributes on `XRefExternal`; a reference label or type must not be fabricated into a source-supplied link target.
8. **Amendment scope and conditions.** Every `AmendedText` occurrence must preserve its immediate parent and complete enclosing provision chain, including target text, labels and any conditional introduction. Identical replacement wording in another branch cannot satisfy an occurrence in the current branch.
9. **Headings and version additions.** Heading level and title, historical note, order and following sibling provision scope remain auditable. Material that exists only in one version is required for that version.
10. **Conservative display normalization.** Raw Unicode remains authoritative. For a display comparison the inventory collapses whitespace, strips outer whitespace and removes discretionary U+00AD soft hyphens only. Mixed content is concatenated in source order without introducing spaces at inline boundaries. Any broader normalization needs a documented reason and must not erase words or provenance.

These requirements were set from sources before seeing the output schema. A later checker may adapt field access to that schema, but must not weaken these source expectations to fit output behavior. Results should distinguish missing readable content, missing raw/audit evidence, broken association, and ambiguous mapping.

## Case-specific requirements

### C-241: leading marginal note inside an amended paragraph

Both versions have this exact chain:

`/Bill[1]/Body[1]/Section[1]/Subsection[1]/AmendedText[1]/SectionPiece[1]/Paragraph[1]`

Its ordered children are `MarginalNote`, `Label`, `Text`, and three `Subparagraph` elements. The note is **Tradesperson’s travel expenses**, the paragraph label is **(q.1)**, and the subparagraph labels are **(i)**, **(ii)** and **(iii)**. The note belongs to paragraph (q.1), before that label. It must remain associated with the introductory taxpayer/travel condition and the three following requirements.

The three requirements concern paying expenses under the employment contract, receipt of an allowance not included in income, and not claiming the same expenses under another provision. Their conjunctions and final punctuation are retained in direct text slots. The independent inventory does not infer a changed legal effect.

The old `AmendedText` has `change="ins"`; the new `AmendedText` has no such attribute. The enclosing bill subsection 1(2) separately says subsection (1) applies to the 2022 and subsequent taxation years. The heading's historical note is **R.S., c. 1 (5th Supp.)** and its title is **Income Tax Act**. Those associations are distinct from the paragraph's marginal note.

### C-291: title conflict, nested terms and references, and new end provisions

The old XML long title and printed HTML title say **child sexual abuse material**. The old HTML page title, description/Open Graph metadata and manifest discovery title instead say **child sexual abuse and exploitation material**. The old HTML printed cover title (line 249) and repeated printed title (line 344) agree with the old XML. The new XML and printed/page-level HTML title contexts use **child sexual abuse and exploitation material**. The source title disagreement is therefore an observed provenance issue, not permission to substitute the later wording into the earlier source.

Both XMLs contain nine `DefinedTermEn` elements and eleven `DefinitionRef` elements. The old XML contains 29 `Ins` elements; the new contains none. Eight old insertion occurrences are nested within semantic term/reference containers: one inside `DefinedTermEn` and seven inside `DefinitionRef`. In the first defined term, the source is `DefinedTermEn` direct text **child ** followed by an `Ins` child **sexual abuse material**. The full term is **child sexual abuse material**, and the parent `Text` continues with its separate tail ** means**. Dropping the direct prefix, insertion, or following tail changes the extracted wording or role.

The first nested term is at:

`/Bill[1]/Body[1]/Section[1]/Subsection[1]/AmendedText[1]/Section[1]/Subsection[1]/Text[1]/DefinedTermEn[1]`

The seven nested `DefinitionRef/Ins` occurrences are under bill sections 2, 3 (three occurrences), 4, 6 and 9. All are explicitly listed with full paths in `associations.semantic_inline`. Other definition references, including **computer data** and **computer system**, must keep their distinct occurrence and role. Defined terms also appear within marginal notes and amendment introductions; they are not limited to replacement body text.

Each version has 19 `AmendedText` occurrences. The old has 12 top-level bill sections; the new has 14. Source `Section` counts are higher (15 and 17) because some replacement text itself contains `Section` nodes. A checker must distinguish bill sections from nested source sections instead of treating every `Section` tag as an independent bill clause.

External references include **Criminal Code**, **Corrections and Conditional Release Act**, **Criminal Records Act**, **National Defence Act**, **An Act respecting the mandatory reporting of Internet child pornography by persons who provide an Internet service**, and **An Act to amend the National Defence Act and to make related and consequential amendments to other Acts**. The long titles have `reference-type="standard"`; the named Acts use `reference-type="act"`. The old has seven external-reference occurrences and the new nine, including two separate `Criminal Code` occurrences in new section 13.

The new-only heading **Transitional Provision**, marginal note **Proceedings not invalid**, and section **13** contain the ongoing-proceedings/document-validity text. The new-only heading **Coming into Force**, marginal note **First anniversary**, and section **14** contain commencement on the first anniversary of royal assent. Both new sections and their heading/note ownership are mandatory retained content.

### C-320: nested amendment and enclosing coordination condition

Each version contains six `AmendedText` occurrences, including one whose immediate parent is a `Paragraph`:

`/Bill[1]/Body[1]/Section[3]/Subsection[2]/Paragraph[2]/AmendedText[1]`

The enclosing bill section is **3**, the subsection is **(2)**, and the parent paragraph label is **(b)**. Subsection 3(2)'s direct text says:

> If section 6 of the other Act comes into force before subsection 2(2) of this Act, then

Paragraph (a) gives the deemed-never-in-force/repeal consequence. Paragraph (b) introduces replacement of subparagraph 142(1)(c)(i) of the Corrections and Conditional Release Act. Its nested `AmendedText/SectionPiece/Subparagraph` has label **(i)** and the full release-date/explanation wording. The amendment must remain under **3(2)(b)** and retain the **3(2)** condition; it cannot be promoted into an unconditional sibling of that subsection.

Subsection **3(3)** has its own conditional introduction and its own `AmendedText` with the same replacement wording. Subsection **3(4)** covers same-day commencement and refers to subsection (3). These are separate source occurrences, despite repeated wording. The branch association must be checked directly.

Subsection **3(1)** defines **other Act** using a `DefinitionRef` and the external standard title **An Act to Bring Fairness for the Victims of Violent Offenders**. External references to the Corrections and Conditional Release Act and Criminal Code must retain full values and `reference-type="act"`. There are eight external-reference occurrences per version.

The old XML has five `Ins` elements and the new none. Four `Keep` elements appear per version. In subsection 1(2)'s replacement text, `Keep` contains **par­** and its tail begins **ole**: raw evidence preserves the discretionary soft hyphen, while a readable rendering should yield **parole**, without introducing an extra space or dropping either fragment.

## Planned independent output review

After the parent confirms a commit seal, the reviewer may read new profile output schema and compare it against this inventory. The checker will read sources/inventory and output files directly, using standard-library logic with no import from production extraction code. It will check occurrence counts and identities, full source topology and attributes, direct-slot values, primary reading containers, marginal-note ownership, term/reference/insertion nesting, reference values, title provenance, and each amendment's complete conditional context. Any unsupported field or ambiguous mapping is an explicit unresolved finding, not a pass.

A fresh evaluation inventory and source-first notes will use the same standards, be committed before fresh output review, and remain separate from development evidence. No current statement is a profile acceptance decision.
