#!/usr/bin/env python3
"""Verify the preserved 1.1 benchmark at its exact historical code revision.

Later production changes must not be presented as the code that generated a
frozen earlier result. Export the pinned local Git revision into a temporary
directory, first check that the current historical records and runners remain
byte-identical, then execute that revision's offline verifier. No fetch, checkout,
worktree mutation or network request is performed by this wrapper.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import contextlib
from pathlib import Path, PurePosixPath
import stat
import subprocess
import sys
import tarfile
import tempfile
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
REVISION = "5032e903fd66d58a5a7a16f9adbd60eb4097488f"
IMMUTABLE = (
    "benchmarks/extraction-2026-12-02",
    "scripts/benchmark_extraction.py",
    "scripts/verify_extraction_benchmark.py",
    "scripts/fetch_extraction_sources.py",
)
EXPORT_PATHS = IMMUTABLE + (
    "src/government_watch", "pyproject.toml", "benchmarks/pilot-2026-12-02",
)
MAX_ARCHIVE_BYTES = 64_000_000
MAX_FILE_BYTES = 8_000_000
MAX_FILES = 2000


def require(value: bool, message: str) -> None:
    if not value:
        raise RuntimeError(message)


def immutable_path(name: str) -> bool:
    return any(name == prefix or name.startswith(prefix + "/") for prefix in IMMUTABLE)


def git(*args: str) -> bytes:
    require((ROOT / ".git").exists(), "Historical verification requires this project's local Git metadata")
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1", GIT_CONFIG_NOSYSTEM="1",
               GIT_CONFIG_GLOBAL=os.devnull, GIT_CEILING_DIRECTORIES=str(ROOT.parent))
    result = subprocess.run(["git", "--no-replace-objects", "--work-tree=" + str(ROOT),
                             "-c", "core.fsmonitor=false", *args], cwd=ROOT, env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
    require(result.returncode == 0,
            "Historical verification requires local Git history containing the pinned revision; use a complete clone.")
    return result.stdout


def exported_files() -> dict[str, bytes]:
    archive = git("archive", "--format=tar", REVISION, *EXPORT_PATHS)
    require(len(archive) <= MAX_ARCHIVE_BYTES, "Historical archive exceeds the verification bound")
    files = {}
    total = 0
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:") as stream:
        for member in stream:
            path = PurePosixPath(member.name)
            require(not path.is_absolute() and ".." not in path.parts
                    and "\\" not in member.name and str(path) == member.name.rstrip("/"),
                    "Unsafe historical archive path")
            if member.isdir():
                continue
            require(member.isfile() and not member.issym() and not member.islnk(),
                    "Historical export contains a nonregular file")
            require(0 <= member.size <= MAX_FILE_BYTES and member.name not in files
                    and len(files) < MAX_FILES, "Historical archive file bound exceeded")
            raw = stream.extractfile(member).read(MAX_FILE_BYTES + 1)
            require(len(raw) == member.size, "Historical archive file size changed")
            total += len(raw)
            require(total <= MAX_ARCHIVE_BYTES, "Historical archive expands beyond its bound")
            files[member.name] = raw
    return files


def verify_current_records(files: dict[str, bytes]) -> int:
    expected = {name: raw for name, raw in files.items() if immutable_path(name)}
    actual = set(git("ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", *IMMUTABLE)
                 .decode("utf-8").rstrip("\x00").split("\x00"))
    require(actual == set(expected), "Historical benchmark or runner file inventory changed")
    for name, raw in expected.items():
        path = ROOT / name
        require(stat.S_ISREG(path.lstat().st_mode) and path.stat().st_size == len(raw),
                "Historical benchmark must retain bounded regular files")
        require(hashlib.sha256(path.read_bytes()).digest() == hashlib.sha256(raw).digest(),
                "Historical benchmark or frozen runner bytes changed")
    return len(expected)


def main() -> None:
    files = exported_files()
    checked = verify_current_records(files)
    with tempfile.TemporaryDirectory(prefix="government-watch-frozen-1-1-") as tmp:
        checkout = Path(tmp)
        for name, raw in files.items():
            target = checkout / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
        env = os.environ.copy()
        env["PYTHONPATH"] = str(checkout / "src")
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        result = subprocess.run([sys.executable, "scripts/verify_extraction_benchmark.py"],
                                cwd=checkout, env=env, timeout=60)
        require(result.returncode == 0, "Pinned historical extraction replay failed")
    from government_watch.acquisition import verify_bundle
    legacy_bundles = 0
    with contextlib.ExitStack() as stack:
        for target in ("socket.socket.connect", "socket.socket.connect_ex", "socket.create_connection", "socket.getaddrinfo"):
            stack.enter_context(patch(target, side_effect=RuntimeError("Network forbidden during legacy reconstruction")))
        for outcome_path in sorted((ROOT / IMMUTABLE[0] / "results").glob("*/outcome.json")):
            outcome = json.loads(outcome_path.read_bytes())
            for profile, record in outcome["profiles"].items():
                if record["status"] == "available":
                    bundle = outcome_path.parent / record["bundle"]["directory"]
                    result = verify_bundle(bundle)
                    require({result["manifest"]["sources"][side]["extraction_metadata"]["version"]
                             for side in ("old", "new")} == {profile}, "Legacy bundle profile changed")
                    legacy_bundles += 1
    require(legacy_bundles == 5, "All five retained profile 1.1 bundles must reconstruct under current code")
    print(json.dumps({"historical_revision": REVISION,
                      "current_immutable_files_checked": checked,
                      "historical_execution_replayed": True,
                      "legacy_bundles_reconstructed_with_current_code": legacy_bundles,
                      "network_fetches": 0, "model_api_calls": 0}))


if __name__ == "__main__":
    main()
