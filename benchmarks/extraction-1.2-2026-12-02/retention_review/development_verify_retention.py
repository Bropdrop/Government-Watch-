#!/usr/bin/env python3
"""Independent, read-only retention checks for profile 1.2 development bundles.

The source-only inventory was sealed before output access. This checker imports
only its independent builder, never Government Watch production code or tests.
The original exploratory observation remains unchanged when final bundles are
checked: stable source, extraction, canonical-text and discovery hashes must
match, while each run's own manifest and outcome bindings are revalidated.
"""

from __future__ import annotations

import argparse
import contextlib
from datetime import datetime, timezone
import json
from pathlib import Path
import re
from unittest.mock import patch

from development_build_source_inventory import HERE, ROOT, TitleContextParser, build_cases, digest, read_regular


CORPUS = HERE.parent
INVENTORY_SHA256 = "c55853abefd65b3b3c762eb82ac7902e6a573e9d3febc4650e3cd706114410b6"
INVENTORY_COMMIT = "e7c76fe1df16b6fa858e7be8a1be580d24b1f689"
SOURCE_ROLES = {"LongTitle": "long_title", "TitleText": "heading", "MarginalNote": "marginal_note",
                "Label": "label", "Text": "text"}
METADATA_ROLES = {"BillNumber", "Parliament", "ShortTitle", "RunningHead", "BillHistory",
                  "BillSponsor", "BillRefNumber", "Chapter"}
TITLE_CONVENTION = "Whitespace collapse and U+2019 to ASCII apostrophe only; source strings retained."


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load(path):
    return json.loads(read_regular(path))


def canonical_hash(value):
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return digest(raw)


def ref(path):
    raw = read_regular(path)
    return {"file": path.relative_to(ROOT).as_posix(), "sha256": digest(raw), "bytes": len(raw)}


def below(path, ancestor):
    return path == ancestor or path.startswith(ancestor + "/")


def title_normalized(value):
    return " ".join(value.split()).replace("\u2019", "'")


