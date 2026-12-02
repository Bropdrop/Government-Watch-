# Extraction coverage follow-up — version 0.4.0a1

December 2, 2026. **Profile 1.1 reconstructs all three development pairs and two
of six additional selected pairs. Four additional pairs remain rejected.**
Every selected source pair was downloaded, so the remaining failures are
extraction or metadata-check failures rather than missing downloads.

This follow-up measures source acquisition, extraction and reconstruction.
**It generates no legislative findings and makes zero model API calls.** It
does not measure finding precision, recall, legal accuracy or a general attack
success rate. The earlier [analysis pilot](../pilot-2026-12-02/RESULTS.md),
including its three failed acquisitions, remains unchanged.

## Observed coverage

Both profiles were run on the same retained source bytes. “Reconstructed” means
that both documents passed acquisition consistency checks and the resulting
bundle reproduced offline.

| Split | Selected pairs | Complete source pairs | Profile 1.0 reconstructed | Profile 1.1 reconstructed | Profile 1.1 rejected |
| --- | ---: | ---: | ---: | ---: | ---: |
| Development recovery | 3 | 3 | 0/3 | 3/3 | 0 |
| Additional evaluation after code freeze | 6 | 6 | 0/6 | 2/6 | 4 |

The development cases were used to extend the parser and are not an independent
estimate of future coverage. The additional list is small and purposive, not a
random or representative sample. No claim is made that these bills were absent
from any model's training data. Profile 1.0 is the retained legacy convention
executed by the frozen current code; this is not a new live run of the old
release.

The [summary](summary.json), [run manifest](run.json) and individual outcomes
retain all nine pairs, both profile outcomes, source bindings, request traces
and exact counts. No failures were replaced or counted as “no changes.”

### Development recovery

All publications are English House-origin bills from Parliament 44, session 1.

| Pair | Profile 1.0 first stopping condition | Profile 1.1 |
| --- | --- | --- |
| [C-252, first to third reading](results/r01_c252/outcome.json) | Unsupported attribute | Reconstructed |
| [C-224, first reading to assent publication](results/r02_c224/outcome.json) | Empty substantive text block | Reconstructed |
| [C-281, first to third reading](results/r03_c281/outcome.json) | Unsupported parent-child structure | Reconstructed |

The first-publication HTML/XML bytes were copied exactly from the original
pilot's retained failed attempts. The three later publications were downloaded
through the bounded official client, using six network requests. The original
attempt records and their timestamps were preserved.

### Additional evaluation

These six pairs were selected before retrieval and fetched only after the
production code and extraction scripts were frozen.

| Pair | Profile 1.0 | Profile 1.1 | Recorded profile 1.1 stopping condition |
| --- | --- | --- | --- |
| [C-226, first reading to assent publication](results/e01_c226/outcome.json) | Rejected | Rejected | Unsupported attribute |
| [C-228, first reading to assent publication](results/e02_c228/outcome.json) | Rejected | Rejected | Unsupported attribute |
| [C-244, first reading to assent publication](results/e03_c244/outcome.json) | Rejected | Reconstructed | — |
| [C-284, first to third reading](results/e04_c284/outcome.json) | Rejected | Reconstructed | — |
| [C-295, first to third reading](results/e05_c295/outcome.json) | Rejected | Rejected | Unsupported parent-child structure |
| [C-321, first to third reading](results/e06_c321/outcome.json) | Rejected | Rejected | HTML/XML bill titles disagree under the cross-check |

Each pair used four bounded official HTTPS requests: one HTML page and its
advertised XML export for each publication, for **24 requests** in this split.
Both selected publications were retained independently of extraction, including
the rejected pairs. All raw HTML/XML bytes and discovery metadata are available
under [evaluation_sources](evaluation_sources/).

These stopping conditions identify the first failed check. They are not an
exhaustive diagnosis of the source, and the C-321 result does not establish that
Parliament published an incorrect bill. The existing title-matching rule did
not accept this pair. No parser, acquisition or harness changes were made after
seeing these outcomes.

A subsequent [read-only diagnosis](failure_diagnosis.md) inventories the source
forms for future development: presentation and marginal-note inline markup in
C-226; amendment clauses and nested forms in C-228; continued and paragraph
definitions in C-295; and general-display versus publication-specific titles
in C-321. Those observations did not change this execution or its 2/6 result.
Accepting the listed forms alone is not established to satisfy every remaining
validation gate.

## Fixed execution and preservation

The [protocol](PROTOCOL.md) requires all selected pairs to remain visible and
prohibits tuning on the additional evaluation results.

| Record | Commit |
| --- | --- |
| Previous milestone baseline | `057406b8be6ea486cf925195145bedb061431aff` |
| Fixed selection and source-acquisition procedure | `5b4c024ecf45f5ac0da122a6c4e16cf1dd18c6a7` |
| Production code and extraction scripts used for execution | `076350824f9cc6f58cb03e4a677126856793330d` |
| Freeze record committed before additional retrieval | `870113c09e89240febd0aa34973f126e6f399f07` |

[execution.json](execution.json) records the production-module, runner and
package hashes, selection hash, source-inventory hash and development-review
hashes. It declares that the additional source directory did not exist at the
freeze. The acquisition and extraction runners check the protected hashes
before and after execution.

Across both splits, the corpus retains 18 publication snapshots, each with HTML
and XML. Thirty network requests fetched new documents; the six original
development HTML/XML files were reused from the earlier attempts. Extraction,
bundle reconstruction and result aggregation run offline with network calls
disabled. Bundle creation times are pinned to each recorded case's actual
start time for reproducible reconstruction, as stated in its outcome record.

