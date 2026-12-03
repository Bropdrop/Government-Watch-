#!/usr/bin/env python3
"""Retain a separate bounded C-318 availability diagnostic; never rescore a run.

This script makes only the four fixed public requests below. Redirects, retries,
cookie storage, publisher authentication and model API calls are not provided.
Every HTTP response, including a redirect/error, is evidence rather than an
accepted bill publication. Run into a fresh directory to preserve prior bytes.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib import error, request
from urllib.parse import urlsplit


URLS = (
    ("third-reading", "https://www.parl.ca/documentviewer/en/44-1/bill/C-318/third-reading"),
    ("first-reading", "https://www.parl.ca/documentviewer/en/44-1/bill/C-318/first-reading"),
    ("legisinfo", "https://www.parl.ca/legisinfo/en/bill/44-1/c-318"),
    ("legisinfo-json", "https://www.parl.ca/legisinfo/en/bill/44-1/c-318/json"),
)
MAX_BODY_BYTES = 2_000_000
TIMEOUT_SECONDS = 20


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def now():
    return datetime.now(timezone.utc).isoformat()


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    (args.out / "sources").mkdir()
    opener = request.build_opener(request.ProxyHandler(), NoRedirect())
    record = {
        "schema_version": "1.0",
        "kind": "separate_c318_publication_availability_diagnostic",
        "started_at_utc": now(),
        "boundaries": {
            "maximum_requests": len(URLS), "maximum_body_bytes_per_response": MAX_BODY_BYTES,
            "network_operation_timeout_seconds": TIMEOUT_SECONDS,
            "automatic_redirects": False, "automatic_retries": False,
            "model_api_calls": 0,
            "all_response_bodies_are_diagnostic_evidence_not_accepted_publications": True,
            "timeout_is_not_a_total_wall_clock_guarantee": True,
        },
        "requests": [],
    }
    for name, url in URLS:
        parsed = urlsplit(url)
        assert parsed.scheme == "https" and parsed.netloc == "www.parl.ca"
        assert not parsed.query and not parsed.fragment
        item = {"id": name, "url": url, "started_at_utc": now()}
        req = request.Request(url, method="GET", headers={
            "User-Agent": "Government-Watch (separate C-318 availability diagnostic)",
            "Accept": "application/json" if name.endswith("json") else "text/html",
            "Accept-Encoding": "identity",
        })
        response = None
        try:
            try:
                response = opener.open(req, timeout=TIMEOUT_SECONDS)
            except error.HTTPError as exc:
                response = exc
            with response:
                item.update(http_status=response.code, response_url=response.geturl(),
                            reason=str(response.reason),
                            headers=list(response.headers.raw_items()),
                            redirect_location=response.headers.get("Location"))
                raw = response.read(MAX_BODY_BYTES + 1)
                oversized = len(raw) > MAX_BODY_BYTES
                if oversized:
                    raw = raw[:MAX_BODY_BYTES]
                extension = ".json" if name.endswith("json") else ".html"
                relative = "sources/" + name + extension
                (args.out / relative).write_bytes(raw)
                item.update(body_file=relative, body_bytes=len(raw), body_sha256=sha256(raw),
                            body_complete=not oversized, body_limit_exceeded=oversized)
        except (OSError, error.URLError, TimeoutError) as exc:
            item["request_error_type"] = type(exc).__name__
            item["request_error"] = str(exc)
        item["finished_at_utc"] = now()
        record["requests"].append(item)
        record["network_requests"] = len(record["requests"])
        (args.out / "manifest.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"id": name, "http_status": item.get("http_status"),
                          "redirect_location": item.get("redirect_location"),
                          "body_bytes": item.get("body_bytes"),
                          "error": item.get("request_error_type")}))
    record["finished_at_utc"] = now()
    (args.out / "manifest.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
