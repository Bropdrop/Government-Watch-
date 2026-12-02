import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from government_watch.cli import main
from government_watch.contracts import canonical_hash, read_json


ROOT = Path(__file__).resolve().parents[1]


class CliTests(unittest.TestCase):
    def call(self, arguments):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(arguments)
        return code, out.getvalue(), err.getvalue()

    def test_evaluation_template_stays_unscored_and_preserves_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            code, _, stderr = self.call(["demo", "--out", str(folder / "demo")])
            self.assertEqual(code, 0, stderr)
            report_path = folder / "demo/report.json"
            original = report_path.read_bytes()
            code, _, stderr = self.call(["evaluation-template", str(report_path), "--out", str(report_path)])
            self.assertEqual(code, 2)
            self.assertIn("overwrite", stderr)
            self.assertEqual(report_path.read_bytes(), original)
            annotation = folder / "annotations.json"
            code, _, stderr = self.call(["evaluation-template", str(report_path), "--out", str(annotation)])
            self.assertEqual(code, 0, stderr)
            code, _, stderr = self.call(["evaluate", str(report_path), "--annotations", str(annotation),
                                        "--out", str(folder / "evaluation")])
            self.assertEqual(code, 2, stderr)
            result = read_json(folder / "evaluation/evaluation.json")
            self.assertEqual(result["status"], "unscored")
            self.assertIsNone(result["metrics"]["finding_precision"]["value"])
            self.assertIsNone(result["metrics"]["expected_change_recall"]["value"])

    def test_file_output_cannot_overwrite_supplied_pair(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "pair.json"
            raw = (ROOT / "examples/synthetic/pair.json").read_bytes()
            path.write_bytes(raw)
            for args in (["diff", str(path), "--out", str(path)],
                         ["prepare", str(path), "--out", tmp]):
                code, _, stderr = self.call(args)
                self.assertEqual(code, 2, stderr)
                self.assertIn("overwrite", stderr)
                self.assertEqual(path.read_bytes(), raw)

    def test_demo_generates_bound_report_and_replay_transcript(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, stdout, stderr = self.call(["demo", "--out", tmp])
            self.assertEqual(code, 0, stderr)
            report = read_json(Path(tmp) / "report.json")
            manifest = read_json(Path(tmp) / "manifest.json")
            self.assertEqual(report["review_mode"], "fixture_replay")
            self.assertEqual(report["counts"]["approved"], 4)
            self.assertEqual(report["counts"]["rejected"], 1)
            self.assertEqual(manifest["report_sha256"], canonical_hash(report))
            self.assertEqual(len(report["analyst_response"]["findings"]), 5)
            self.assertTrue((Path(tmp) / "candidates.json").is_file())
            self.assertTrue((Path(tmp) / "audits.json").is_file())
            # The exported transcript can be replayed, but becomes supplied review.
            code, _, stderr = self.call([
                "verify", str(Path(tmp) / "pair.json"), "--candidates", str(Path(tmp) / "candidates.json"),
                "--audits", str(Path(tmp) / "audits.json"), "--out", str(Path(tmp) / "replay")])
            self.assertEqual(code, 0, stderr)
            replay = read_json(Path(tmp) / "replay/report.json")
            self.assertEqual(replay["review_mode"], "supplied_review")
            self.assertEqual(replay["findings"], report["findings"])

    def test_malformed_audit_file_exits_cleanly(self):
        with tempfile.TemporaryDirectory() as tmp:
            for invalid in (None, 42, ["schema_version", "pair_sha256", "finding_sha256", "reviews"]):
                path = Path(tmp) / "invalid.json"
                path.write_text(json.dumps(invalid), encoding="utf-8")
                code, _, stderr = self.call([
                    "verify", str(ROOT / "examples/synthetic/pair.json"),
                    "--candidates", str(ROOT / "examples/synthetic/candidates.json"),
                    "--audits", str(path), "--out", str(Path(tmp) / "out")])
                self.assertEqual(code, 2)
                self.assertIn("must be a JSON object", stderr)
                self.assertNotIn("Traceback", stderr)

    def test_duplicate_keys_cannot_inject_error_logs(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "malicious.json"
            key = json.dumps("untrusted secret\nFORGED LOG\x1b[31m")
            path.write_text("{" + key + ":1," + key + ":2}", encoding="utf-8")
            code, _, stderr = self.call(["validate", str(path)])
            self.assertEqual(code, 2)
            self.assertIn("Duplicate JSON object key", stderr)
            for fragment in ("secret", "FORGED", "\x1b"):
                self.assertNotIn(fragment, stderr)

    def test_prepare_matches_prompt_input_contract_without_analysis(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, _, stderr = self.call([
                "prepare", str(ROOT / "examples/synthetic/pair.json"), "--out", tmp])
            self.assertEqual(code, 0, stderr)
            request = read_json(Path(tmp) / "analyst_request.json")
            self.assertEqual(set(request["input"]), {"pair", "candidate_limit"})
            self.assertFalse(read_json(Path(tmp) / "manifest.json")["analysis_performed"])

    def test_missing_key_does_not_create_success_report(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp, patch.dict("os.environ", {}, clear=True):
            code, _, stderr = self.call([
                "analyze", str(ROOT / "examples/synthetic/pair.json"), "--model", "explicit-model", "--out", tmp])
            self.assertEqual(code, 2)
            self.assertIn("OPENAI_API_KEY is not set", stderr)
            self.assertFalse((Path(tmp) / "report.json").exists())


if __name__ == "__main__":
    unittest.main()
