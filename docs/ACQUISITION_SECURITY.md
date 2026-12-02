# Official-source acquisition boundary

The acquisition client retrieves supported Canadian federal bill publications
from `https://www.parl.ca`. It is not a general web scraper. The HTML page must
identify the requested bill and publication version, and must explicitly export
the exact XML file that the client retrieves next.

## Supported routes and observed publication slots

The canonical builder accepts a Parliament number, session number, `C-` or `S-`
bill number, language, and one of these publication IDs:

| Publication ID | English route ending | French route ending |
| --- | --- | --- |
| `first-reading` | `first-reading` | `premiere-lecture` |
| `second-reading` | `second-reading` | `deuxieme-lecture` |
| `third-reading` | `third-reading` | `troisieme-lecture` |
| `royal-assent` | `royal-assent` | `sanction-royal` |

English routes use `/documentviewer/en/P-S/bill/C-N/...`; French routes use
`/documentviewer/fr/P-S/projet-loi/C-N/...`. The builder does not assert that a
particular version exists. Version discovery returns only the links actually
present in the page's publication tabs. A tab may represent a publication slot
rather than the procedural event suggested by its URL.

For example, C-234's `second-reading` page identifies its actual document stage
as **As amended by committee**, dated November 23, 2022. The discovery result
keeps `version="second-reading"`, `version_tab_label="Second Reading"`, and
`version_label="As amended by committee"` separate. The header date is a
document date, not the retrieval time or a current-status claim.

The HTTP/discovery layer recognizes the observed routes above. This does not
expand the XML extraction layer's supported formats: extraction can reject a
language, stage, structure, or document that discovery recognizes.

### Primary observations

These official pages were inspected during development on December 2, 2026:

- [C-234 first-reading publication](https://www.parl.ca/documentviewer/en/44-1/bill/C-234/first-reading): saved HTML fixture, identity metadata, first-reading header and explicitly labelled XML export.
- [C-234 third-reading publication](https://www.parl.ca/documentviewer/en/44-1/bill/C-234/third-reading): saved HTML fixture and a distinct XML export.
- [C-234 second-reading publication](https://www.parl.ca/documentviewer/en/44-1/bill/C-234/second-reading): committee-amended header despite the URL slot.
- [C-49 second-reading publication](https://www.parl.ca/documentviewer/en/44-1/bill/C-49/second-reading): the same committee-amended publication convention.
- [C-49 royal-assent publication](https://www.parl.ca/documentviewer/en/44-1/bill/C-49/royal-assent): observed royal-assent tab, header and XML export.
- [S-13 first-reading publication](https://www.parl.ca/documentviewer/en/44-1/bill/S-13/first-reading): observed Senate-numbered bill route and XML export.
- [C-234 French first-reading publication](https://www.parl.ca/documentviewer/fr/44-1/projet-loi/C-234/premiere-lecture): observed localized route, metadata, tabs and French XML export.
- [C-59 French royal-assent publication](https://www.parl.ca/documentviewer/fr/44-1/projet-loi/C-59/sanction-royal): official indexed source for the `sanction-royal` route spelling.

Stage and template support is deliberately explicit. An unfamiliar actual stage
or changed HTML template fails for inspection; it is not silently relabelled.

## Network restrictions

`OfficialClient` permits only HTTPS, exactly `www.parl.ca`, and implicit port 443
or explicit `:443`. It rejects credentials, queries, fragments, control
characters, backslashes, percent-encoded paths, unknown routes and other hosts.
There is no arbitrary-URL retrieval entry point.

Only supported `DocumentViewer` bill pages and their observed
`/Content/Bills/...` XML exports are allowed. Export paths must repeat the same
bill number consistently and identify the requested Parliament/session and
language. XML edition numbers are not interpreted as procedural stages.

A client binds to the first requested bill identity, including its language.
Each successfully validated HTML page authorizes its exact XML export and
publication version. Guessing an XML URL, switching identities, or assigning
one export to conflicting versions is rejected. A new client is required to
acquire a different bill.

All redirects are rejected, including same-host redirects. If Parliament
changes a route, inspect the official route and update the supported adapter;
automatic redirect retries are not a fallback. There are no automatic retries,
cookies, or origin authentication handlers. TLS certificate verification uses
Python's normal HTTPS behavior.

Trusted deployment environment proxy settings are honored by default so the
client can operate behind managed network egress. They are operator routing
configuration, never read from the source document. Their values or credentials
are not inspected or logged. `OfficialClient(trust_env=False)` disables proxy
routing when direct access is desired. The origin URL restriction, verified
HTTPS, no-redirect policy, and absence of origin credentials apply in both modes.

Only the requested document and its authorized XML are retrieved. JavaScript,
stylesheets, images, links in bill content, XML external entities, and other
assets are never followed or executed.

## Resource and response checks

Defaults are eight request attempts, eight million response bytes per request,
and a 30-second network-operation timeout. Callers may choose positive finite
limits within the supported ceilings: 100 requests, 32 million bytes, and 120
seconds per network operation. Failed requests consume request budget.

The timeout is not a guarantee about total wall-clock time or remote server
execution. No retry or background continuation is scheduled after failure.

The response must have HTTP status 200 and a single supported content type:
`text/html` for a publication page; `application/xml` or `text/xml` for its
export. UTF-8 is required. Compressed responses are rejected; requests explicitly
ask for identity encoding. Declared lengths, actual byte counts and a bounded
read are checked. Partial responses are not accepted.

Errors contain fixed explanations and, when useful, an HTTP status number.
Raw error bodies, source fragments, credentials and unsafe URL text are not
included in exception messages.

## Discovery and parser boundaries

Discovery cross-checks the requested identity against HTML document metadata,
the page title, the selected publication tab, and the document's own header.
Exactly one labelled XML export and one document header are required. Duplicate
metadata, conflicting links, ambiguous tabs, malformed dates and unsupported
stages fail closed. A missing optional header date remains `None`; no date is
invented from the HTTP timestamp.

The original bytes are preserved. HTML entity decoding is used only to read
metadata and labels. The client rejects XML DTD/entity declarations, unsupported
encoding declarations and control characters. The dedicated XML extraction
layer must still validate the complete XML structure, identity, actual stage,
date, and supported content before making a comparison input.

### Long titles and cited short titles

The acquisition layer also checks HTML/XML title consistency. Extraction
profile 1.0 retains its original requirement that the page's title match the
XML long title after whitespace normalization.

Profile 1.1 first applies that same match. If it differs, the only alternative
is a source-backed short title: the first top-level body heading must read
`Short Title`; its first section must have marginal note `Short title`, label
`1`, and exactly one direct text block matching the observed sentence
`This Act may be cited as the ... Act.` The page title must equal that cited
title. A nonempty XML Identification/ShortTitle must also agree when this
fallback is used. The existing long-title match path is unchanged.

This handles the retained C-252, C-224 and C-281 development publications,
including C-252's empty XML ShortTitle placeholder, without dropping the title
check. A matching sentence in a quoted amendment, another section, duplicated
text, or a generated structural segment cannot establish the short title.
Bill identity, dates, stages, explicit export links and all source/hash checks
remain required. The test inputs and official URLs are retained under
`benchmarks/extraction-2026-12-02/development_sources/`.

### Profile 1.2: selected publication titles

The retained C-321 first-reading page has two title layers. Its general display
title uses the later wording, while the embedded publication's cover and body
titles agree with its old XML long title. Profile 1.2 therefore checks the
selected publication's own titles. The general display title remains recorded;
it cannot substitute for missing publication-title evidence.

The HTML adapter keeps its original result shape by default:
`discover_document(raw, url)` uses discovery profile `1.0`. Acquisition profile
1.2 explicitly requests `discovery_profile="1.2"`; profiles 1.0 and 1.1 continue
using the original discovery and title rules. Unknown discovery profiles fail.
The ordinary network client still validates the original identity/export gates
before authorizing XML retrieval. The additional publication-title checks occur
before acquisition accepts that XML as a comparison source.

The added reader requires balanced lexical HTML, at most 200,000 elements,
depth 64, bounded attributes and titles of at most 4,000 decoded characters.
It does not perform browser error recovery. Both title copies must occur in the
single English publication content region, inside its direct extension-namespace
wrapper and alongside the checked document header. Duplicate or mismatched
publication regions, namespace wrappers or title markers are rejected.

Two observed layouts are supported:

| Layout | Cover title | Body title |
| --- | --- | --- |
| Named long titles | Exactly one `div` with `ext:n="en-LongTitle-cover-mem"` and class `LongTitleMainHeading`, within the bill-label container and its heading in the third table row. | Exactly one `p` with `ext:n="en-LongTitle-body"` in the fourth row of a separate title table. |
| Legacy title tables | Exactly one English `div` with empty `ext:n` and the observed centered `0.95rem`/`2pc` title style, in the fourth table row. | Exactly one English `div` with empty `ext:n` and the observed justified `0.80rem`/`1pc` title style, in the fourth row of a separate table. |

Each title table has the observed `colgroup` and `tbody` structure and one
explicit English cell in the selected row. The preceding body row supplies its
bill/chapter label; the cover label comes from the corresponding observed label
container or preceding legacy row. Both labels must agree. Pre-assent labels
must equal the requested bill number; assent chapter labels must also equal the
XML chapter number. The cover must precede the body. Legacy and named layouts
cannot be mixed, and a missing or partial named layout cannot fall back to a
display-title comparison.

The candidate elements, their ancestors and inline spans use explicit tag,
attribute, class and conservative style allowlists. Unknown attributes,
foreign-language or namespace context, event handlers, hidden/active markup,
unsupported styles and malformed nesting fail. Script, style, template,
foreign-content and other unsupported title descendants cannot supply text.
Supported inline spans concatenate without inserting or dropping characters.
These checks concern bounded static source markup. External CSS and scripts
are never fetched or executed; this is not a claim to reproduce or authenticate
the browser's rendered appearance.

Cover/body agreement and the XML long-title comparison collapse whitespace and
map only the observed typographic right apostrophe `U+2019` to ASCII apostrophe.
The C-228 HTML uses `Companies’ Creditors`, while its XML uses
`Companies' Creditors`. This narrowly declared metadata comparison preserves
both original strings. It does not change canonical legislative wording or use
case folding, Unicode compatibility normalization, other punctuation mappings,
confusable matching or approximate text similarity.

Profile 1.2 bundles add a per-source `discovery` record containing the display
title, publication title, discovery profile, layout, original decoded cover/body
strings, their lexical HTML paths, label paths and comparison convention.
Offline verification recomputes the full record from the retained HTML and
compares it exactly. Tampered or missing records fail even when source byte
hashes have been updated. Historical profile 1.0/1.1 bundle records keep their
original shape and reconstruct under their explicit conventions.

The development HTML/XML and original source hashes are retained under
`benchmarks/extraction-1.2-2026-12-02/development_sources/`. These title checks
establish consistency within the supported templates, not publisher signatures
or independent legal interpretation.

## Evidence and remaining limits

`FetchResult` records the canonical URL, unchanged source bytes, content type,
HTTP status, UTC retrieval time and SHA-256 of those bytes. Acquisition bundle
verification must independently check the saved files and extraction metadata.

HTTPS retrieval and local hashes are useful provenance evidence. A local hash
is not a Parliament signature or an independently witnessed acquisition
receipt. Someone able to replace a complete bundle and its hashes can fabricate
a new bundle; the tool does not claim otherwise.

Acquisition establishes what was retrieved from a supported publication page.
It does not establish current consolidated law, whether every provision is in
force, the bill's current legislative status, or the correctness of a model's
interpretation. Those remain separate questions.

## Offline security tests

The HTTP tests use mocked transport and the checked-in official HTML fixtures.
They cover identity and stage mismatches, publication-slot labeling, missing
and duplicate exports, forged hosts and paths, authorization of XML URLs,
redirects, error sanitization, byte/request limits, MIME/encoding checks,
truncated responses, DTD/entity rejection, and preservation of raw bytes and
hashes. Tests do not access the network or spend model credits.