def review_title(case, side, source, discovery, xml_nodes):
    by_xml = {node["path"]: node for node in xml_nodes}

    def xml_text(path):
        return "".join(slot["text"] if "text" in slot else xml_text(slot["child"])
                       for slot in by_xml[path]["content"])

    raw = read_regular(ROOT / source["html"]["file"])
    reader = TitleContextParser()
    reader.feed(raw.decode("utf-8-sig"))
    reader.close()
    require(not reader.nesting_observations and not reader.stack, "Unreviewed lexical HTML nesting")
    nodes = reader.nodes
    by_path = {node["path"]: node for node in nodes}

    def attrs(node):
        values = dict(node["attributes"])
        require(len(values) == len(node["attributes"]), "Duplicate HTML attributes require separate review")
        return values

    def logical(path, excluding=None):
        return "".join(slot["text"] if "text" in slot else
                       ("" if slot["child"] == excluding else logical(slot["child"], excluding))
                       for slot in by_path[path]["content"])

    def chain(path):
        output = []
        while path:
            output.append(by_path[path])
            path = by_path[path]["parent"]
        return list(reversed(output))

    expected_title = xml_text("/Bill/Identification[1]/LongTitle[1]")
    evidence = discovery["publication_title_evidence"]
    require(discovery["discovery_profile"] == "1.2", "Discovery profile differs")
    require(discovery["display_title"] == discovery["title"] == source["discovery"]["title"],
            "Display title was not preserved")
    for key, value in source["discovery"].items():
        require(discovery[key] == value, "Original source discovery field changed")
    require(evidence["comparison_convention"] == TITLE_CONVENTION, "Unreviewed title normalization")
    require(discovery["publication_title"] == evidence["title"], "Publication title differs within discovery")
    require(title_normalized(evidence["title"]) == title_normalized(expected_title), "Publication title does not match source XML")

    for key in ("publicationContent", "flow-content"):
        require(sum(attrs(node).get("id") == key for node in nodes) == 1, "Publication HTML scope is ambiguous")
    modern = {role: [node for node in nodes if attrs(node).get("ext:n") == selector]
              for role, selector in (("cover", "en-LongTitle-cover-mem"), ("body", "en-LongTitle-body"))}
    if any(modern.values()):
        require(all(len(value) == 1 for value in modern.values()), "Incomplete or ambiguous modern title pair")
        expected = {role: value[0] for role, value in modern.items()}
        require(evidence["layout"] == "named_long_titles", "Named source title layout mislabeled")
        require(source["html"]["title_nodes"], "Modern context absent from sealed source inventory")
    else:
        # Independent source-content lookup locates the exact XML title first;
        # the required lexical table/language/label structure is then checked.
        # This is a retained-source review, not the production discovery rule.
        candidates = [node for node in nodes
                      if node["tag"] == "div" and attrs(node).get("lang") == "en-ca"
                      and attrs(node).get("ext:n") == ""
                      and title_normalized(logical(node["path"])) == title_normalized(expected_title)]
        require(len(candidates) == 2, "Legacy source title pair is ambiguous")
        expected = dict(zip(("cover", "body"), candidates))
        require(evidence["layout"] == "legacy_title_tables", "Legacy source title layout mislabeled")
    require(expected["cover"]["order"] < expected["body"]["order"], "Title source order differs")

    chapter = next((node for node in xml_nodes if node["name"] == "AnnualStatuteNumber"), None)
    label = "CHAPTER " + xml_text(chapter["path"]) if chapter else "BILL " + case["bill_number"]
    require(evidence["publication_label"] == label, "Publication label does not match XML identity/chapter")
    records = []
    for role in ("cover", "body"):
        node = expected[role]
        item = evidence[role]
        require(item["path"] == node["path"], "Title evidence points outside the independently located source title")
        require(item["text"] == logical(node["path"]), "Raw decoded HTML title wording changed")
        require(title_normalized(item["text"]) == title_normalized(expected_title), "HTML and XML titles differ beyond allowed normalization")
        require(item["label_path"] in by_path, "Title publication label path is missing")
        label_node = by_path[item["label_path"]]
        label_text = logical(label_node["path"], node["path"] if below(node["path"], label_node["path"]) else None)
        require(" ".join(label_text.split()) == label, "HTML publication label wording differs")
        ancestry = chain(node["path"])
        for key in ("publicationContent", "flow-content"):
            require(sum(attrs(ancestor).get("id") == key for ancestor in ancestry) == 1,
                    "Title is outside the publication source scope")
        require(sum(attrs(ancestor).get("xmlns:ext") == "urn:com:bfc:xslfo:extension" for ancestor in ancestry) == 1,
                "Title lacks its observed publication namespace context")
        relevant = ancestry + [child for child in nodes if child["path"].startswith(node["path"] + "/")]
        for context in relevant:
            values = attrs(context)
            require(context["tag"] not in {"script", "style", "template", "iframe", "object", "noscript"},
                    "Title occurs in a nonpublication context")
            require("hidden" not in values and values.get("aria-hidden", "").casefold() != "true",
                    "Hidden title context needs separate review")
            require(not re.search(r"(?:display\s*:\s*none|visibility\s*:\s*hidden)", values.get("style", ""), re.I),
                    "Hidden title style needs separate review")
            for langkey in ("lang", "xml:lang"):
                if langkey in values:
                    require(values[langkey].casefold() in {"en", "en-ca"}, "Title language context differs")
        if evidence["layout"] == "named_long_titles":
            require(item["selector"] == ("en-LongTitle-cover-mem" if role == "cover" else "en-LongTitle-body"),
                    "Modern title selector differs")
            require(attrs(node)["ext:n"] == item["selector"], "Modern title marker differs")
            if role == "cover":
                require(item["label_path"] == node["parent"], "Modern cover title is not attached to its label node")
            else:
                require(node["path"].endswith("/table[1]/tbody[1]/tr[4]/td[1]/p[1]"),
                        "Modern body title is outside the observed title table row")
                expected_label = node["path"].replace("/tr[4]/td[1]/p[1]", "/tr[3]/td[1]/p[1]")
                require(item["label_path"] == expected_label, "Modern body title is not attached to the preceding label row")
        else:
            require(item["selector"] == "legacy-" + role + "-title", "Legacy title selector differs")
            require(node["path"].endswith("/table[1]/tbody[1]/tr[4]/td[1]/div[1]"), "Legacy title is outside observed table row")
            expected_label = node["path"].replace("/tr[4]/td[1]/div[1]", "/tr[3]/td[1]/div[1]")
            require(item["label_path"] == expected_label, "Legacy title is not bound to its preceding bill label row")
        records.append({"role": role, "path": node["path"], "label_path": item["label_path"],
                        "raw_title": item["text"], "source_ancestry": [item["path"] for item in ancestry]})
    require(title_normalized(evidence["cover"]["text"]) == title_normalized(evidence["body"]["text"]),
            "Cover and body title sources disagree")
    return {"pass": True, "layout": evidence["layout"], "xml_long_title": expected_title,
            "display_title": discovery["display_title"], "publication_title": discovery["publication_title"],
            "publication_label": label, "discovery_sha256": canonical_hash(discovery),
            "raw_html_title_differs_from_xml": evidence["cover"]["text"] != expected_title,
            "title_contexts": records,
            "limitations": "Positive retained-source binding; lexical context is not browser visibility proof or a malicious-input test."}


