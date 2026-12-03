"""Integration gates using recorded sources and an explicitly fake transport."""

import contextlib
import copy
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from government_watch.acquisition import acquire_pair, list_versions, verify_bundle
from government_watch.cli import main
from government_watch.contracts import ContractError, canonical_hash, read_json
from government_watch.parliament_http import FetchResult, build_document_url, discover_document


ROOT = Path(__file__).resolve().parents[1]
XML = ROOT / "tests/fixtures/parliament_xml"


class FixtureClient:
    """Test timestamps and transport records are simulated, never benchmark data."""

    def __init__(self):
        self.calls = []
        self.sources = {}
        for slot, label in (("first-reading", "first"), ("third-reading", "third")):
            url = build_document_url(44, 1, "C-234", "en", slot)
            html = (ROOT / f"examples/real/sources/c234-{label}-reading.html").read_bytes()
            xml_url = discover_document(html, url)["xml_url"]
            self.sources[url] = (html, "text/html; charset=utf-8")
            self.sources[xml_url] = ((XML / f"c234-{label}.xml").read_bytes(), "application/xml")

    def fetch(self, url, *, kind):
        self.calls.append((url, kind))
        raw, content_type = self.sources[url]
        return FetchResult(url, raw, content_type, "2026-12-02T00:00:00+00:00",
                           hashlib.sha256(raw).hexdigest(), 200)


def create_bundle(output, client=None, **overrides):
    options = dict(parliament=44, session=1, bill_number="C-234", language="en",
                   old_version="first-reading", new_version="third-reading", out=output,
                   client=client or FixtureClient())
    options.update(overrides)
    return acquire_pair(**options)


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