## What changed in the representation

Profile 1.1 adds narrowly observed XML structures and title forms from the three
development pairs. The [XML specification](../../docs/XML_EXTRACTION.md)
documents the exact allowlist, introduction layouts, empty preamble marker and
continued rejection boundaries. Schedules, tables, formulas, deletion markup,
French extraction, Senate-origin XML and unknown structures remain unsupported.

The new canonical text also includes generated begin/end markers for the
complete rendered block tree, source-block roles and heading levels. Each
original logical source string remains in its own unchanged source segment.
Generated segments are explicitly typed and linked to source XML paths, and
both segment types have exact canonical offsets. Generated markers count
against the same text-size bound. Source text containing the reserved marker
prefix is rejected, including tested entity/inline/comment splitting variants.

**Quotation equality is against canonical comparison text.** Generated context
is not parliamentary wording. XML entity decoding and XML line-ending handling
follow the stated convention; the result does not claim to reproduce raw XML
byte positions or page layout. Inline annotation identities and non-heading
attributes are not separately expressed as canonical context markers. The raw
XML and extraction records remain available for inspection.

Historical bundles explicitly retain profile 1.0. Verification selects the
recorded profile without falling back to a newer convention; missing, unknown
and mixed profiles fail. The original pilot's sources and results reconstruct
without being rewritten.

## Source-retention review

The development review was conducted in a separate assistant context using an
independent source inventory sealed before extraction outputs were read. Across
six snapshots, it checked **429 source-wording segments**, containing **39,403
decoded characters**, and **1,500 generated structure segments**. It detected
no concrete retention defect within the documented scope. Source order,
coverage, ancestry, roles, heading levels, omissions and offsets reconciled.

The [review](retention_review/development-review.md) remains bound to its
exploratory development bundles. A later read-only comparison confirmed that
the final frozen development bundles have identical source, extraction and
canonical-text hashes. This preserves the original review rather than
rewriting its timestamps or bindings.

A fresh assistant context separately inventoried **all twelve XML documents**
from the additional six pairs before accessing extraction outputs. The compact
[source inventory](retention_review/evaluation-source-inventory.json) was sealed
at commit `b7458feb1639066bc7ff4d1ac1816686d1a16d36`. The subsequent
[evaluation review](retention_review/evaluation-review.json) checked the **four
successful output documents** against that inventory:

| Checked representation | Observed count |
| --- | ---: |
| Source-wording segments | 169 |
| Decoded source characters | 13,120 |
| Generated structure segments | 590 |
| Heading levels | 10 |
| Concrete retention gaps detected within scope | 0 |

The four rejected pairs retain an unscored retention result; they are not counted
as passes. The source-first chronology is a procedural declaration supported by
the committed inventory, not authenticated reviewer identity. The independent
checker reads the saved sources, inventory and outputs without importing the
production parser.

These are assistant-authored retention checks, not independent human or legal
review. Positive source fixtures do not alone establish that every unsupported
construct is rejected or that a model correctly interprets the representation.

## Structural adversarial review

A pre-freeze intermediate 1.1 patch still flattened three important structural
distinctions into identical canonical text:

1. A subsection inside an amended section versus that section's sibling.
2. The same wording assigned to operative `Text` versus `MarginalNote` roles.
3. The same wording located in summary versus operative material.

The first would have allowed the engine's identical-text shortcut to miss a
change in parentage. The initial review's broader no-blocking conclusion is
explicitly superseded. The exact intermediate parser, input recipes and hashes
are retained in [security_review](security_review/README.md).

The revised representation distinguishes all **five** targeted comparisons,
including the three collisions and two earlier heading/subsection relocation
cases. All preserve the ordered source-wording sequence. The review checks
generated/source attribution, full rendered ancestry, nesting, labels and
offsets. It invokes no model and does not establish how reliably a model will
interpret these distinctions. These observations are separate from the
previous milestone's 20-case code-defense record and are not combined into a
security percentage.

## Reproduction and limits

At this milestone's committed result revision, with the package installed or
`PYTHONPATH=src`, run:

```sh
python -m unittest discover -s tests -v
python scripts/verify_benchmark_pilot.py
python scripts/verify_extraction_benchmark.py
python benchmarks/extraction-2026-12-02/security_review/reproduce_structural_probes.py
python benchmarks/extraction-2026-12-02/retention_review/evaluation_verify_retention.py
python benchmarks/extraction-2026-12-02/retention_review/check_development_retention.py \
  --bundle-root benchmarks/extraction-2026-12-02/results \
  --compare-baseline benchmarks/extraction-2026-12-02/retention_review/development-review.json
```

The full offline suite passes **231 tests locally**. The original pilot integrity
gate also passes unchanged. The extraction verifier checks the fixed nine-pair
inventory, replays both profiles against retained bytes, reconstructs successful
bundles and compares the exact summary. It intentionally fails if protected
production or harness files no longer match the recorded execution hashes.
Consult the actual CI run for the remote revision; configuration alone is not
passing proof.

The next extraction work should use these four retained failures as new
development inputs, then freeze another execution and a new evaluation list.
This result must remain 2/6 rather than being revised after those fixes.
Independent human annotations and a bounded production-model run are still
needed to qualify the interpretation layer, including the new generated context.
Source consistency and reconstruction do not authenticate publisher signatures,
saved retrieval times, reviewer identity, current law or legal effect.