def review_document(case, side, directory, outcome):
    source = case["sources"][side]
    xml = source["xml"]
    nodes = xml["nodes"]
    by_path = {node["path"]: node for node in nodes}

    def logical(path):
        return "".join(slot["text"] if "text" in slot else logical(slot["child"])
                       for slot in by_path[path]["content"])

    def ancestry(path):
        output = []
        while path is not None:
            output.append(path)
            path = by_path[path]["parent"]
        return list(reversed(output))

    extraction_path = directory / f"extraction/{side}.json"
    extraction = load(extraction_path)
    metadata = extraction["extraction"]
    segments = extraction["segments"]
    text_path = directory / f"text/{side}.txt"
    text_raw = read_regular(text_path)
    text = text_raw.decode("utf-8")
    pair = load(directory / "pair.json")
    manifest = load(directory / "manifest.json")
    require(metadata["version"] == "1.2" and metadata["scope"] == "full_bill", "Unexpected extraction profile/scope")
    require(metadata["source_sha256"] == xml["sha256"] and metadata["text_sha256"] == digest(text_raw), "Extraction source/text hash differs")
    require(metadata["title"] == logical("/Bill/Identification[1]/LongTitle[1]"), "XML title wording changed")
    require(pair[side]["text"] == text and canonical_hash(pair) == manifest["pair_sha256"], "Pair text/digest differs")
    require(manifest["sources"][side]["extraction_metadata"] == metadata, "Manifest extraction metadata differs")
    for document in source["documents"]:
        kind = document["kind"]
        copied = directory / f"sources/{side}.{kind}"
        require(digest(read_regular(copied)) == document["sha256"], "Bundle source differs from inventoried bytes")
        bound = manifest["sources"][side][kind]
        for field in ("sha256", "bytes", "url", "retrieved_at_utc", "content_type"):
            require(bound[field] == document[field], "Manifest source binding differs")
        require(bound["status"] == document["http_status"], "Manifest source HTTP status differs")

    expected_omissions = [node["path"] for node in nodes
                          if node["parent"] == "/Bill/Identification[1]" and node["name"] != "LongTitle"]
    require(all(by_path[path]["name"] in METADATA_ROLES for path in expected_omissions), "Unreviewed metadata omission")
    require([item["path"] for item in metadata["omitted_sections"]] == expected_omissions, "Omission paths differ from source-first scope")
    for omission in metadata["omitted_sections"]:
        require(omission["element_count"] == sum(below(node["path"], omission["path"]) for node in nodes)
                and omission["reason"].strip(), "Omission count/reason differs")

    def omitted(path):
        return any(below(path, parent) for parent in expected_omissions)

    expected_source = [node for node in nodes if node["name"] in SOURCE_ROLES and not omitted(node["path"])]
    require(all(logical(node["path"]).strip() for node in expected_source), "Empty legislative source block needs separate review")
    source_segments = [segment for segment in segments if not segment.get("generated", False)]
    source_paths = [node["path"] for node in expected_source]
    require([segment["path"] for segment in source_segments] == source_paths, "Missing, duplicated, invented or reordered source blocks")
    require(len(set(source_paths)) == len(source_paths), "Duplicate source block")
    require(all(not below(left, right) for left in source_paths for right in source_paths if left != right),
            "Source blocks overlap")
    for segment, node in zip(source_segments, expected_source):
        require(segment["text"] == logical(node["path"]), "Logical source wording differs")
        require(segment["kind"] == SOURCE_ROLES[node["name"]], "Source role differs")
        require(segment.get("generated") in (None, False) and "structure_role" not in segment
                and "continues_xml_path" not in segment, "Original wording is mislabeled")
        require("[[Government Watch XML:" not in segment["text"], "Reserved context prefix occurs in source wording")

    accounting = {name: {"slots": 0, "characters": 0} for name in ("retained", "metadata_omitted", "formatting_omitted")}
    for node in nodes:
        for slot in node["content"]:
            if "text" not in slot:
                continue
            value = slot["text"]
            owners = [path for path in source_paths if below(node["path"], path)]
            if owners:
                require(len(owners) == 1 and not omitted(node["path"]), "Source text slot ownership differs")
                kind = "retained"
            elif omitted(node["path"]):
                kind = "metadata_omitted"
            else:
                require(not value.strip(), "Substantive source text was not represented")
                kind = "formatting_omitted"
            accounting[kind]["slots"] += 1
            accounting[kind]["characters"] += len(value)
    require(sum(row["characters"] for row in accounting.values()) == xml["statistics"]["decoded_characters"],
            "Whole-source character accounting differs")
    require(accounting["retained"]["characters"] == sum(len(segment["text"]) for segment in source_segments),
            "Retained characters were lost or duplicated")

    blocks = {parent for path in source_paths for parent in ancestry(path)}
    headings = {node["path"]: node["attributes"]["level"] for node in nodes
                if node["name"] == "Heading" and node["path"] in blocks}
    continuations = {item["path"]: item for item in xml["continued_definition_contexts"]}
    stack, begun, ended, levels, relations = [], [], [], [], []
    cursor = 0
    for index, segment in enumerate(segments):
        require(type(segment["start"]) is int and type(segment["end"]) is int
                and segment["start"] == cursor and segment["end"] == cursor + len(segment["text"]),
                "Segment offsets differ from canonical order")
        require(text[segment["start"]:segment["end"]] == segment["text"], "Offset slice does not reproduce segment")
        cursor = segment["end"] + 2
        if not segment.get("generated", False):
            require(stack == ancestry(segment["path"]), "Source block lacks complete rendered ancestry")
            continue
        path, role = segment["source_xml_path"], segment["structure_role"]
        require(segment["generated"] is True and segment["kind"] == "structure" and path in blocks,
                "Generated segment is mislabeled or references an unrendered node")
        require(segment["path"] == path + "/@structure[" + role + "]", "Generated virtual path differs")
        if role in {"begin", "end"}:
            require(segment["text"] == "[[Government Watch XML: " + role + " " + by_path[path]["name"] + "]]",
                    "Generated source-role label differs")
            require("continues_xml_path" not in segment, "Unexpected continuation binding on ordinary marker")
            if role == "begin":
                require(stack == ancestry(path)[:-1], "Generated begin parentage differs")
                stack.append(path)
                begun.append(path)
            else:
                require(stack == ancestry(path), "Generated end nesting differs")
                stack.pop()
                ended.append(path)
        elif role == "heading_level":
            require(path in headings and stack == ancestry(path), "Heading context differs")
            require(segment["text"] == "[[Government Watch XML: Heading level=" + headings[path] + "]]",
                    "Heading level differs from original attribute")
            require("continues_xml_path" not in segment, "Unexpected continuation binding on heading marker")
            levels.append(path)
        elif role == "definition_continuation":
            require(path in continuations and stack == ancestry(path), "Continuation marker references wrong context")
            expected = continuations[path]
            require(expected["preceding_sibling_role"] == "Definition", "Continuation lacks an immediately preceding source definition")
            require(segment["continues_xml_path"] == expected["preceding_sibling"], "Continuation is attached to the wrong source definition")
            require(segment["text"] == "[[Government Watch XML: continues preceding Definition]]", "Continuation relation wording differs")
            require(index > 0 and segments[index - 1].get("structure_role") == "begin"
                    and segments[index - 1].get("source_xml_path") == path,
                    "Continuation relation is not immediately inside its source node")
            require(expected["preceding_sibling"] in ended, "Continuation precedes the definition it references")
            relations.append(path)
        else:
            raise ValueError("Unreviewed generated role")
    require(not stack, "Generated context is unbalanced")
    require(set(begun) == blocks and len(begun) == len(blocks), "Missing or duplicated generated begin markers")
    require(set(ended) == blocks and len(ended) == len(blocks), "Missing or duplicated generated end markers")
    require(set(levels) == set(headings) and len(levels) == len(headings), "Heading levels are missing or duplicated")
    require(set(relations) == set(continuations) and len(relations) == len(continuations), "Continuation relation is missing or duplicated")
    require(text == "\n\n".join(segment["text"] for segment in segments) + "\n", "Unattributed canonical text")
    require(metadata["counts"]["elements"] == len(nodes)
            and metadata["counts"]["source_text_chars"] == xml["statistics"]["decoded_characters"]
            and metadata["counts"]["canonical_text_chars"] == len(text)
            and metadata["counts"]["segments"] == len(segments)
            and metadata["counts"]["generated_structure_segments"] == len(segments) - len(source_segments),
            "Extraction counts differ from independent accounting")
    for key, name in (("clauses", "Clause"), ("continued_definitions", "ContinuedDefinition")):
        require(metadata["counts"][key] == sum(node["name"] == name for node in nodes), "New source-role count differs")
    title_review = review_title(case, side, source, manifest["sources"][side]["discovery"], nodes)
    return {"side": side, "pass": True,
            "stable_hashes": {"source_xml": xml["sha256"], "source_html": source["html"]["sha256"],
                              "extraction": digest(read_regular(extraction_path)), "canonical_text": digest(text_raw),
                              "discovery": title_review["discovery_sha256"]},
            "source_segments": len(source_segments), "source_characters": accounting["retained"]["characters"],
            "generated_segments": len(segments) - len(source_segments), "heading_levels": len(headings),
            "clause_blocks": len(xml["clause_contexts"]), "definition_continuations": len(relations),
            "source_accounting": accounting, "omitted_paths": expected_omissions,
            "continuation_contexts": list(continuations.values()), "title_review": title_review,
            "checks": {"source_wording": True, "complete_source_accounting": True, "source_order": True,
                       "source_roles": True, "rendered_ancestry": True, "generated_attribution": True,
                       "offsets_and_canonical_text": True, "continuation_association": True,
                       "source_and_manifest_bindings": True, "publication_title_binding": True}}