class AcquisitionTests(unittest.TestCase):
    def cli(self, args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = main(args)
        return code, stdout.getvalue(), stderr.getvalue()

    def test_recorded_sources_reconstruct_without_network_or_models(self):
        with tempfile.TemporaryDirectory() as temp:
            client = FixtureClient()
            output = Path(temp) / "bill"
            acquired = create_bundle(output, client)
            checked = verify_bundle(output)
            self.assertEqual(acquired, checked)
            self.assertEqual(len(client.calls), 4)
            pair = checked["pair"]
            self.assertEqual(pair["old"]["published_at"], "2022-02-07")
            self.assertEqual(pair["new"]["published_at"], "2023-03-29")
            self.assertIn("Eighth anniversary or postponement", pair["new"]["text"])
            self.assertEqual(checked["manifest"]["pair_sha256"], canonical_hash(pair))
            self.assertFalse(checked["acquisition"]["publisher_signature_verified"])
            self.assertFalse(checked["acquisition"]["retrieval_records_authenticated"])
            # Original HTML newline bytes must survive every bundle write.
            self.assertEqual((output / "sources/old.html").read_bytes(),
                             client.sources[client.calls[0][0]][0])

    def test_new_and_legacy_profiles_are_explicit_and_do_not_share_canonical_text(self):
        with tempfile.TemporaryDirectory() as temp:
            modern = create_bundle(Path(temp) / "modern")
            legacy = create_bundle(Path(temp) / "legacy", extraction_version="1.0")
            for side in ("old", "new"):
                self.assertEqual(modern["manifest"]["sources"][side]["extraction_metadata"]["version"], "1.3")
                self.assertEqual(legacy["manifest"]["sources"][side]["extraction_metadata"]["version"], "1.0")
                self.assertNotEqual(modern["pair"][side]["text"], legacy["pair"][side]["text"])
                self.assertIn("[[Government Watch XML:", modern["pair"][side]["text"])
                self.assertNotIn("[[Government Watch XML:", legacy["pair"][side]["text"])
            self.assertIn("parser-generated context", modern["pair"]["scope"]["description"])
            self.assertNotIn("parser-generated", legacy["pair"]["scope"]["description"])

    def test_historical_bundle_reconstructs_with_its_retained_legacy_profile(self):
        directory = ROOT / "examples/acquired/c234"
        original = read_json(directory / "manifest.json")
        checked = verify_bundle(directory)
        self.assertEqual(checked["manifest"], original)
        self.assertEqual(checked["pair"], read_json(directory / "pair.json"))
        self.assertTrue(all(original["sources"][side]["extraction_metadata"]["version"] == "1.0"
                            for side in ("old", "new")))

    def test_invalid_requested_profile_is_rejected_before_transport(self):
        with tempfile.TemporaryDirectory() as temp:
            client = FixtureClient()
            for version in (None, [], {}, True, "2.0-SENSITIVE_SENTINEL"):
                with self.subTest(version=version), self.assertRaises(ContractError) as caught:
                    create_bundle(Path(temp) / "unused", client=client, extraction_version=version)
                self.assertNotIn("SENSITIVE_SENTINEL", str(caught.exception))
            self.assertEqual(client.calls, [])

    def test_invalid_retained_profile_never_falls_back_to_current_parser(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "bundle"
            create_bundle(output)
            original = read_json(output / "manifest.json")
            for value in (None, [], True, {}, {"version": []}, {"version": "2.0-SENSITIVE_SENTINEL"}):
                manifest = copy.deepcopy(original)
                manifest["sources"]["old"]["extraction_metadata"] = value
                write_json(output / "manifest.json", manifest)
                with self.subTest(value=value), self.assertRaises(ContractError) as caught:
                    verify_bundle(output)
                self.assertNotIn("SENSITIVE_SENTINEL", str(caught.exception))

    def test_internally_rehashed_mixed_profile_bundle_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            modern, legacy = Path(temp) / "modern", Path(temp) / "legacy"
            create_bundle(modern)
            create_bundle(legacy, extraction_version="1.0")
            current = read_json(modern / "manifest.json")
            old = read_json(legacy / "manifest.json")
            current["sources"]["old"] = old["sources"]["old"]
            for filename in ("sources/old.html", "sources/old.xml", "text/old.txt", "extraction/old.json"):
                shutil.copyfile(legacy / filename, modern / filename)
            pair = read_json(modern / "pair.json")
            pair["old"] = read_json(legacy / "pair.json")["old"]
            current["pair_sha256"] = canonical_hash(pair)
            write_json(modern / "pair.json", pair)
            write_json(modern / "manifest.json", current)
            with self.assertRaisesRegex(ContractError, "same extraction profile"):
                verify_bundle(modern)

    def test_extraction_file_profile_must_match_manifest_and_reconstruction(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "bundle"
            create_bundle(output)
            metadata = read_json(output / "extraction/old.json")
            metadata["extraction"]["version"] = "1.0"
            write_json(output / "extraction/old.json", metadata)
            manifest = read_json(output / "manifest.json")
            manifest["sources"]["old"]["extraction"]["sha256"] = hashlib.sha256((output / "extraction/old.json").read_bytes()).hexdigest()
            write_json(output / "manifest.json", manifest)
            with self.assertRaisesRegex(ContractError, "reconstruct"):
                verify_bundle(output)

    def test_versions_uses_the_advertised_tabs(self):
        result = list_versions(parliament=44, session=1, bill_number="C-234", client=FixtureClient())
        self.assertEqual([v["id"] for v in result["versions"]],
                         ["first-reading", "second-reading", "third-reading"])

    def test_tampered_retained_files_fail(self):
        for filename in ("sources/old.html", "sources/new.xml", "text/old.txt", "extraction/new.json", "pair.json"):
            with self.subTest(filename=filename), tempfile.TemporaryDirectory() as temp:
                output = Path(temp) / "bill"
                create_bundle(output)
                path = output / filename
                raw = path.read_bytes()
                if filename == "pair.json":
                    pair = read_json(path)
                    pair["new"]["text"] += "Invented addition."
                    write_json(path, pair)
                else:
                    path.write_bytes(raw + b" ")
                with self.assertRaises(ValueError):
                    verify_bundle(output)

    def test_rehashed_text_and_pair_cannot_replace_xml_reconstruction(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "bill"
            create_bundle(output)
            pair, manifest = read_json(output / "pair.json"), read_json(output / "manifest.json")
            pair["old"]["text"] += "Invented sentence."
            raw = pair["old"]["text"].encode()
            (output / "text/old.txt").write_bytes(raw)
            manifest["sources"]["old"]["text"].update(sha256=hashlib.sha256(raw).hexdigest(),
                                                       unicode_codepoints=len(pair["old"]["text"]))
            manifest["pair_sha256"] = canonical_hash(pair)
            write_json(output / "pair.json", pair)
            write_json(output / "manifest.json", manifest)
            with self.assertRaisesRegex(ContractError, "reconstruct"):
                verify_bundle(output)

    def test_offline_verifier_repeats_publication_tab_gate(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "bill"
            create_bundle(output)
            path = output / "sources/old.html"
            raw = path.read_bytes()
            changed = re.sub(rb'<a [^>]*href="/documentviewer/en/44-1/bill/C-234/third-reading"[^>]*>Third Reading</a>', b"", raw)
            self.assertNotEqual(raw, changed)
            path.write_bytes(changed)
            manifest = read_json(output / "manifest.json")
            manifest["sources"]["old"]["html"].update(bytes=len(changed), sha256=hashlib.sha256(changed).hexdigest())
            # Rebind the new discovery record as well: even an internally
            # rehashed source must not bypass the independent pair/tab gate.
            manifest["sources"]["old"]["discovery"] = discover_document(
                changed, manifest["sources"]["old"]["html"]["url"], discovery_profile="1.2")
            write_json(output / "manifest.json", manifest)
            with self.assertRaisesRegex(ContractError, "advertise"):
                verify_bundle(output)

    def test_no_existing_output_or_unsupported_request_is_fetched(self):
        with tempfile.TemporaryDirectory() as temp:
            client = FixtureClient()
            for changes in ({"out": Path(temp)}, {"language": "fr"},
                            {"old_version": "third-reading"}, {"bill_number": "S-13"}):
                with self.subTest(changes=changes), self.assertRaises(ValueError):
                    options = {"out": Path(temp) / "new", **changes}
                    create_bundle(options.pop("out"), client=client, **options)
            self.assertEqual(client.calls, [])

    def test_reversed_dates_leave_no_bundle(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "bill"
            with self.assertRaisesRegex(ContractError, "date"):
                create_bundle(output, old_version="third-reading", new_version="first-reading")
            self.assertFalse(output.exists())

    def test_manifest_paths_and_types_are_untrusted(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "bill"
            create_bundle(output)
            original = read_json(output / "manifest.json")
            mutations = [
                lambda m: m["sources"]["old"]["html"].update(file="../../outside.html"),
                lambda m: m["identity"].update(language=[]),
                lambda m: m["identity"].update(parliament=True),
                lambda m: m.update(created_at_utc="2026-12-02T00:00:00+04:00"),
                lambda m: m["sources"]["old"]["xml"].update(content_type="text/plain"),
            ]
            for mutate in mutations:
                manifest = copy.deepcopy(original)
                mutate(manifest)
                write_json(output / "manifest.json", manifest)
                code, _, stderr = self.cli(["verify-bundle", str(output)])
                self.assertEqual(code, 2, stderr)
                self.assertNotIn("Traceback", stderr)

    def test_source_symlink_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "bill"
            create_bundle(output)
            source = output / "text/old.txt"
            outside = Path(temp) / "outside.txt"
            outside.write_bytes(source.read_bytes())
            source.unlink()
            source.symlink_to(outside)
            with self.assertRaisesRegex(ContractError, "symbolic"):
                verify_bundle(output)

    @unittest.skipUnless(hasattr(os, "mkfifo"), "Platform has no filesystem FIFO")
    def test_named_pipe_is_rejected_without_blocking(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "bill"
            create_bundle(output)
            manifest = output / "manifest.json"
            manifest.unlink()
            os.mkfifo(manifest)
            env = dict(os.environ, PYTHONPATH=str(ROOT / "src"))
            result = subprocess.run([sys.executable, "-m", "government_watch", "verify-bundle", str(output)],
                                    capture_output=True, text=True, timeout=3, env=env)
            self.assertEqual(result.returncode, 2)
            self.assertIn("regular files", result.stderr)

    def test_bundle_cli_wiring_and_collision_protection(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "bill"
            create_bundle(output)
            original_manifest = (output / "manifest.json").read_bytes()
            for args in (["prepare", str(output), "--out", str(output)],
                         ["analyze", str(output), "--model", "unused", "--out", str(output)],
                         ["diff", str(output), "--out", str(output / "manifest.json")]):
                code, _, stderr = self.cli(args)
                self.assertEqual(code, 2, stderr)
                self.assertIn("overwrite", stderr)
                self.assertEqual((output / "manifest.json").read_bytes(), original_manifest)
            code, _, stderr = self.cli(["prepare", str(output), "--out", str(output / "prepared")])
            self.assertEqual(code, 0, stderr)
            prepared = read_json(output / "prepared/manifest.json")
            self.assertIn("source_acquisition", prepared)
            pair = read_json(output / "pair.json")
            candidates, audits = Path(temp) / "candidates.json", Path(temp) / "audits.json"
            write_json(candidates, {"findings": [], "coverage_complete": True, "candidate_limit_reached": False})
            write_json(audits, {"schema_version": "1.0", "pair_sha256": canonical_hash(pair),
                                "finding_sha256": {}, "reviews": {}})
            report_dir = output / "review"
            code, _, stderr = self.cli(["verify", str(output), "--candidates", str(candidates),
                                        "--audits", str(audits), "--out", str(report_dir)])
            self.assertEqual(code, 0, stderr)
            report = read_json(report_dir / "report.json")
            self.assertIn("source_acquisition", report["provenance"])
            self.assertIn("retained Parliament HTML and XML", (report_dir / "report.html").read_text())
            verify_bundle(output)


if __name__ == "__main__":
    unittest.main()
