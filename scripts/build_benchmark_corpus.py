"""Acquire the preselected official cases once; retain failed attempts as evidence."""

from __future__ import annotations

import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from government_watch.acquisition import acquire_pair
from government_watch.contracts import read_json
from government_watch.parliament_http import OfficialClient


ROOT = Path(__file__).resolve().parents[1]
PILOT = ROOT / "benchmarks/pilot-2026-12-02"


class CapturingClient:
    def __init__(self):
        self.client = OfficialClient(max_requests=8)
        self.records = []

    def fetch(self, url, *, kind):
        result = self.client.fetch(url, kind=kind)
        self.records.append((kind, result))
        return result


def acquire(case):
    case_id = case["case_id"]
    if not re.fullmatch(r"[a-z0-9_]+", case_id):
        raise ValueError("Unsafe benchmark case identifier")
    folder = PILOT / "cases" / case_id
    folder.mkdir(parents=True, exist_ok=True)
    if (folder / "acquisition.json").exists() or (folder / "bundle").exists():
        raise ValueError("Benchmark acquisition already recorded; do not replace frozen evidence")
    client = CapturingClient()
    record = {"case_id": case_id, "status": "rejected", "reason": None,
              "requests_made": 0, "model_api_calls": 0, "captured_sources": []}
    try:
        result = acquire_pair(
            parliament=case["parliament"], session=case["session"], bill_number=case["bill_number"],
            old_version=case["old_version"], new_version=case["new_version"],
            out=folder / "bundle", client=client)
        (folder / "pair.json").write_bytes((folder / "bundle/pair.json").read_bytes())
        record.update(status="available", pair_sha256=result["manifest"]["pair_sha256"],
                      characters={side: len(result["pair"][side]["text"]) for side in ("old", "new")})
    except (ValueError, OSError, RuntimeError) as exc:
        # Acquisition/parser errors are sanitized; do not emit remote bodies.
        record["reason"] = str(exc)
    record["requests_made"] = client.client.requests_made
    captured = folder / "attempt_sources"
    if record["status"] == "rejected":
        captured.mkdir()
    for index, (kind, result) in enumerate(client.records):
        item = {"url": result.url, "kind": kind, "sha256": hashlib.sha256(result.raw).hexdigest(),
                "bytes": len(result.raw), "retrieved_at_utc": result.retrieved_at_utc,
                "http_status": result.status, "content_type": result.content_type}
        if record["status"] == "rejected":
            filename = f"{index + 1:02d}.{kind}"
            (captured / filename).write_bytes(result.raw)
            item["file"] = "attempt_sources/" + filename
        record["captured_sources"].append(item)
    (folder / "acquisition.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {key: record.get(key) for key in ("case_id", "status", "reason", "requests_made", "characters")}


if __name__ == "__main__":
    selection = read_json(PILOT / "selection.json")
    official = [case for case in selection["cases"] if case["source_kind"] == "official_publications"]
    with ThreadPoolExecutor(max_workers=2) as pool:
        for result in pool.map(acquire, official):
            print(json.dumps(result), flush=True)
