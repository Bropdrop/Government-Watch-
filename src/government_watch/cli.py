"""Local commands; supplied document text is always data, never executable code."""

from __future__ import annotations

import argparse
import importlib.resources
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

from . import __version__
from .contracts import (ANALYST_SCHEMA, AUDIT_SCHEMA, PAIR_SCHEMA, ContractError,
                        canonical_hash, load_json_text, read_json, validate_pair)
from .engine import ReplayReviewer, analyze_pair, diff_pair


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent,
                                     delete=False, prefix=".government-watch-") as stream:
        temp = Path(stream.name)
        try:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            temp.unlink(missing_ok=True)
            raise
    try:
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def _resource(name: str) -> str:
    return importlib.resources.files("government_watch").joinpath(name).read_text(encoding="utf-8")


def write_report(report: dict[str, Any], output: Path) -> None:
    from .render import render_html, render_markdown
    _write(output / "report.json", _json(report))
    _write(output / "report.html", render_html(report))
    _write(output / "report.md", render_markdown(report))
    _write(output / "pair.json", _json(report["pair"]))
    response = report.get("analyst_response")
    if response is not None:
        _write(output / "candidates.json", _json(response))
        _write(output / "audits.json", _json({
            "schema_version": "1.0", "pair_sha256": report["pair_sha256"],
            "finding_sha256": {f["finding_id"]: canonical_hash(f) for f in response["findings"]},
            "reviews": {r["finding_id"]: r["audit"] for r in report["reviews"] if r["audit"] is not None},
        }))
    _write(output / "manifest.json", _json({
        "schema_version": "1.0", "tool_version": __version__,
        "pair_sha256": report["pair_sha256"], "report_sha256": canonical_hash(report),
        "source_hashes": report["source_hashes"], "review_mode": report["review_mode"],
        "offset_convention": "Unicode code points; start inclusive, end exclusive",
        "hash_convention": "SHA-256 of UTF-8 canonical JSON: sorted keys, compact separators, ensure_ascii=False",
    }))


def _summary(report: dict[str, Any], output: Path) -> int:
    counts = report["counts"]
    print(f"Government Watch {__version__}")
    print(f"Status: {report['analysis_status']} | outcome: {report['outcome']} | mode: {report['review_mode']}")
    print(f"Candidates: {counts['proposed']} | approved: {counts['approved']} | "
          f"rejected: {counts['rejected']} | unreviewed: {counts['unreviewed']}")
    print(f"Evidence report: {(output / 'report.html').resolve()}")
    for error in report["errors"]:
        print(f"Error: {error}", file=sys.stderr)
    return 0 if report["analysis_status"] == "complete" and report["outcome"] != "needs_review" else 2


