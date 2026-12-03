# Independent retention review: development-final-frozen

Outcome: **PASS for the stated substantive projection, with explicit metadata scope below**. This is a retention review of saved artifacts, not an overall profile acceptance or a legal conclusion.

Source inventory seal: `9be175568d131b06b591d54778d5000db300cae6`. Inventory SHA-256: `a36a0247eaa63d7fe09d5b706e37c84febffefa8c9e429ae4406259a7d61cef7`.

The source requirements were sealed before output inspection. This verifier reads the sealed inventory, raw bundle sources, manifests, source-text segments, generated annotation records and canonical text. It imports only the Python standard library; production parser code and parser tests were not consulted. Its span and topology expectations are reconstructed from source inventory values, not from candidate annotations.

## Coverage

| Case | Side | Source blocks | Exact substantive slots | Declared metadata slots | Block tree nodes | Inline nodes | Projection errors |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| e01_c241 | old | 20 | 28/28 | 12 | 38 | 5 | 0 |
| e01_c241 | new | 20 | 28/28 | 11 | 38 | 5 | 0 |
| e04_c291 | old | 133 | 245/245 | 12 | 225 | 62 | 0 |
| e04_c291 | new | 141 | 201/201 | 11 | 237 | 32 | 0 |
| e06_c320 | old | 43 | 79/79 | 12 | 84 | 19 | 0 |
| e06_c320 | new | 43 | 69/69 | 11 | 84 | 14 | 0 |

Every source-text block is checked against its full raw source value. Every included direct text/tail slot is checked at the source-derived Unicode character offset, with its original owner and occurrence. The entire rendered block-tree event order, parent relationships, source-block roles, inline spans/ordinals/parent ordinals, reference values, source attributes and annotation occurrence order are checked. Separate checks cover marginal-note ownership and leading position, all amendment ancestor chains and conditions, version-specific title versus HTML title context, source hashes, saved-file hashes, canonical joins and every canonical segment offset.

## Scope accounting

Publication metadata omitted from canonical substantive text remains explicitly listed by source path and exact element count. Its raw XML is preserved and verified against the sealed source hash. Root identification attributes are also preserved in the raw XML; they are not claimed to appear in the generated substantive annotation projection. The JSON records every XML element, direct slot and metadata attribute's evidence category. The report does not convert declared metadata omissions into a claim that all XML slots are rendered in canonical text. No Body or Introduction omission is permitted by this verifier.

Aggregate metrics: `{"block_attributes_checked": 65, "direct_slots_checked": 650, "direct_slots_exact": 650, "inline_annotations_checked": 137, "inline_attributes_checked": 39, "metadata_attributes_not_projected": 45, "metadata_direct_slots_not_projected": 69, "metadata_elements_not_projected": 108, "source_attributes_total": 149, "source_blocks_checked": 400, "source_direct_slots_total": 719, "source_elements_total": 951, "structural_nodes_checked": 706}`.

## Title provenance

The older C-291 HTML page metadata uses the later title, while XML and printed HTML use the earlier title. The verifier requires the earlier version-specific extraction/publication title and retains the differing page/display title separately, including both printed-title evidence paths.

## Findings

No content, association, span, topology, title-provenance or integrity discrepancy was found against the sealed source requirements within the stated substantive projection.

## Mutation sensitivity

Mutation probes invoke the semantic projection verifier directly, bypassing serialized-file/hash gates. A probe passes only if its named semantic check detects the intentional loss or association change. These probes validate the reviewer, not the production parser.

- leading_note_dropped: detected (source_block_cardinality).
- nested_insertion_parent_changed: detected (inline_inline_parent_ordinal).
- nested_insertion_annotation_dropped: detected (inline_annotation_cardinality).
- reference_span_shifted: detected (inline_source_start).
- reference_type_changed: detected (inline_annotation_attributes).
- amendment_change_attribute_dropped: detected (block_attribute_cardinality).
- conditional_introduction_dropped: detected (source_block_cardinality).
- nested_amendment_parent_changed: detected (source_parent).
- version_title_replaced_by_page_title: detected (version_specific_title).
- external_reference_visible_value_changed: detected (source_block_text).

## Rebinding final artifacts

The JSON report fingerprints every reviewed manifest, pair, XML, HTML, extraction JSON and canonical text file. Run the same verifier with the same sealed inventory and new --bundle bindings, a distinct --review-label, and new output paths for a later frozen bundle review. Existing reports are never overwritten. A new report is required if any bound artifact changes; this exploratory review must not be cited as though it reviewed later bytes.

This review covers the source patterns actually present in the named cohort. It is not evidence for unseen XML vocabulary, all legislative documents, current consolidated law, semantic legal correctness, or production behavior on unsupported inputs.
