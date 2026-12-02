# Evidence report design

Version 0.2 also distinguishes supplied pairs from reconstructed acquisition
bundles. Bundle reports describe the retained HTML/XML checks, preserve source
records in run provenance, and state the limits of offline reconstruction.
They retain the same separation between exact evidence and semantic review.

The renderer produces two views of the same review record:

- `render_html(report)` returns a complete standalone HTML document.
- `render_markdown(report)` returns a portable Markdown report.

Both functions are in `src/government_watch/render.py`. They do not make network
requests, call models, change the input record, or decide whether findings pass.
The engine owns acceptance. The report makes that decision and its limits easy
to inspect.

## Reader hierarchy

The page starts with the bill identifier, source origin, reviewer mode, and
review status. A synthetic fixture is explicitly labeled as an example that
does not describe an actual bill. Fixture replay, supplied review replay, and
live model review have distinct wording. A live model run is never described
as independent verification of legal effect.

Next come candidate counts and the identity of both supplied bill versions:
Parliament, session, bill number, language, version label, publication date,
scope, and completeness assertion. Safe source links are offered without
implying that a URL authenticates the supplied text.

Accepted findings show their category, review priority, neutral interpretation,
exact before/after quotations, clause references, source offsets, optional
context quotations, and finding hash. The first five findings can receive
greater prominence. Every remaining accepted finding stays fully visible in
an additional-findings section; the presentation limit never removes evidence.

Held/rejected candidates remain in their own section with recorded failure
reasons. Auditor suggestions are labeled as suggestions that were not applied.
Coverage flags, limitations, errors, source hashes, pair hash, and run metadata
follow the evidence.

## Status language

- **Findings ready for review:** the configured review completed for the supplied
  scope. This does not establish exhaustive discovery or a legal conclusion.
- **No findings passed the configured checks:** no accepted findings were
  produced. This does not establish that the bill is unchanged.
- **Review incomplete / needs attention:** coverage or review is unresolved;
  any displayed findings cover only completed work.
- **Review failed:** no clean result can be inferred from the run.

Hashes identify input/record content. They do not authenticate a source or
prove the model's interpretation. Completeness is the supplier's assertion
about the declared scope, rather than verified document acquisition.

## Visual and accessibility choices

The HTML uses a navy header, warm cream background, teal accents, restrained
priority badges, and paired before/after evidence panels. Color is always
paired with text labels. It uses semantic headings and landmarks, a skip link,
visible keyboard focus, wrapping quotations, responsive single-column layouts
on smaller screens, and print styling. Fonts are local system fonts. There are
no scripts, external fonts, images, or remote stylesheets.

Quotation text uses preformatted wrapping without whitespace normalization.
Offsets are Unicode code points with an inclusive start and exclusive end.
No counterpart is labeled as no quoted counterpart supplied; that display
alone does not claim a real-world event or exhaustive proof of absence.

## Untrusted content

HTML escapes every source/model text value before interpolation. Priority
classes come from an allowlist; finding anchors use generated numeric IDs.
Links require an absolute HTTPS URL with a valid hostname and port. Credentials,
control characters, backslashes, and malformed URLs are rejected. The document
has a restrictive content-security policy and sends no referrer header.

Markdown metadata is escaped as text. Exact evidence uses code fences whose
delimiter is longer than any backtick run in the evidence, so an embedded
Markdown fence cannot terminate its container. Link destinations have their
angle delimiters encoded. Evidence is inert text even when it contains HTML,
Markdown, or instructions.

`tests/test_render.py` exercises malicious HTML and links, Markdown fence
escape attempts, exact Unicode/whitespace preservation, all-findings visibility,
review-mode labeling, incomplete/failed/empty states, rejected-candidate reasons,
source identity, input immutability, and the absence of remote assets.
