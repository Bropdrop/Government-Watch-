"""Attack the new benchmark's revision and committed-freeze claims using real Git."""

from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import benchmark_extraction_v13 as runner
from government_watch.parliament_http import FetchResult


class ExecutionFreezeV13Tests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.corpus = self.root / "benchmarks/extraction-1.3-2026-12-02"
        self.corpus.mkdir(parents=True)
        self.source_selection = runner.selection()
        self.selection_raw = (runner.CORPUS / "selection.json").read_bytes()
        (self.corpus / "selection.json").write_bytes(self.selection_raw)
        self.env = os.environ.copy()
        self.env.update(GIT_AUTHOR_NAME="Benchmark test", GIT_COMMITTER_NAME="Benchmark test",
                        GIT_AUTHOR_EMAIL="test@example.invalid", GIT_COMMITTER_EMAIL="test@example.invalid")
        self.git("init", "-q")
        self.git("add", ".")
        self.git("commit", "-qm", "select cases")
        self.selection_commit = self.git("rev-parse", "HEAD").strip()
        (self.root / "protected.py").write_bytes(b"verified code\n")
        self.git("add", "protected.py")
        self.git("commit", "-qm", "freeze code")
        self.execution_commit = self.git("rev-parse", "HEAD").strip()
        self.freeze = {
            "baseline_commit": self.source_selection["baseline_commit"],
            "selection_commit": self.selection_commit,
            "execution_commit": self.execution_commit,
            "selection_sha256": hashlib.sha256(self.selection_raw).hexdigest(),
            "frozen_at_utc": datetime.now(timezone.utc).isoformat(),
            "code_sha256": self.code_hashes(),
        }
        self.save()
        for name, value in (("ROOT", self.root), ("CORPUS", self.corpus), ("code_hashes", self.code_hashes)):
            patcher = patch.object(runner, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        runner.revision_hashes.cache_clear()
        self.addCleanup(runner.revision_hashes.cache_clear)

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, env=self.env,
                                       stderr=subprocess.PIPE, text=True, timeout=10)

    def code_hashes(self):
        return {"protected.py": hashlib.sha256((self.root / "protected.py").read_bytes()).hexdigest()}

    def save(self):
        (self.corpus / "execution.json").write_text(json.dumps(self.freeze), encoding="utf-8")

    def commit_freeze(self):
        self.git("add", ".")
        self.git("commit", "-qm", "commit freeze record")
        return self.git("rev-parse", "HEAD").strip()

    def test_real_revision_and_committed_record_pass(self):
        self.assertTrue(runner.execution(required=True)["frozen"])
        commit = self.commit_freeze()
        self.assertEqual(runner.committed_freeze()["commit"], commit)

    def test_fabricated_revision_is_rejected(self):
        self.freeze["execution_commit"] = "0" * 40
        self.save()
        with self.assertRaisesRegex(RuntimeError, "local Git history"):
            runner.execution(required=True)

    def test_real_but_wrong_revision_is_rejected(self):
        self.freeze["execution_commit"] = self.selection_commit
        self.save()
        with self.assertRaisesRegex(RuntimeError, "local Git history"):
            runner.execution(required=True)

    def test_changing_code_and_its_declared_hash_cannot_forge_revision(self):
        (self.root / "protected.py").write_bytes(b"replacement code\n")
        self.freeze["code_sha256"] = self.code_hashes()
        self.save()
        with self.assertRaisesRegex(RuntimeError, "claimed execution revision"):
            runner.execution(required=True)

    def test_uncommitted_freeze_is_not_an_evaluation_checkpoint(self):
        with self.assertRaisesRegex(RuntimeError, "committed before retrieval"):
            runner.committed_freeze()

    def test_modified_record_cannot_reuse_checkpoint(self):
        self.commit_freeze()
        self.freeze["extra_uncommitted_claim"] = True
        self.save()
        with self.assertRaisesRegex(RuntimeError, "changed after its committed checkpoint"):
            runner.committed_freeze()

    def test_freeze_cannot_predate_code_commit(self):
        self.freeze["frozen_at_utc"] = "2000-01-01T00:00:00+00:00"
        self.save()
        with self.assertRaisesRegex(RuntimeError, "predates its execution revision"):
            runner.execution(required=True)

    def test_execution_cannot_predate_recorded_source_retrieval(self):
        observed = datetime.now(timezone.utc)
        source = FetchResult("https://www.parl.ca/", b"x", "text/html",
                             (observed + timedelta(seconds=1)).isoformat(), "unused", 200)
        with patch.object(runner, "load_sources", return_value=({"status": "incomplete"}, {("html", "url"): source})):
            with self.assertRaisesRegex(RuntimeError, "execution predates source retrieval"):
                runner.execute_case({"split": "post_freeze_evaluation"}, self.root / "new-result",
                                    declaration={}, recorded_at_utc=observed.isoformat())
        self.assertFalse((self.root / "new-result").exists())

    def test_inherited_git_routing_cannot_redirect_revision_checks(self):
        bad = str(self.root / "not-a-repository")
        settings = {"GIT_DIR": bad, "GIT_WORK_TREE": bad, "GIT_COMMON_DIR": bad,
                    "GIT_INDEX_FILE": bad, "GIT_OBJECT_DIRECTORY": bad,
                    "GIT_ALTERNATE_OBJECT_DIRECTORIES": bad, "GIT_NAMESPACE": "unrelated",
                    "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "core.worktree",
                    "GIT_CONFIG_VALUE_0": bad, "GIT_NO_REPLACE_OBJECTS": "0"}
        with patch.dict(os.environ, settings):
            self.assertTrue(runner.execution(required=True)["frozen"])

    def test_git_reads_explicitly_disable_replacement_views(self):
        original = subprocess.run
        calls = []

        def capture(command, **kwargs):
            calls.append((command, kwargs["env"]))
            return original(command, **kwargs)

        with patch.object(runner.subprocess, "run", side_effect=capture):
            self.assertTrue(runner.execution(required=True)["frozen"])
        self.assertTrue(calls)
        for command, environment in calls:
            self.assertIn("--no-replace-objects", command)
            self.assertEqual(environment["GIT_NO_REPLACE_OBJECTS"], "1")
            self.assertNotIn("GIT_DIR", environment)


if __name__ == "__main__":
    unittest.main()
