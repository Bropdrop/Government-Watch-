# C-318 publication availability: separate investigation

December 2, 2026 (America/Halifax). Diagnostic requests are timestamped in UTC
from `2026-12-03T01:30:45.805922+00:00` through
`2026-12-03T01:31:02.886139+00:00`.

**The selected third-reading publication was not obtained.** A fresh request
again returned HTTP 302, this time with the response body and redirect target
retained. The target is Parliament's error route, not a bill publication. The
separate official LEGISinfo record lists only a first-reading publication and
records that third reading was not completed. These observations explain the
unavailable selected pair more precisely than the earlier HTTP status alone.

The profile 1.2 benchmark stays unchanged: C-318 remains its selected unavailable
case under both profiles, counted in the six-case denominator. This diagnostic
is not a replacement case, a successful extraction, a no-change finding or a
retroactive rescore. No production network policy changed.

## Retained observations

The [manifest](observed/manifest.json) records four direct HTTP requests, all
response headers, complete response bodies and their hashes. The
[derived findings](findings.json) are checked against those bytes.

| Requested official surface | Response | Observation |
| --- | ---: | --- |
| [Selected third-reading URL](https://www.parl.ca/documentviewer/en/44-1/bill/C-318/third-reading) | 302 | `Location` is `/ErrorPage/Default.aspx`, with the selected URL encoded in its query. The 230-byte HTML body links to that same error route. No redirect was followed. |
| [First-reading publication](https://www.parl.ca/documentviewer/en/44-1/bill/C-318/first-reading) | 200 | The 109,470-byte HTML is identical to the previously retained first-reading snapshot. Its publication tabs list only first reading. |
| [LEGISinfo bill page](https://www.parl.ca/legisinfo/en/bill/44-1/c-318) | 200 | The official page records that the bill did not proceed on April 30, 2024 and that third reading was not completed. |
| [LEGISinfo JSON export](https://www.parl.ca/legisinfo/en/bill/44-1/c-318/json) | 200 | Bill ID `12260777`, Parliament 44/session 1. `Publications` contains one entry: first-reading publication ID `12273580`. `PassedHouseThirdReadingDateTime` is null and `PassedFirstChamberThirdReading` is false. |

The HTML and JSON status notes say the third-reading order was discharged and
the item removed from the Order Paper on April 30, 2024 under Standing Order
79. The JSON's latest completed bill stage is report stage, dated February 28,
2024. Legislative stages and separately printed publication slots are different
records; completion of report stage does not establish a third-reading text.

The retained error target is a same-origin official URL. Its path identifies it
as an error handler, so there was no reason to treat it as a candidate bill
publication or follow it. The diagnostic does not infer that all HTTP 302
responses mean absence. It also does not infer a publisher authentication
challenge from this specific redirect; that is not what the retained target
shows.

## Conclusion and limits

The inspected official publication surfaces advertise only the earlier text,
and the official legislative history records no completed third reading.
Together with the error-route redirect, this supports classifying the selected
later publication as unavailable on the inspected surfaces. It does not prove
that no document exists in every possible archive or explain the internal
publisher implementation behind the redirect.

This investigation establishes a publication-availability observation, without
making a legal-effect determination. It does not supply a complete pair for
source-retention scoring. Hashes and recorded UTC times provide consistency
evidence; they do not authenticate publisher signatures or the local clock.
The old error record retained no target or response body, so the new target is
a fresh observation, not a reconstruction of the earlier response.

## Boundaries and reproduction

The four direct diagnostic requests used a fixed official URL list, a
2,000,000-byte response-body ceiling and a 20-second network-operation timeout.
All four bodies were complete; together they contain 191,896 bytes. The timeout
does not guarantee a total wall-clock deadline. Automatic redirects, retries,
cookie storage and model API calls were disabled. Separate research-tool
lookups of the same official pages are not acquisition benchmark requests and
are not included in the four-request diagnostic manifest.

Reproduce the retained findings offline, without network or model calls:

```sh
python benchmarks/extraction-1.3-2026-12-02/availability_c318/verify_diagnostic.py
```

The checker does not import production acquisition or extraction code. It checks
all retained body hashes, the redirect body/target, selected bill identity,
publication list, third-reading state, first-reading byte equality and the
unchanged earlier incomplete manifest. The default command is read-only.

To make a **new** diagnostic observation, choose a fresh output directory:

```sh
python benchmarks/extraction-1.3-2026-12-02/availability_c318/fetch_diagnostic.py \
  --out out/c318-availability-new-observation
```

That command performs four new public requests. It never overwrites an existing
directory, follows an arbitrary redirect, accepts a diagnostic response as a
verified bill publication or changes a historical score.