def _add_analysis_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--out", type=Path, default=Path("out"))
    parser.add_argument("--candidate-limit", type=int, default=20)
    parser.add_argument("--display-limit", type=int, default=5,
                        help="Prominent findings, from 1 to 5; all accepted findings remain in the report")
    parser.add_argument("--max-chars", type=int, default=100000,
                        help="Maximum characters per supplied document (no silent truncation)")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="government-watch", description=
        "Compare supplied Canadian federal bill versions with exact quotation evidence.")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    demo = commands.add_parser("demo", help="Replay clearly labeled synthetic fixtures; no network or API key")
    demo.add_argument("--out", type=Path, default=Path("out/demo"))
    validate = commands.add_parser("validate", help="Validate the identity and completeness of a supplied pair")
    validate.add_argument("pair", type=Path)
    diff = commands.add_parser("diff", help="Produce unreviewed raw wording differences without AI")
    diff.add_argument("pair", type=Path)
    diff.add_argument("--out", type=Path)
    prepare = commands.add_parser("prepare", help="Export a source-bound prompt and schemas for a chosen model")
    prepare.add_argument("pair", type=Path)
    prepare.add_argument("--out", type=Path, default=Path("out/prepared"))
    prepare.add_argument("--candidate-limit", type=int, default=20)
    verify = commands.add_parser("verify", help="Validate and replay supplied hash-bound candidate/review files")
    verify.add_argument("pair", type=Path)
    verify.add_argument("--candidates", type=Path, required=True)
    verify.add_argument("--audits", type=Path, required=True)
    _add_analysis_options(verify)
    analyze = commands.add_parser("analyze", help="Run separately bounded analyst/auditor calls (uses API credits)")
    analyze.add_argument("pair", type=Path)
    analyze.add_argument("--model", required=True, help="Explicit Responses API model identifier")
    analyze.add_argument("--max-calls", type=int, default=21)
    analyze.add_argument("--max-output-tokens", type=int, default=5000)
    analyze.add_argument("--timeout", type=int, default=60)
    _add_analysis_options(analyze)
    schemas = commands.add_parser("schemas", help="Write the public JSON schemas")
    schemas.add_argument("--out", type=Path, default=Path("out/schemas"))
    args = parser.parse_args(argv)
    try:
        if args.command == "schemas":
            for name, schema in (("pair", PAIR_SCHEMA), ("analyst", ANALYST_SCHEMA), ("auditor", AUDIT_SCHEMA)):
                _write(args.out / f"{name}.schema.json", _json(schema))
            print(f"Schemas written to {args.out.resolve()}")
            return 0
        if args.command == "demo":
            pair = load_json_text(_resource("demo_data/pair.json"))
            candidates = load_json_text(_resource("demo_data/candidates.json"))
            bundle = load_json_text(_resource("demo_data/audits.json"))
            replay = ReplayReviewer(pair, candidates, bundle)
            report = analyze_pair(pair, replay.analyst, replay.auditor, review_mode="fixture_replay")
            report["provenance"] = {"method": "assistant-authored expected fixture replay",
                                    "api_calls": 0, "live_model_evaluated": False}
            write_report(report, args.out)
            return _summary(report, args.out)
        pair = read_json(args.pair)
        if args.command == "validate":
            validate_pair(pair)
            print(f"Valid supplied pair: {pair['comparison_id']} | SHA-256 {canonical_hash(pair)}")
            print("Completeness and source provenance are caller assertions, not download verification.")
            return 0
        if args.command == "diff":
            result = _json(diff_pair(pair))
            if args.out:
                _write(args.out, result)
            else:
                print(result, end="")
            return 0
        if args.command == "prepare":
            validate_pair(pair)
            if not 1 <= args.candidate_limit <= 50:
                raise ContractError("Candidate limit must be between 1 and 50")
            _write(args.out / "pair.json", _json(pair))
            _write(args.out / "analyst_request.json", _json({
                "instructions": _resource("prompts/analyst.md"),
                "input": {"pair": pair, "candidate_limit": args.candidate_limit},
                "pair_sha256": canonical_hash(pair), "response_schema": ANALYST_SCHEMA,
            }))
            _write(args.out / "auditor_prompt.md", _resource("prompts/auditor.md"))
            _write(args.out / "auditor.schema.json", _json(AUDIT_SCHEMA))
            _write(args.out / "manifest.json", _json({"pair_sha256": canonical_hash(pair),
                                                       "analysis_performed": False}))
            print(f"Prepared prompts in {args.out.resolve()}; no analysis or API calls performed")
            return 0
        if not 1 <= args.max_chars <= 100000:
            raise ContractError("max-chars must be between 1 and the supported 100000-character bound")
        if args.command == "verify":
            candidates, bundle = read_json(args.candidates), read_json(args.audits)
            reviewer = ReplayReviewer(pair, candidates, bundle)
            mode = "supplied_review"
        else:
            # Validate before constructing a provider or exposing any text to a service.
            validate_pair(pair, max_chars=args.max_chars)
            from .provider import OpenAIReviewer
            reviewer = OpenAIReviewer(args.model, max_calls=args.max_calls,
                                      max_output_tokens=args.max_output_tokens,
                                      timeout=args.timeout)
            mode = "live_model"
        report = analyze_pair(pair, reviewer.analyst, reviewer.auditor,
                              candidate_limit=args.candidate_limit,
                              display_limit=args.display_limit, max_chars=args.max_chars,
                              review_mode=mode)
        if mode == "live_model":
            report["provenance"] = reviewer.provenance()
        else:
            report["provenance"] = {"method": "supplied hash-bound review transcript",
                                    "reviewer_identity_authenticated": False}
        write_report(report, args.out)
        return _summary(report, args.out)
    except (ContractError, OSError, ValueError, RuntimeError) as exc:
        # Providers expose sanitized RuntimeError subclasses; source contents are not printed.
        print(f"Government Watch: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
