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


def _add_bill_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--parliament", type=int, required=True)
    parser.add_argument("--session", type=int, required=True)
    parser.add_argument("--bill", required=True, help="Canadian federal bill number, for example C-234")
    parser.add_argument("--language", choices=("en",), default="en",
                        help="Automatic XML extraction currently supports English")
    parser.add_argument("--timeout", type=int, default=30,
                        help="Timeout per network operation, in seconds")


def _pair_input(path: Path) -> tuple[Any, dict[str, Any] | None]:
    if path.is_dir():
        from .acquisition import load_pair_input
        return load_pair_input(path)
    return read_json(path), None


def _protect_inputs(outputs: list[Path], inputs: list[Path]) -> None:
    """Reject overwriting source records before a write or a billable request."""
    protected = set()
    for path in inputs:
        if path.is_dir():
            names = ["manifest.json", "pair.json"] + [
                f"{folder}/{side}.{extension}" for side in ("old", "new")
                for folder, extension in (("sources", "html"), ("sources", "xml"),
                                          ("text", "txt"), ("extraction", "json"))]
            protected.update((path / name).resolve() for name in names)
        else:
            protected.add(path.resolve())
    if any(path.resolve() in protected for path in outputs):
        raise ContractError("Output would overwrite an input or retained source record; choose another location")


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
    versions = commands.add_parser("versions", help="List publication tabs from the official Parliament page")
    _add_bill_options(versions)
    versions.add_argument("--out", type=Path)
    acquire = commands.add_parser("acquire", help="Retrieve two supported official XML publications; no model calls")
    _add_bill_options(acquire)
    acquire.add_argument("--old", required=True, help="Earlier publication slot, for example first-reading")
    acquire.add_argument("--new", required=True, help="Later publication slot, for example third-reading")
    acquire.add_argument("--out", type=Path, required=True, help="New directory for the source bundle")
    bundle = commands.add_parser("verify-bundle", help="Reconstruct a retained official-source bundle offline")
    bundle.add_argument("directory", type=Path)
    template = commands.add_parser("evaluation-template", help="Prepare an unscored, hash-bound annotation template")
    template.add_argument("report", type=Path)
    template.add_argument("--out", type=Path, required=True)
    evaluate = commands.add_parser("evaluate", help="Score completed manual annotations for one retained report")
    evaluate.add_argument("report", type=Path)
    evaluate.add_argument("--annotations", type=Path, required=True)
    evaluate.add_argument("--out", type=Path, required=True)
    benchmark = commands.add_parser("benchmark", help="Recompute a retained assistant-mediated pilot; no model calls")
    benchmark.add_argument("directory", type=Path)
    benchmark.add_argument("--manifest", default="run.json", help="Run manifest relative to the benchmark directory")
    benchmark.add_argument("--out", type=Path, required=True, help="New summary JSON file")
    args = parser.parse_args(argv)
    try:
        if args.command == "benchmark":
            from .benchmark import aggregate_benchmark
            if args.out.exists() or args.out.is_symlink():
                raise ContractError("Benchmark summary output must be a new file")
            summary = aggregate_benchmark(args.directory, args.manifest)
            _write(args.out, _json(summary))
            print(f"Retained pilot reconstructed: {args.out.resolve()}")
            print("Assistant-mediated results; inspect split coverage, unscored cases and security probes separately.")
            return 0
        if args.command in {"versions", "acquire"}:
            from .acquisition import acquire_pair, list_versions
            from .parliament_http import OfficialClient
            client = OfficialClient(timeout=args.timeout)
            options = {"parliament": args.parliament, "session": args.session,
                       "bill_number": args.bill, "language": args.language, "client": client}
            if args.command == "versions":
                result = list_versions(**options)
                if args.out:
                    _write(args.out, _json(result))
                    print(f"Official publication tabs written to {args.out.resolve()}")
                else:
                    print(_json(result), end="")
                return 0
            result = acquire_pair(**options, old_version=args.old, new_version=args.new, out=args.out)
            pair = result["pair"]
            print(f"Official-source bundle: {args.out.resolve()}")
            print(f"Earlier: {pair['old']['version_label']} | {pair['old']['published_at']}")
            print(f"Later: {pair['new']['version_label']} | {pair['new']['published_at']}")
            print("Source snapshots and extracted text reconstructed locally. No model analysis performed.")
            return 0
        if args.command == "verify-bundle":
            from .acquisition import verify_bundle
            result = verify_bundle(args.directory)
            print(f"Bundle reconstructs from saved source snapshots: {result['pair']['comparison_id']}")
            print(f"Pair SHA-256: {result['manifest']['pair_sha256']}")
            print("Integrity verified offline; publisher signatures and recorded retrieval times are not authenticated.")
            return 0
        if args.command in {"evaluation-template", "evaluate"}:
            from .evaluation import prepare_evaluation, score_evaluation
            report = read_json(args.report)
            if args.command == "evaluation-template":
                _protect_inputs([args.out], [args.report])
                _write(args.out, _json(prepare_evaluation(report)))
                print(f"Unscored annotation template: {args.out.resolve()}")
                print("Complete an independent change inventory and finding judgments before requesting metrics.")
                return 0
            _protect_inputs([args.out / "evaluation.json"], [args.report, args.annotations])
            result = score_evaluation(report, read_json(args.annotations))
            _write(args.out / "evaluation.json", _json(result))
            print(f"Evaluation status: {result['status']}")
            print(f"Evaluation record: {(args.out / 'evaluation.json').resolve()}")
            return 0 if result["status"] == "scored" else 2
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
        pair, acquisition = _pair_input(args.pair)
        if args.command == "validate":
            validate_pair(pair)
            print(f"Valid supplied pair: {pair['comparison_id']} | SHA-256 {canonical_hash(pair)}")
            print("Retained official-source bundle reconstructed offline." if acquisition else
                  "Completeness and source provenance are caller assertions, not download verification.")
            return 0
        if args.command == "diff":
            if args.out:
                _protect_inputs([args.out], [args.pair])
            raw_diff = diff_pair(pair)
            if acquisition:
                raw_diff["source_acquisition"] = acquisition
            result = _json(raw_diff)
            if args.out:
                _write(args.out, result)
            else:
                print(result, end="")
            return 0
        if args.command == "prepare":
            _protect_inputs([args.out / name for name in (
                "pair.json", "analyst_request.json", "auditor_prompt.md", "auditor.schema.json", "manifest.json")],
                [args.pair])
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
                                                       "analysis_performed": False,
                                                       "source_acquisition": acquisition}))
            print(f"Prepared prompts in {args.out.resolve()}; no analysis or API calls performed")
            return 0
        if not 1 <= args.max_chars <= 100000:
            raise ContractError("max-chars must be between 1 and the supported 100000-character bound")
        _protect_inputs([args.out / name for name in (
            "report.json", "report.html", "report.md", "pair.json", "manifest.json", "candidates.json", "audits.json")],
            [args.pair] + ([args.candidates, args.audits] if args.command == "verify" else []))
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
        if acquisition:
            from .engine import BASE_LIMITATIONS
            report["provenance"]["source_acquisition"] = acquisition
            report["limitations"] = [
                "Publication metadata and complete supported XML scope were reconstructed from "
                "retained Parliament HTML/XML. Offline integrity does not authenticate publisher "
                "signatures or recorded retrieval times."
                if line == BASE_LIMITATIONS[1] else line for line in report["limitations"]]
        write_report(report, args.out)
        return _summary(report, args.out)
    except (ContractError, OSError, ValueError, RuntimeError) as exc:
        # Providers expose sanitized RuntimeError subclasses; source contents are not printed.
        print(f"Government Watch: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
