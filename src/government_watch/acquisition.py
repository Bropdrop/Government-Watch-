"""Reproducible acquisition bundles for supported official Parliament publications."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import stat
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import __version__
from .contracts import ContractError, canonical_hash, load_json_text, read_json, text_hash, validate_pair
from .parliament_http import OfficialClient, _publication_title_key, build_document_url, discover_document
from .parliament_xml import EXTRACTION_VERSION, SUPPORTED_EXTRACTION_VERSIONS, parse_bill_xml


MAX_SOURCE_BYTES = 8_000_000
BUNDLE_LIMITATIONS = [
    "Offline reconstruction checks saved bytes, metadata and extraction consistency; "
    "it does not authenticate a publisher signature or the recorded retrieval time.",
    "Publication stages describe these documents, not current law or commencement.",
    "The extractor supports a bounded, documented XML vocabulary and rejects unsupported structures.",
    "No semantic analysis, independent review or model accuracy measurement occurs during acquisition.",
]


def _json_bytes(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")


def _keys(value: Any, expected: set[str], label: str) -> None:
    if not isinstance(value, dict) or set(value) != expected:
        raise ContractError(f"Invalid {label} structure")


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _normalized(value: str) -> str:
    return " ".join(value.split()).casefold()


def _cited_short_title(parsed: dict[str, Any]) -> str | None:
    """Read only the observed top-level short-title clause, not an amendment.

    Some official page titles use the cited short title even when XML's
    Identification/ShortTitle is empty. A general text search could accidentally
    match the title of a different Act inside quoted amendment text. Require the
    first body heading and first direct section's exact source paths instead.
    """
    segments = [segment for segment in parsed["segments"] if not segment.get("generated", False)]
    base = "/Bill/Body[1]"
    section = base + "/Section[1]"

    def unique(path: str, kind: str) -> tuple[int, str] | None:
        matches = [(index, segment["text"]) for index, segment in enumerate(segments)
                   if segment["path"] == path and segment["kind"] == kind]
        return matches[0] if len(matches) == 1 else None

    heading = unique(base + "/Heading[1]/TitleText[1]", "heading")
    marginal = unique(section + "/MarginalNote[1]", "marginal_note")
    label = unique(section + "/Label[1]", "label")
    direct = [segment for segment in segments
              if re.fullmatch(re.escape(section) + r"/Text\[[0-9]+\]", segment["path"])]
    if (heading is None or marginal is None or label is None or len(direct) != 1
            or heading[0] >= marginal[0] or marginal[0] >= label[0]
            or " ".join(heading[1].split()) != "Short Title"
            or " ".join(marginal[1].split()) != "Short title"
            or label[1] != "1" or direct[0]["kind"] != "text"):
        return None
    text = " ".join(direct[0]["text"].split())
    match = re.fullmatch(r"This Act may be cited as the (.{1,1000} Act)\.", text)
    return match[1] if match is not None else None


def _crosscheck(discovery: dict[str, Any], parsed: dict[str, Any], identity: dict[str, Any]) -> None:
    document = parsed["document"]
    if any(discovery[key] != identity[key] or document[key] != identity[key]
           for key in ("parliament", "session", "bill_number", "language")):
        raise ContractError("Official HTML and XML bill identities disagree")
    if discovery["published_at"] != document["published_at"]:
        raise ContractError("Official HTML and XML publication dates disagree")
    if _normalized(discovery["version_label"]) != _normalized(document["version_label"]):
        raise ContractError("Official HTML and XML publication stages disagree")
    page_title = " ".join(discovery["title"].split())
    extraction = parsed["extraction"]
    if extraction["version"] in {"1.2", "1.3"}:
        if (discovery.get("discovery_profile") != "1.2"
                or not isinstance(discovery.get("publication_title"), str)
                or _publication_title_key(discovery["publication_title"]) != _publication_title_key(extraction["title"])):
            raise ContractError("Official HTML publication and XML bill titles disagree")
        evidence = discovery["publication_title_evidence"]
        chapter = extraction["chapter"]
        expected_label = (f"CHAPTER {chapter['number']}" if chapter is not None
                          else f"BILL {identity['bill_number']}")
        if evidence["publication_label"] != expected_label:
            raise ContractError("Official HTML publication and XML labels disagree")
        return
    if page_title != " ".join(extraction["title"].split()):
        # Profile 1.0 preserves its original long-title-only behavior. The 1.1
        # alternative is grounded in an explicitly cited top-level title, never
        # inferred from a URL, arbitrary matching sentence or unchecked metadata.
        cited = _cited_short_title(parsed) if extraction["version"] == "1.1" else None
        metadata_short = " ".join((extraction["short_title"] or "").split())
        if cited is None or page_title != cited or (metadata_short and metadata_short != cited):
            raise ContractError("Official HTML and XML bill titles disagree")


def _pair(identity: dict[str, Any], versions: dict[str, str], parsed: dict[str, Any]) -> dict[str, Any]:
    identifier = (f"ca-{identity['parliament']}-{identity['session']}-"
                  f"{identity['bill_number'].lower()}-{identity['language']}-"
                  f"{versions['old']}-to-{versions['new']}")
    profiles = {parsed[side]["extraction"]["version"] for side in ("old", "new")}
    if len(profiles) != 1:
        raise ContractError("Comparison publications must use the same extraction profile")
    description = (
        "Supported official XML publication: title, substantive introduction and complete "
        "legislative body; duplicate table of provisions and publication metadata are "
        "documented separately in the extraction record."
    )
    if profiles in ({"1.1"}, {"1.2"}, {"1.3"}):
        description += (
            " Canonical text includes explicitly labeled Government Watch XML structure markers "
            "for the rendered block tree, source-block roles and heading levels. These are parser-generated context, "
            "not legislative words; the remaining source-text segments preserve logical XML wording exactly."
        )
    if profiles == {"1.3"}:
        description += (
            " Separately typed generated annotations retain supported inline tags, parentage, "
            "exact source-block character spans and checked XML attributes."
        )
    pair = {
        "schema_version": "1.0", "comparison_id": identifier,
        "jurisdiction": "CA-federal", "comparison_type": "bill_versions", "origin": "supplied",
        "scope": {"kind": "full_bill", "description": description},
        "old": parsed["old"]["document"], "new": parsed["new"]["document"],
    }
    validate_pair(pair)
    return pair


def _record(result: Any, filename: str) -> dict[str, Any]:
    if result.sha256 != _sha(result.raw) or result.status != 200:
        raise ContractError("Invalid acquisition transport record")
    return {"file": filename, "url": result.url, "content_type": result.content_type,
            "retrieved_at_utc": result.retrieved_at_utc, "sha256": result.sha256,
            "status": result.status, "bytes": len(result.raw)}


def _summary(manifest: dict[str, Any]) -> dict[str, Any]:
    return {
        "method": "offline reconstruction of retained Parliament HTML and XML",
        "integrity": "source hashes, publication metadata and extracted pair verified",
        "manifest_sha256": canonical_hash(manifest),
        "publisher_signature_verified": False,
        "retrieval_records_authenticated": False,
        "sources": {side: {
            "document_url": manifest["sources"][side]["html"]["url"],
            "xml_url": manifest["sources"][side]["xml"]["url"],
            "recorded_retrieved_at_utc": manifest["sources"][side]["xml"]["retrieved_at_utc"],
            "xml_sha256": manifest["sources"][side]["xml"]["sha256"],
            "extraction": manifest["sources"][side]["extraction_metadata"],
        } for side in ("old", "new")},
        "limitations": list(BUNDLE_LIMITATIONS),
    }


def list_versions(*, parliament: int, session: int, bill_number: str,
                  language: str = "en", client: Any = None) -> dict[str, Any]:
    """Read publication tabs from the official first-reading page, without a model."""
    url = build_document_url(parliament, session, bill_number, language, "first-reading")
    result = (client or OfficialClient()).fetch(url, kind="html")
    discovery = discover_document(result.raw, url)
    return {"schema_version": "1.0", "parliament": parliament, "session": session,
            "bill_number": bill_number, "language": language, "source_url": url,
            "retrieved_at_utc": result.retrieved_at_utc, "source_sha256": result.sha256,
            "versions": discovery["versions"],
            "note": "Publication tabs are not a complete event history or a current-law determination."}


def acquire_pair(*, parliament: int, session: int, bill_number: str,
                 old_version: str, new_version: str, out: str | Path,
                 language: str = "en", client: Any = None,
                 extraction_version: str = EXTRACTION_VERSION) -> dict[str, Any]:
    """Fetch, bind and reconstruct two official sources before publishing a new bundle."""
    output = Path(out)
    if output.exists() or output.is_symlink():
        raise ContractError("Acquisition output must be a new directory")
    if not isinstance(extraction_version, str) or extraction_version not in SUPPORTED_EXTRACTION_VERSIONS:
        raise ContractError("Unsupported acquisition extraction profile version")
    if language != "en":
        raise ContractError("Official XML acquisition currently supports English only")
    if old_version == new_version:
        raise ContractError("Choose two distinct publication versions")
    identity = {"parliament": parliament, "session": session,
                "bill_number": bill_number, "language": language}
    versions = {"old": old_version, "new": new_version}
    urls = {side: build_document_url(parliament, session, bill_number, language, version)
            for side, version in versions.items()}
    if not bill_number.startswith("C-"):
        raise ContractError("Automatic XML acquisition currently supports House-origin C bills")
    transport = client or OfficialClient()
    parsed: dict[str, Any] = {}
    sources: dict[str, Any] = {}
    files: dict[str, bytes] = {}
    for side in ("old", "new"):
        html = transport.fetch(urls[side], kind="html")
        discovery = discover_document(html.raw, urls[side],
                                      discovery_profile="1.2" if extraction_version in {"1.2", "1.3"} else "1.0")
        if side == "old" and new_version not in {v["id"] for v in discovery["versions"]}:
            raise ContractError("Requested later publication is not advertised by the official page")
        xml = transport.fetch(discovery["xml_url"], kind="xml")
        parsed[side] = parse_bill_xml(
            xml.raw, **identity, source_url=discovery["xml_url"], expected_version=versions[side],
            extraction_version=extraction_version)
        _crosscheck(discovery, parsed[side], identity)
        text = parsed[side]["document"]["text"].encode("utf-8")
        extraction = _json_bytes({"extraction": parsed[side]["extraction"],
                                  "segments": parsed[side]["segments"]})
        paths = {"html": f"sources/{side}.html", "xml": f"sources/{side}.xml",
                 "text": f"text/{side}.txt", "extraction": f"extraction/{side}.json"}
        files.update({paths["html"]: html.raw, paths["xml"]: xml.raw,
                      paths["text"]: text, paths["extraction"]: extraction})
        sources[side] = {
            "requested_version": versions[side], "html": _record(html, paths["html"]),
            "xml": _record(xml, paths["xml"]),
            "text": {"file": paths["text"], "sha256": _sha(text),
                     "unicode_codepoints": len(parsed[side]["document"]["text"])},
            "extraction": {"file": paths["extraction"], "sha256": _sha(extraction)},
            "extraction_metadata": parsed[side]["extraction"],
        }
        if extraction_version in {"1.2", "1.3"}:
            sources[side]["discovery"] = discovery
    pair = _pair(identity, versions, parsed)
    manifest = {
        "schema_version": "1.0", "bundle_type": "parliament_bill_versions",
        "tool_version": __version__, "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "identity": identity, "pair_sha256": canonical_hash(pair), "sources": sources,
        "limitations": list(BUNDLE_LIMITATIONS),
    }
    files["pair.json"], files["manifest.json"] = _json_bytes(pair), _json_bytes(manifest)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".government-watch-acquire-", dir=output.parent) as tmp:
        stage = Path(tmp)
        for filename, raw in files.items():
            path = stage / filename
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        checked = verify_bundle(stage)
        # Exclusive directory creation prevents an existing output from being overwritten.
        output.mkdir(exist_ok=False)
        try:
            # The completion manifest is copied last. A partial bundle cannot verify.
            for filename in [p for p in files if p != "manifest.json"] + ["manifest.json"]:
                destination = output / filename
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(stage / filename, destination)
        except BaseException:
            shutil.rmtree(output)
            raise
    return checked


def _read_bound(directory: Path, relative: str, *, max_bytes: int = MAX_SOURCE_BYTES) -> bytes:
    path = directory / relative
    for candidate in (path, *path.parents):
        if candidate == directory:
            break
        if candidate.is_symlink():
            raise ContractError("Acquisition bundle files must not use symbolic links")
    if not path.resolve().is_relative_to(directory.resolve()):
        raise ContractError("Acquisition bundle path leaves its directory")
    if not stat.S_ISREG(path.stat(follow_symlinks=False).st_mode):
        raise ContractError("Acquisition bundle inputs must be regular files")
    descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    with os.fdopen(descriptor, "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ContractError("Acquisition bundle inputs must be regular files")
        raw = stream.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise ContractError("Acquisition bundle file exceeds its byte limit")
    return raw


def _verify_transport_record(record: Any, filename: str, raw: bytes, url: str) -> None:
    _keys(record, {"file", "url", "content_type", "retrieved_at_utc", "sha256", "status", "bytes"},
          "source transport record")
    if record["file"] != filename or record["url"] != url:
        raise ContractError("Acquisition source path or URL differs from its expected publication")
    if type(record["bytes"]) is not int or record["bytes"] != len(raw):
        raise ContractError("Acquisition source byte count differs")
    if record["sha256"] != _sha(raw) or type(record["status"]) is not int or record["status"] != 200:
        raise ContractError("Acquisition source hash or HTTP status differs")
    if not isinstance(record["content_type"], str) or len(record["content_type"]) > 200:
        raise ContractError("Invalid recorded content type")
    media_type = record["content_type"].split(";", 1)[0].strip().lower()
    allowed_types = {"text/html", "application/xhtml+xml"} if filename.endswith(".html") else {
        "application/xml", "text/xml"}
    if media_type not in allowed_types:
        raise ContractError("Recorded content type does not match the source format")
    _utc_timestamp(record["retrieved_at_utc"])


def _utc_timestamp(timestamp: Any) -> None:
    if not isinstance(timestamp, str) or len(timestamp) > 50:
        raise ContractError("Invalid recorded retrieval time")
    try:
        parsed_time = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        if parsed_time.utcoffset() is None or parsed_time.utcoffset().total_seconds() != 0:
            raise ValueError
    except ValueError as exc:
        raise ContractError("Recorded retrieval time must include UTC") from exc


def verify_bundle(directory: str | Path) -> dict[str, Any]:
    """Reconstruct a saved bundle offline; hashes are consistency checks, not signatures."""
    root = Path(directory)
    if not root.is_dir() or root.is_symlink():
        raise ContractError("Acquisition bundle must be an ordinary directory")
    # Parse the checked bytes, without a second open of a mutable file path.
    try:
        manifest = load_json_text(_read_bound(root, "manifest.json", max_bytes=4_000_000).decode("utf-8"))
        pair = load_json_text(_read_bound(root, "pair.json", max_bytes=4_000_000).decode("utf-8"))
    except UnicodeError as exc:
        raise ContractError("Acquisition JSON must be valid UTF-8") from exc
    _keys(manifest, {"schema_version", "bundle_type", "tool_version", "created_at_utc",
                     "identity", "pair_sha256", "sources", "limitations"}, "acquisition manifest")
    if manifest["schema_version"] != "1.0" or manifest["bundle_type"] != "parliament_bill_versions":
        raise ContractError("Unsupported acquisition manifest version or kind")
    if not isinstance(manifest["tool_version"], str) or not 1 <= len(manifest["tool_version"]) <= 50:
        raise ContractError("Invalid acquisition tool version")
    _utc_timestamp(manifest["created_at_utc"])
    if manifest["limitations"] != BUNDLE_LIMITATIONS:
        raise ContractError("Acquisition evidence boundaries differ from this format")
    identity = manifest["identity"]
    _keys(identity, {"parliament", "session", "bill_number", "language"}, "acquisition identity")
    _keys(manifest["sources"], {"old", "new"}, "acquisition sources")
    profiles = {}
    for side in ("old", "new"):
        source = manifest["sources"][side]
        metadata = source.get("extraction_metadata") if isinstance(source, dict) else None
        version = metadata.get("version") if isinstance(metadata, dict) else None
        if not isinstance(version, str) or version not in SUPPORTED_EXTRACTION_VERSIONS:
            raise ContractError("Unsupported retained extraction profile version")
        profiles[side] = version
    if profiles["old"] != profiles["new"]:
        raise ContractError("Comparison publications must use the same extraction profile")
    validate_pair(pair)
    if manifest["pair_sha256"] != canonical_hash(pair):
        raise ContractError("Acquisition pair hash differs from manifest")
    parsed: dict[str, Any] = {}
    versions: dict[str, str] = {}
    advertised: dict[str, set[str]] = {}
    for side in ("old", "new"):
        source = manifest["sources"][side]
        expected_keys = {"requested_version", "html", "xml", "text", "extraction", "extraction_metadata"}
        if profiles[side] in {"1.2", "1.3"}:
            expected_keys.add("discovery")
        _keys(source, expected_keys,
              "acquisition source")
        versions[side] = source["requested_version"]
        url = build_document_url(**identity, version=versions[side])
        html = _read_bound(root, f"sources/{side}.html")
        discovery = discover_document(html, url,
                                      discovery_profile="1.2" if profiles[side] in {"1.2", "1.3"} else "1.0")
        if profiles[side] in {"1.2", "1.3"} and canonical_hash(source["discovery"]) != canonical_hash(discovery):
            raise ContractError("Publication discovery record does not reconstruct from retained HTML")
        advertised[side] = {item["id"] for item in discovery["versions"]}
        _verify_transport_record(source["html"], f"sources/{side}.html", html, url)
        xml = _read_bound(root, f"sources/{side}.xml")
        _verify_transport_record(source["xml"], f"sources/{side}.xml", xml, discovery["xml_url"])
        # Reconstruct historical bundles with their explicit extraction profile.
        # Unknown/missing versions fail in the parser; no fallback can silently
        # reinterpret retained evidence using the current profile.
        parsed[side] = parse_bill_xml(
            xml, **identity, source_url=discovery["xml_url"], expected_version=versions[side],
            extraction_version=profiles[side])
        _crosscheck(discovery, parsed[side], identity)
        expected_text = parsed[side]["document"]["text"]
        _keys(source["text"], {"file", "sha256", "unicode_codepoints"}, "extracted-text record")
        if source["text"]["file"] != f"text/{side}.txt":
            raise ContractError("Invalid extracted-text path")
        text = _read_bound(root, f"text/{side}.txt", max_bytes=400_000)
        if (text != expected_text.encode("utf-8") or source["text"]["sha256"] != text_hash(expected_text)
                or source["text"]["unicode_codepoints"] != len(expected_text)):
            raise ContractError("Extracted text does not reconstruct from retained XML")
        _keys(source["extraction"], {"file", "sha256"}, "extraction record")
        if source["extraction"]["file"] != f"extraction/{side}.json":
            raise ContractError("Invalid extraction-record path")
        extraction = _read_bound(root, f"extraction/{side}.json", max_bytes=4_000_000)
        expected = {"extraction": parsed[side]["extraction"], "segments": parsed[side]["segments"]}
        if (source["extraction"]["sha256"] != _sha(extraction)
                or extraction != _json_bytes(expected)
                or source["extraction_metadata"] != parsed[side]["extraction"]):
            raise ContractError("Extraction record does not reconstruct from retained XML")
    if versions["old"] == versions["new"]:
        raise ContractError("Acquisition pair repeats the same publication slot")
    if versions["new"] not in advertised["old"]:
        raise ContractError("Retained earlier page does not advertise the requested later publication")
    if pair != _pair(identity, versions, parsed):
        raise ContractError("Supplied pair differs from reconstruction of official snapshots")
    return {"pair": pair, "manifest": manifest, "acquisition": _summary(manifest)}


def load_pair_input(path: str | Path) -> tuple[Any, dict[str, Any] | None]:
    candidate = Path(path)
    if candidate.is_dir():
        checked = verify_bundle(candidate)
        return checked["pair"], checked["acquisition"]
    return read_json(candidate), None