def measure(bundle_root):
    inventory_path = HERE / "development-source-inventory.json"
    raw = read_regular(inventory_path)
    require(digest(raw) == INVENTORY_SHA256, "Source-first inventory seal changed")
    inventory = json.loads(raw)
    require(inventory["output_access_at_sealing"] is False and inventory["production_code_access_at_sealing"] is False,
            "Source-first declaration differs")
    require(inventory["builder_sha256"] == digest(read_regular(HERE / "development_build_source_inventory.py")),
            "Sealed inventory builder changed")
    require(inventory["cases"] == build_cases(), "Sealed inventory differs from original source replay")
    cases = []
    for case in inventory["cases"]:
        case_id = case["case_id"]
        outcome_path = bundle_root / case_id / "outcome.json"
        outcome = load(outcome_path)
        require(outcome["case_id"] == case_id and outcome["profiles"]["1.2"]["status"] == "available"
                and outcome["profiles"]["1.1"]["status"] == "rejected", "Development outcome status differs")
        source_folder = CORPUS / "development_sources" / case_id
        copied_manifest = load(source_folder / "manifest.json")
        require(copied_manifest["case_id"] == case_id and copied_manifest["status"] == "downloaded", "Copied source manifest differs")
        source_record = outcome["source_acquisition"]
        require(source_record["status"] == "downloaded"
                and source_record["manifest"]["path"] == f"development_sources/{case_id}/manifest.json"
                and source_record["manifest"]["sha256"] == digest(read_regular(source_folder / "manifest.json")),
                "Outcome acquisition manifest binding differs")
        directory = bundle_root / case_id / "1.2/bundle"
        manifest = load(directory / "manifest.json")
        record = outcome["profiles"]["1.2"]["bundle"]
        for relative, expected in record["files"].items():
            raw = read_regular(directory / relative)
            require(digest(raw) == expected["sha256"] and len(raw) == expected["bytes"], "Outcome bundle inventory differs")
        require(canonical_hash(manifest) == record["manifest_sha256"], "Outcome manifest binding differs")
        require(canonical_hash(load(directory / "pair.json")) == record["pair_sha256"], "Outcome pair binding differs")
        for side, source in case["sources"].items():
            copied = copied_manifest["sources"][side]
            require(copied["discovery"] == source["discovery"], "Copied source discovery differs from original")
            for document in copied["documents"]:
                expected = next(item for item in source["documents"] if item["kind"] == document["kind"])
                require(document["file"] == f"sources/{side}.{document['kind']}", "Unexpected copied source path")
                require(digest(read_regular(source_folder / document["file"])) == expected["sha256"], "Copied source bytes differ")
                for field in ("sha256", "bytes", "url", "retrieved_at_utc", "content_type", "http_status"):
                    require(document[field] == expected[field], "Copied source metadata differs")
        cases.append({"case_id": case_id, "pass": True, "outcome": ref(outcome_path),
                      "manifest": ref(directory / "manifest.json"),
                      "copied_source_manifest": ref(source_folder / "manifest.json"),
                      "profile_statuses": {profile: value["status"] for profile, value in outcome["profiles"].items()},
                      "documents": [review_document(case, side, directory, outcome) for side in ("old", "new")]})
    documents = [document for case in cases for document in case["documents"]]
    summary = {"pairs_reviewed": len(cases), "documents_reviewed": len(documents),
               "source_segments": sum(document["source_segments"] for document in documents),
               "source_characters": sum(document["source_characters"] for document in documents),
               "generated_segments": sum(document["generated_segments"] for document in documents),
               "heading_levels": sum(document["heading_levels"] for document in documents),
               "clause_blocks": sum(document["clause_blocks"] for document in documents),
               "definition_continuations": sum(document["definition_continuations"] for document in documents),
               "publication_title_pairs": len(documents),
               "legacy_title_pairs": sum(document["title_review"]["layout"] == "legacy_title_tables" for document in documents),
               "concrete_retention_gaps_detected": 0}
    return {"summary": summary, "cases": cases}


