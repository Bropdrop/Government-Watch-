#!/usr/bin/env python3
"""Retain fixed extraction-corpus sources without parsing legislative XML.

The six evaluation pairs may only be fetched after execution hashes are frozen.
Existing attempts are never overwritten and every failed selection is retained.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from government_watch.contracts import read_json
from government_watch.parliament_http import OfficialClient, build_document_url, discover_document


ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "benchmarks/extraction-2026-12-02"


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def write_new(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


def require_freeze() -> dict:
    frozen = read_json(CORPUS / "execution.json")
    if frozen["selection_sha256"] != digest((CORPUS / "selection.json").read_bytes()):
        raise RuntimeError("Selection changed after execution freeze")
    for relative, expected in frozen["code_sha256"].items():
        if digest((ROOT / relative).read_bytes()) != expected:
            raise RuntimeError("Code changed after extraction execution freeze")
    return frozen


def retain(folder: Path, side: str, kind: str, raw: bytes, record: dict) -> dict:
    relative = f"sources/{side}.{kind}"
    target = folder / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("xb") as stream:
        stream.write(raw)
    return {**record, "file": relative, "kind": kind, "sha256": digest(raw), "bytes": len(raw)}


def inherited_old(case: dict, folder: Path) -> dict:
    prior = ROOT / "benchmarks/pilot-2026-12-02/cases" / case["prior_case_id"]
    original = read_json(prior / "acquisition.json")
    records = []
    discovery = None
    for record in original["captured_sources"]:
        raw = (prior / record["file"]).read_bytes()
        if record["sha256"] != digest(raw) or record["bytes"] != len(raw):
            raise RuntimeError("Retained development source bytes changed")
        row = {key: record[key] for key in ("url", "content_type", "retrieved_at_utc", "http_status")}
        row["inherited_from"] = str((prior / record["file"]).relative_to(ROOT))
        records.append(retain(folder, "old", record["kind"], raw, row))
        if record["kind"] == "html":
            discovery = discover_document(raw, record["url"])
    if {record["kind"] for record in records} != {"html", "xml"} or discovery is None:
        raise RuntimeError("Earlier failed pilot did not retain a complete first-publication source")
    return {"status": "downloaded", "origin": "retained_prior_attempt", "error": None,
            "discovery": discovery, "documents": records, "network_requests": 0}


def fetch_side(case: dict, side: str, folder: Path, client: OfficialClient) -> dict:
    before = client.requests_made
    output = {"status": "failed", "origin": "bounded_official_https", "error": None,
              "discovery": None, "documents": [], "network_requests": 0}
    try:
        url = build_document_url(case["parliament"], case["session"], case["bill_number"],
                                 case["language"], case[f"{side}_version"])
        html = client.fetch(url, kind="html")
        output["documents"].append(retain(folder, side, "html", html.raw, {
            "url": html.url, "content_type": html.content_type,
            "retrieved_at_utc": html.retrieved_at_utc, "http_status": html.status,
            "inherited_from": None,
        }))
        discovery = discover_document(html.raw, url)
        output["discovery"] = discovery
        xml = client.fetch(discovery["xml_url"], kind="xml")
        output["documents"].append(retain(folder, side, "xml", xml.raw, {
            "url": xml.url, "content_type": xml.content_type,
            "retrieved_at_utc": xml.retrieved_at_utc, "http_status": xml.status,
            "inherited_from": None,
        }))
        output["status"] = "downloaded"
    except (ValueError, OSError, RuntimeError) as exc:
        # Client/discovery errors are sanitized; unexpected raw exceptions are not echoed.
        output["error"] = str(exc) if isinstance(exc, ValueError) else type(exc).__name__
    output["network_requests"] = client.requests_made - before
    return output


def acquire(case: dict) -> dict:
    if not re.fullmatch(r"[a-z0-9_]+", case["case_id"]):
        raise RuntimeError("Invalid selected case identifier")
    evaluation = case["split"] == "post_freeze_evaluation"
    if evaluation:
        require_freeze()
    folder = CORPUS / ("evaluation_sources" if evaluation else "development_sources") / case["case_id"]
    if folder.exists():
        raise RuntimeError("Attempt already exists; preserve it instead of replacing it")
    folder.mkdir(parents=True)
    client = OfficialClient(max_requests=4)
    old = fetch_side(case, "old", folder, client) if evaluation else inherited_old(case, folder)
    new = fetch_side(case, "new", folder, client)
    record = {"schema_version": "1.0", "case_id": case["case_id"], "split": case["split"],
              "selection_sha256": digest((CORPUS / "selection.json").read_bytes()),
              "sources": {"old": old, "new": new}, "network_requests": client.requests_made,
              "model_api_calls": 0,
              "status": "downloaded" if old["status"] == new["status"] == "downloaded" else "incomplete"}
    write_new(folder / "manifest.json", record)
    if evaluation:
        require_freeze()
    return {"case_id": case["case_id"], "status": record["status"],
            "network_requests": record["network_requests"],
            "errors": [side["error"] for side in (old, new) if side["error"]]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("development", "evaluation"))
    args = parser.parse_args()
    wanted = "development_recovery" if args.phase == "development" else "post_freeze_evaluation"
    cases = [item for item in read_json(CORPUS / "selection.json")["cases"] if item["split"] == wanted]
    if args.phase == "evaluation":
        require_freeze()
    with ThreadPoolExecutor(max_workers=2) as pool:
        for outcome in pool.map(acquire, cases):
            print(json.dumps(outcome), flush=True)


if __name__ == "__main__":
    main()
