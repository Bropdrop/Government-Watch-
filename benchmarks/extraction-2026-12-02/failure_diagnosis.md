# Post-evaluation extraction failure diagnosis

Read-only follow-up to the frozen extraction evaluation. **The recorded result remains 2 of 6 new evaluation pairs extracted under profile 1.1.** No parser, test, harness, prior artifact or score was changed. The execution revision is `076350824f9cc6f58cb03e4a677126856793330d`.

The complete path inventory and raw file hashes are in [failure_diagnosis.json](failure_diagnosis.json); original outcomes remain in [summary.json](summary.json). This inspection happened after evaluation and is development evidence for a future milestone.

## C-226: presentation attribute and marginal-note inline content

Both retained versions contain `pointsize="10"` on `/Bill/Introduction[1]/Preamble[1]/Provision[2]`. That is the first profile 1.1 rejection. Both also contain `MarginalNote/Emphasis style="italic"` for the defined-term reference `Minister` at `/Bill/Body[1]/Section[2]/MarginalNote[1]/Emphasis[1]`.

The attribute name suggests presentation, but these snapshots do not establish every allowed meaning or value. A later extension needs bounded attribute handling and exact inline retention. Merely allowing the first attribute would leave the marginal-note edge unsupported. Sources: [old XML](evaluation_sources/e01_c226/sources/old.xml), [new XML](evaluation_sources/e01_c226/sources/new.xml).

## C-228: amendment fragments and nested inline forms

The first version stops at `AmendedText change="ins"` in `/Bill/Body[1]/Section[2]/Subsection[1]/AmendedText[1]`. Inspection identifies several further unsupported forms:

| Observed form | Old occurrences | New occurrences |
| --- | ---: | ---: |
| `AmendedText@change="ins"` | 8 | 0 |
| `SectionPiece/Clause` | 8 | 8 |
| `SectionPiece/Subparagraph` | 8 | 8 |
| `XRefExternal/Keep` | 2 | 2 |
| `Label/Ins` | 2 | 0 |
| `Heading@type="transitional"` | 1 | 1 |

The `Clause` elements each contain `Label` and `Text`; their role and ancestry must be represented and validated explicitly. Insertion/inline forms need exact adjacency preservation and bounded attributes. A later implementation must preserve deletion/unknown-markup rejection. No pension-priority or other legal-effect conclusion is made here. Sources: [old XML](evaluation_sources/e02_c228/sources/old.xml), [new XML](evaluation_sources/e02_c228/sources/new.xml).

## C-295: structured and continued definitions

The first rejection occurs because `/Bill/Body[1]/Section[1]/AmendedText[1]/SectionPiece[1]` contains `ContinuedDefinition`. The old snapshot also has eight `Definition/Paragraph` edges and one `Keep/Ins` edge. The later snapshot has two `Definition/Paragraph` edges.

The continued definition follows the `manager` definition and states: “It does not include a person who is employed on a casual basis.” Its source also includes the French defined term `gérant`. Dropping this continuation would lose a limiting statement. A future implementation needs an explicit association between continuation and defined term, as well as full paragraph ancestry. The text above describes the proposal snapshot, not current law. Sources: [old XML](evaluation_sources/e05_c295/sources/old.xml), [new XML](evaluation_sources/e05_c295/sources/new.xml).

## C-321: two different title layers

The old page’s general display title and its embedded publication title differ:

| Retained field | Exact title |
| --- | --- |
| Old HTML display title | An Act to amend the Criminal Code (assaults against persons who provide health services and first responders) |
| Old XML LongTitle | An Act to amend the Criminal Code (assaults against health care professionals and first responders) |
| Old HTML publication cover/body | An Act to amend the Criminal Code (assaults against health care professionals and first responders) |
| New HTML display title and XML LongTitle | An Act to amend the Criminal Code (assaults against persons who provide health services and first responders) |

The old HTML contains the older title in the English nodes with `ext:n="en-LongTitle-cover-mem"` and `ext:n="en-LongTitle-body"`; both match the old XML. The general page title uses the wording found in the later publication. The old XML has an empty `ShortTitle` and no qualifying first short-title provision, so the existing narrow short-title fallback does not apply.

This suggests that a future importer should distinguish a general bill/display title from the selected publication’s own title. It does **not** justify skipping title checks or treating approximate title matches as identity proof. The retained snapshots do not establish why the website presents these two layers. A bounded publication-title parser would need explicit selectors, consistency across available cover/body title nodes, and rejection of ambiguity, alongside existing identity/stage/date/export checks. Sources: [old HTML](evaluation_sources/e06_c321/sources/old.html), [old XML](evaluation_sources/e06_c321/sources/old.xml), [new HTML](evaluation_sources/e06_c321/sources/new.html), [new XML](evaluation_sources/e06_c321/sources/new.xml).

## Next milestone requirements

1. Preserve these four failures as the frozen evaluation outcome.
2. Treat the inspected cases as development inputs in any subsequent grammar/title work.
3. Add focused source-retention, ancestry, spoofing and ambiguity checks for each newly supported form.
4. Freeze the next implementation before obtaining additional evaluation sources.

The issue lists inventory observed vocabulary and title facts; they are not a promise that accepting those forms would satisfy every remaining validation gate. There were no network requests or model API calls during this diagnosis.