def stable(measurements):
    return {"summary": measurements["summary"], "cases": [
        {"case_id": case["case_id"], "pass": case["pass"], "profile_statuses": case["profile_statuses"],
         "documents": case["documents"]} for case in measurements["cases"]]}


@contextlib.contextmanager
def no_network():
    with patch("socket.socket.connect", side_effect=RuntimeError("Network forbidden in source-retention replay")), \
         patch("socket.create_connection", side_effect=RuntimeError("Network forbidden in source-retention replay")), \
         patch("socket.getaddrinfo", side_effect=RuntimeError("Network forbidden in source-retention replay")):
        yield


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle-root", type=Path, default=CORPUS / "results")
    parser.add_argument("--compare-baseline", type=Path, default=HERE / "development-review.json")
    parser.add_argument("--write-new", type=Path)
    parser.add_argument("--measure", action="store_true", help="Print a fresh read-only measurement without baseline comparison")
    args = parser.parse_args()
    with no_network():
        result = measure(args.bundle_root.resolve())
        script_sha = digest(read_regular(Path(__file__)))
        if args.write_new:
            record = {"schema_version": "1.0", "kind": "independent_development_retention_review",
                      "recorded_at_utc": datetime.now(timezone.utc).isoformat(),
                      "status": "pass_with_scope_limits", "inventory_sha256": INVENTORY_SHA256,
                      "inventory_seal_commit": INVENTORY_COMMIT, "checker_sha256": script_sha,
                      "reviewed_bundle_root": args.bundle_root.resolve().relative_to(ROOT).as_posix(),
                      "production_code_read_or_imported": False, "network_calls": 0, "model_api_calls": 0,
                      **result,
                      "limitations": [
                          "Assistant source-retention review, not independent human or legal validation.",
                          "Only the eight retained development outputs are reviewed; these sources informed implementation.",
                          "Inline annotation identities and non-heading XML attributes are not separately represented in canonical context.",
                          "Exact logical wording, block roles/ancestry and explicit continuation association do not prove legal interpretation accuracy.",
                          "HTML source binding uses lexical parser context, not browser visibility or a general malicious-input rejection test.",
                          "The sealed inventory includes raw HTML hashes and modern title contexts; legacy title contexts were located independently from source XML titles before this output review.",
                          "Final replay compares source, extraction, text and discovery hashes while separately validating each run's own manifest/outcome bindings."]}
            with args.write_new.open("x", encoding="utf-8") as stream:
                json.dump(record, stream, ensure_ascii=False, indent=2, allow_nan=False)
                stream.write("\n")
        elif not args.measure:
            baseline = load(args.compare_baseline)
            require(baseline["inventory_sha256"] == INVENTORY_SHA256 and baseline["checker_sha256"] == script_sha,
                    "Review inventory or checker binding differs")
            require(stable(baseline) == stable(result), "Source, extraction, canonical-text, discovery or retention measurements changed")
        print(json.dumps({"verified": True, "status": "pass_with_scope_limits", **result["summary"]}, sort_keys=True))


if __name__ == "__main__":
    main()
