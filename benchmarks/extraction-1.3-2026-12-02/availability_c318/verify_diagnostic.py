#!/usr/bin/env python3
"""Verify the retained C-318 diagnostic offline without importing production code."""
from __future__ import annotations

import argparse
import hashlib
import json
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, urljoin, urlsplit

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[2]
PREVIOUS = REPO / "benchmarks/extraction-1.2-2026-12-02/evaluation_sources/e05_c318"
EXPECTED = (
    ("third-reading", "https://www.parl.ca/documentviewer/en/44-1/bill/C-318/third-reading", 302, "sources/third-reading.html"),
    ("first-reading", "https://www.parl.ca/documentviewer/en/44-1/bill/C-318/first-reading", 200, "sources/first-reading.html"),
    ("legisinfo", "https://www.parl.ca/legisinfo/en/bill/44-1/c-318", 200, "sources/legisinfo.html"),
    ("legisinfo-json", "https://www.parl.ca/legisinfo/en/bill/44-1/c-318/json", 200, "sources/legisinfo-json.json"),
)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


class TabReader(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tabs = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "a" and attrs.get("role") == "tab":
            self.tabs.append(attrs.get("href"))


def derive():
    observed = ROOT / "observed"
    manifest_raw = (observed / "manifest.json").read_bytes()
    manifest = json.loads(manifest_raw)
    assert manifest["network_requests"] == 4
    assert manifest["boundaries"]["automatic_redirects"] is False
    assert manifest["boundaries"]["automatic_retries"] is False
    assert manifest["boundaries"]["model_api_calls"] == 0
    assert len(manifest["requests"]) == len(EXPECTED)
    bodies = {}
    for item, (ident, url, status, file) in zip(manifest["requests"], EXPECTED):
        assert (item["id"], item["url"], item["http_status"], item["body_file"]) == (ident, url, status, file)
        assert item["response_url"] == url
        raw = (observed / file).read_bytes()
        assert len(raw) == item["body_bytes"] <= 2_000_000
        assert digest(raw) == item["body_sha256"]
        assert item["body_complete"] is True and item["body_limit_exceeded"] is False
        bodies[ident] = raw
    third = manifest["requests"][0]
    location = third["redirect_location"]
    target = urlsplit(urljoin(third["url"], location))
    assert target.scheme == "https" and target.netloc == "www.parl.ca"
    assert target.path == "/ErrorPage/Default.aspx"
    assert parse_qs(target.query) == {"Url": [third["url"]]}
    assert ("href=\"" + location + "\"").encode() in bodies["third-reading"]
    tabs = TabReader()
    tabs.feed(bodies["first-reading"].decode("utf-8"))
    assert tabs.tabs == ["/documentviewer/en/44-1/bill/C-318/first-reading"]
    prior_manifest_raw = (PREVIOUS / "manifest.json").read_bytes()
    prior_manifest = json.loads(prior_manifest_raw)
    prior_html = (PREVIOUS / "sources/old.html").read_bytes()
    assert bodies["first-reading"] == prior_html
    assert prior_manifest["sources"]["new"]["status"] == "failed"
    assert prior_manifest["sources"]["new"]["documents"] == []
    data = json.loads(bodies["legisinfo-json"])
    assert isinstance(data, list) and len(data) == 1
    bill = data[0]
    assert (bill["NumberCode"], bill["ParliamentNumber"], bill["SessionNumber"]) == ("C-318", 44, 1)
    assert bill["Id"] == 12260777
    assert bill["StatusNameEn"] == "Bill not proceeded with"
    assert bill["LatestBillEventDateTime"] == "2024-04-30T10:00:00"
    assert bill["PassedHouseThirdReadingDateTime"] is None
    assert bill["PassedFirstChamberThirdReading"] is False
    publications = [{key: entry[key] for key in ("PublicationId", "PublicationTypeNameEn")}
                    for entry in bill["Publications"]]
    assert publications == [{"PublicationId": 12273580, "PublicationTypeNameEn": "First Reading"}]
    third_stages = [stage for stage in bill["BillStages"]["HouseBillStages"]
                    if stage["BillStageNameEn"] == "Third reading"]
    assert len(third_stages) == 1 and third_stages[0]["StateNameEn"] == "Not completed"
    assert "the order for third reading of Bill C-318 was discharged" in bill["NotesEn"]
    assert "Standing Order 79" in bill["NotesEn"]
    return {
        "schema_version": "1.0", "result": "pass",
        "scope": "separate_retained_availability_diagnostic_not_benchmark_rescoring",
        "diagnostic_manifest_sha256": digest(manifest_raw),
        "previous_manifest_sha256": digest(prior_manifest_raw),
        "previous_result_unchanged": "incomplete; selected later publication HTTP302",
        "request_count": 4,
        "retained_body_count": 4,
        "retained_body_bytes": sum(len(raw) for raw in bodies.values()),
        "source_hashes": {name: digest(raw) for name, raw in bodies.items()},
        "third_reading": {
            "http_status": third["http_status"], "redirect_location": location,
            "destination_class": "official_error_route_not_publication_route",
            "redirect_followed": False,
        },
        "first_reading": {"http_status": 200, "same_bytes_as_previous_snapshot": True,
                          "advertised_publication_tabs": tabs.tabs},
        "legisinfo": {
            "bill_id": bill["Id"], "status": bill["StatusNameEn"],
            "latest_event_datetime_as_recorded": bill["LatestBillEventDateTime"],
            "third_reading_completed": bill["PassedFirstChamberThirdReading"],
            "third_reading_state": third_stages[0]["StateNameEn"],
            "third_reading_passed_datetime": bill["PassedHouseThirdReadingDateTime"],
            "publications": publications,
            "note_confirms_order_discharge_under_standing_order_79": True,
        },
        "interpretation": "The selected third-reading publication was not obtained; the inspected official publication surfaces list only first reading and official status records no completed third reading. This is stronger evidence than the prior HTTP302 alone, not proof about every possible archive.",
        "network_calls_during_verification": 0, "model_api_calls": 0,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Explicitly create the observation record once.")
    args = parser.parse_args()
    result = derive()
    path = ROOT / "findings.json"
    if args.write:
        with path.open("x", encoding="utf-8") as stream:
            stream.write(json.dumps(result, indent=2) + "\n")
    else:
        assert json.loads(path.read_bytes()) == result, "retained findings differ from independently derived facts"
    print(json.dumps({"result": "pass", "retained_requests": 4,
                      "third_reading_response": 302, "official_publications": ["First Reading"],
                      "network_calls": 0, "model_api_calls": 0}))


if __name__ == "__main__":
    main()
