#!/usr/bin/env python3
"""Check every earlier corpus unchanged and replay profile 1.2 at its old revision.

Later defaults and annotation context cannot be substituted for the implementation
that produced a previous result. A bounded export of the merged baseline runs in
a temporary checkout with private Git refs/config and read-only access to local
objects. It has no remotes and makes no fetch or model requests. Current code is
then separately required to reconstruct all thirteen historical extraction bundles.
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import stat
import subprocess
import sys
import tarfile
import tempfile
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
REVISION = "e9c19efec10aff0d03888ab35b5dc976cc0ee1f6"
IMMUTABLE = (
    "benchmarks/pilot-2026-12-02",
    "benchmarks/extraction-2026-12-02",
    "benchmarks/extraction-1.2-2026-12-02",
    "scripts/benchmark_extraction.py",
    "scripts/verify_extraction_benchmark.py",
    "scripts/fetch_extraction_sources.py",
    "scripts/benchmark_extraction_v12.py",
    "scripts/verify_extraction_v12.py",
    "scripts/fetch_extraction_v12_sources.py",
    "scripts/verify_historical_extraction.py",
)
MAX_ARCHIVE_BYTES = 64_000_000
MAX_FILE_BYTES = 8_000_000
MAX_FILES = 3000


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def environment() -> dict[str, str]:
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1",
               GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
    return env


def git(*args: str, cwd: Path = ROOT) -> bytes:
    result = subprocess.run(
        ["git", "--no-replace-objects", "-c", "core.fsmonitor=false", *args],
        cwd=cwd, env=environment(), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        timeout=60)
    require(result.returncode == 0,
            "Preserved replay requires complete local Git history and valid local revisions")
    return result.stdout


def immutable(name: str) -> bool:
    return any(name == prefix or name.startswith(prefix + "/") for prefix in IMMUTABLE)


def exported_files() -> dict[str, bytes]:
    raw = git("archive", "--format=tar", REVISION)
    require(len(raw) <= MAX_ARCHIVE_BYTES, "Preserved archive exceeds the verification bound")
    files: dict[str, bytes] = {}
    size = 0
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as archive:
        for member in archive:
            path = PurePosixPath(member.name)
            require(not path.is_absolute() and ".." not in path.parts
                    and "\\" not in member.name and ".git" not in path.parts
                    and str(path) == member.name.rstrip("/"), "Unsafe preserved archive path")
            if member.isdir():
                continue
            require(member.isfile() and not member.issym() and not member.islnk(),
                    "Preserved archive contains a nonregular file")
            require(0 <= member.size <= MAX_FILE_BYTES and len(files) < MAX_FILES
                    and member.name not in files, "Preserved archive file bound exceeded")
            source = archive.extractfile(member)
            require(source is not None, "Preserved archive file is missing")
            content = source.read(MAX_FILE_BYTES + 1)
            require(len(content) == member.size, "Preserved archive size changed")
            size += len(content)
            require(size <= MAX_ARCHIVE_BYTES, "Preserved archive expands beyond its bound")
            files[member.name] = content
    return files


def check_unchanged(files: dict[str, bytes]) -> int:
    expected = {name: content for name, content in files.items() if immutable(name)}
    listed = git("ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", *IMMUTABLE)
    actual = set(listed.decode("utf-8").rstrip("\0").split("\0"))
    require(actual == set(expected), "Previous corpus or frozen runner inventory changed")
    for name, content in expected.items():
        path = ROOT / name
        require(stat.S_ISREG(path.lstat().st_mode) and path.stat().st_size == len(content),
                "Previous records must remain bounded regular files")
        require(hashlib.sha256(path.read_bytes()).digest() == hashlib.sha256(content).digest(),
                "Previous source, result or frozen runner bytes changed")
    return len(expected)


def replay_pinned(files: dict[str, bytes]) -> None:
    objects = git("rev-parse", "--path-format=absolute", "--git-path", "objects").decode().strip()
    require(Path(objects).is_dir() and "\n" not in objects and "\r" not in objects,
            "Local Git object directory is unavailable")
    with tempfile.TemporaryDirectory(prefix="government-watch-frozen-1-2-") as temporary:
        checkout = Path(temporary)
        for name, content in files.items():
            target = checkout / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
        git("-c", "init.defaultBranch=replay", "init", "--quiet", "--template=", str(checkout))
        # Git object reuse does not borrow refs, replace views, hooks or config.
        # The current repository is never checked out or modified by this replay.
        (checkout / ".git/objects/info/alternates").write_text(objects + "\n", encoding="utf-8")
        git("update-ref", "refs/heads/replay", REVISION, cwd=checkout)
        env = environment()
        env.update(PYTHONPATH=str(checkout / "src"), PYTHONDONTWRITEBYTECODE="1")
        bootstrap = (
            "import runpy,sys,socket; "
            "deny=lambda *a,**k: (_ for _ in ()).throw(RuntimeError('Network forbidden in preserved replay')); "
            "socket.socket.connect=deny; socket.socket.connect_ex=deny; "
            "socket.create_connection=deny; socket.getaddrinfo=deny; "
            "sys.path.insert(0,'scripts'); target=sys.argv[1]; sys.argv=[target]; "
            "runpy.run_path(target,run_name='__main__')"
        )
        for script in (
            "scripts/verify_extraction_v12.py",
            "benchmarks/extraction-1.2-2026-12-02/security_review/reproduce_v12_security.py",
        ):
            result = subprocess.run([sys.executable, "-B", "-c", bootstrap, script],
                                    cwd=checkout, env=env, timeout=60)
            require(result.returncode == 0, "Pinned profile 1.2 benchmark or security replay failed")


def current_legacy_reconstruction() -> int:
    from government_watch.acquisition import verify_bundle
    count = 0
    with contextlib.ExitStack() as stack:
        for target in ("socket.socket.connect", "socket.socket.connect_ex",
                       "socket.create_connection", "socket.getaddrinfo"):
            stack.enter_context(patch(target, side_effect=RuntimeError("Network forbidden in legacy replay")))
        for corpus in ("extraction-2026-12-02", "extraction-1.2-2026-12-02"):
            for path in sorted((ROOT / "benchmarks" / corpus / "results").glob("*/outcome.json")):
                outcome = json.loads(path.read_bytes())
                for profile, record in outcome["profiles"].items():
                    if record["status"] == "available":
                        checked = verify_bundle(path.parent / record["bundle"]["directory"])
                        require({checked["manifest"]["sources"][side]["extraction_metadata"]["version"]
                                 for side in ("old", "new")} == {profile}, "Historical bundle profile changed")
                        count += 1
    require(count == 13, "All thirteen earlier extraction bundles must reconstruct with current code")
    return count


def main() -> None:
    files = exported_files()
    immutable_count = check_unchanged(files)
    replay_pinned(files)
    legacy_count = current_legacy_reconstruction()
    print(json.dumps({"historical_revision": REVISION,
                      "immutable_files_checked": immutable_count,
                      "profile_1_2_replayed_at_preserved_revision": True,
                      "profile_1_2_security_replayed_at_preserved_revision": True,
                      "historical_bundles_reconstructed_with_current_code": legacy_count,
                      "network_calls": 0, "model_api_calls": 0}, sort_keys=True))


if __name__ == "__main__":
    main()
