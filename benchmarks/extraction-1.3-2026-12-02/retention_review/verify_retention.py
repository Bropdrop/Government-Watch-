#!/usr/bin/env python3
"""Compare sealed source inventory to saved profile outputs, without production imports.

The inventory, not the candidate output, defines source text, topology and spans.
Reports bind the actual files and are write-once by default so a later final-bundle
review does not overwrite the exploratory record.
"""
import argparse
from collections import Counter, defaultdict
import copy
import hashlib
import json
from pathlib import Path
import sys


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def fingerprint(path):
    raw = path.read_bytes()
    return {"path": str(path), "bytes": len(raw), "sha256": sha(raw)}


def inside(path, root):
    return path == root or path.startswith(root + "/")


class ProjectionReview:
    BLOCK_KINDS = {"LongTitle": "long_title", "TitleText": "heading", "Text": "text", "Label": "label", "MarginalNote": "marginal_note"}

    def __init__(self, inventory, extraction):
        self.inv = inventory
        self.output = extraction
        self.meta = extraction["extraction"]
        self.segments = extraction["segments"]
        self.nodes = {n["path"]: n for n in inventory["elements"]}
        self.root = inventory["root_path"]
        self.root_alias = self.root.rsplit("[", 1)[0]
        self.errors = []
        self.metrics = Counter()
        self.raw_cache = {}
        self.omissions = []
        self.omitted = set()
        self.blocks = {}
        self.actual_blocks = defaultdict(list)
        self.actual_annotations = defaultdict(list)
        self.actual_attributes = defaultdict(list)
        self.begin_indices, self.end_indices = {}, {}
        self.actual_parents = {}
        self.expected_inline = {}
        self.slot_locations = {}
        self.node_evidence = []
        self.slot_evidence = []
        self.association_evidence = []

    def path(self, value):
        if value == self.root_alias or value.startswith(self.root_alias + "/"):
            return self.root + value[len(self.root_alias):]
        return value

    def fail(self, code, path=None, **detail):
        self.errors.append({"code": code, "path": path, **detail})

    def equal(self, actual, expected, code, path=None):
        if actual != expected:
            self.fail(code, path, expected=expected, actual=actual)
            return False
        return True

    def raw(self, path):
        if path not in self.raw_cache:
            n = self.nodes[path]
            self.raw_cache[path] = (n["text_raw"] or "") + "".join(self.raw(ch) + (self.nodes[ch]["tail_raw"] or "") for ch in n["children"])
        return self.raw_cache[path]

    def prepare(self):
        for row in self.meta.get("omitted_sections", []):
            path = self.path(row["path"])
            # Identification other than the version-specific LongTitle is
            # publication metadata. No candidate-declared Body/Introduction
            # omission can redefine the source retention expectation.
            permitted = inside(path, self.root + "/Identification[1]") and not inside(path, self.root + "/Identification[1]/LongTitle[1]") and path != self.root + "/Identification[1]"
            descendants = {p for p in self.nodes if inside(p, path)}
            if not permitted or path not in self.nodes:
                self.fail("unpermitted_source_omission", path, declaration=row)
                continue
            if descendants & self.omitted:
                self.fail("overlapping_source_omission", path)
            self.equal(row.get("element_count"), len(descendants), "omission_element_count", path)
            if not row.get("reason"):
                self.fail("omission_reason_missing", path)
            self.omitted |= descendants
            self.omissions.append({"path": path, "elements": len(descendants), "reason": row.get("reason")})

        reading_paths = {r["path"] for r in self.inv["reading_containers"] if r["path"] not in self.omitted}
        for path in reading_paths:
            if not any(path != other and inside(path, other) for other in reading_paths):
                self.blocks[path] = self.nodes[path]
        self.block_order = [n["path"] for n in self.inv["elements"] if n["path"] in self.blocks]
        self.inline_nodes = {p for p in self.nodes if any(p != b and inside(p, b) for b in self.blocks)}
        self.structural_nodes = set(self.nodes) - self.omitted - self.inline_nodes
        for index, s in enumerate(self.segments):
            if not s.get("generated", False):
                self.actual_blocks[self.path(s["path"])].append((index, s))
            elif s.get("structure_role") == "inline_annotation":
                self.actual_annotations[self.path(s.get("source_xml_path", ""))].append((index, s))
            elif s.get("structure_role") == "block_attributes":
                self.actual_attributes[self.path(s.get("source_xml_path", ""))].append((index, s))

    def blocks_and_slots(self):
        actual_order = [self.path(s["path"]) for s in self.segments if not s.get("generated", False)]
        self.equal(actual_order, self.block_order, "source_block_occurrence_order")
        for path in self.block_order:
            rows = self.actual_blocks.get(path, [])
            if len(rows) != 1:
                self.fail("source_block_cardinality", path, expected=1, actual=len(rows))
                continue
            _, s = rows[0]
            self.equal(s["text"], self.raw(path), "source_block_text", path)
            expected_kind = self.BLOCK_KINDS.get(self.nodes[path]["tag"])
            if expected_kind is None:
                self.fail("unsupported_review_block_role", path, tag=self.nodes[path]["tag"])
            else:
                self.equal(s.get("kind"), expected_kind, "source_block_role", path)
            self.metrics["source_blocks_checked"] += 1
            self.block_spans(path)
        for path in set(self.actual_blocks) - set(self.blocks):
            self.fail("unexpected_source_block", path)

        for slot in self.inv["direct_text_slots"]:
            slot_id = slot["slot_id"]
            row = {"slot_id": slot_id, "owner_path": slot["owner_path"], "raw_sha256": slot["utf8_sha256"]}
            if slot["owner_path"] in self.omitted:
                row["status"] = "declared_metadata_omission_raw_source_preserved"
                self.metrics["metadata_direct_slots_not_projected"] += 1
            elif slot_id in self.slot_locations:
                block, start, end = self.slot_locations[slot_id]
                rows = self.actual_blocks.get(block, [])
                actual = rows[0][1]["text"][start:end] if len(rows) == 1 else None
                ok = self.equal(actual, slot["value_raw"], "direct_slot_value", slot_id)
                row.update(status="exact_in_source_block" if ok else "mismatch", block_path=block, source_start=start, source_end=end)
                self.metrics["direct_slots_checked"] += 1
                self.metrics["direct_slots_exact"] += ok
            elif not slot["non_whitespace"]:
                row["status"] = "structural_whitespace_raw_source_preserved"
                self.metrics["structural_whitespace_slots_not_projected"] += 1
            else:
                row["status"] = "unmapped_meaningful_source_slot"
                self.fail("unmapped_meaningful_source_slot", slot_id)
            self.slot_evidence.append(row)

    def block_spans(self, block):
        offset, ordinal = 0, 0

        def slot(path, kind, value):
            nonlocal offset
            if value is not None:
                self.slot_locations[path + "/" + kind + "()"] = (block, offset, offset + len(value))
                offset += len(value)

        def visit(path, parent_ordinal, is_root=False):
            nonlocal ordinal
            node = self.nodes[path]
            start = offset
            own_ordinal = 0
            if not is_root:
                ordinal += 1
                own_ordinal = ordinal
            slot(path, "text", node["text_raw"])
            for child in node["children"]:
                visit(child, own_ordinal)
                slot(child, "tail", self.nodes[child]["tail_raw"])
            if not is_root:
                self.expected_inline[path] = {
                    "source_block_xml_path": block, "source_xml_path": path,
                    "inline_tag": node["tag"], "inline_ordinal": own_ordinal,
                    "inline_parent_ordinal": parent_ordinal,
                    "source_start": start, "source_end": offset,
                    "annotation_attributes": node["attributes"],
                }
        visit(block, 0, True)

    def topology(self):
        expected = []

        def visit(path):
            if path not in self.structural_nodes:
                return
            expected.append(("begin", path))
            for child in self.nodes[path]["children"]:
                visit(child)
            expected.append(("end", path))
        visit(self.root)
        observed, stack = [], []
        for index, s in enumerate(self.segments):
            if not s.get("generated", False):
                path = self.path(s["path"])
                if not stack or stack[-1] != path:
                    self.fail("source_block_outside_own_structure", path, stack=stack[:])
                continue
            role = s.get("structure_role")
            path = self.path(s.get("source_xml_path", ""))
            if role in {"begin", "end"}:
                observed.append((role, path))
                expected_tag = self.nodes[path]["tag"] if path in self.nodes else None
                self.equal(s.get("text"), f"[[Government Watch XML: {role} {expected_tag}]]", "structure_marker_text", path)
                if role == "begin":
                    self.actual_parents[path] = stack[-1] if stack else None
                    self.begin_indices[path] = index
                    stack.append(path)
                elif stack and stack[-1] == path:
                    stack.pop()
                    self.end_indices[path] = index
                else:
                    self.fail("structure_stack_mismatch", path, stack=stack[:])
            elif role in {"inline_annotation", "block_attributes", "heading_level"}:
                expected_owner = self.path(s.get("source_block_xml_path", "")) if role == "inline_annotation" else path
                if not stack or stack[-1] != expected_owner:
                    self.fail("annotation_outside_own_structure", path, owner=expected_owner, stack=stack[:])
            else:
                self.fail("unsupported_review_generated_role", path, role=role)
            self.equal(s.get("kind"), "structure", "generated_segment_kind", path)
        if stack:
            self.fail("unclosed_structure", stack=stack)
        self.equal(observed, expected, "source_topology_event_order")
        for path in self.structural_nodes:
            self.equal(self.actual_parents.get(path), self.nodes[path]["parent_path"], "source_parent", path)
        self.metrics["structural_nodes_checked"] = len(self.structural_nodes)

    def annotations_and_attributes(self):
        for path, exp in self.expected_inline.items():
            rows = self.actual_annotations.get(path, [])
            if len(rows) != 1:
                self.fail("inline_annotation_cardinality", path, expected=1, actual=len(rows))
                continue
            index, actual = rows[0]
            for field, expected in exp.items():
                value = actual.get(field)
                if field in {"source_block_xml_path", "source_xml_path"} and isinstance(value, str):
                    value = self.path(value)
                self.equal(value, expected, "inline_" + field, path)
            suffix = "".join(" " + k + "=" + v for k, v in sorted(exp["annotation_attributes"].items()))
            marker = f"[[Government Watch XML: inline {exp['inline_ordinal']} {exp['inline_tag']} parent={exp['inline_parent_ordinal']} chars={exp['source_start']}:{exp['source_end']}{suffix}]]"
            self.equal(actual.get("text"), marker, "inline_marker_text", path)
            block = exp["source_block_xml_path"]
            source_rows = self.actual_blocks.get(block, [])
            if len(source_rows) == 1:
                source_index, source = source_rows[0]
                if index <= source_index:
                    self.fail("inline_annotation_before_source_block", path)
                actual_value = source["text"][actual.get("source_start", 0):actual.get("source_end", 0)]
                self.equal(actual_value, self.raw(path), "inline_visible_value", path)
            self.metrics["inline_annotations_checked"] += 1
            self.metrics["inline_attributes_checked"] += len(exp["annotation_attributes"])
        for path in set(self.actual_annotations) - set(self.expected_inline):
            self.fail("unexpected_inline_annotation", path)
        for block in self.block_order:
            expected_order = [p for p, exp in sorted(self.expected_inline.items(), key=lambda kv: kv[1]["inline_ordinal"]) if exp["source_block_xml_path"] == block]
            actual_order = [self.path(s.get("source_xml_path", "")) for s in self.segments if s.get("structure_role") == "inline_annotation" and self.path(s.get("source_block_xml_path", "")) == block]
            self.equal(actual_order, expected_order, "inline_annotation_order", block)

        self.metadata_attributes = []
        for path, node in self.nodes.items():
            if path in self.omitted or path == self.root:
                if node["attributes"]:
                    self.metadata_attributes.append({"path": path, "attributes": node["attributes"], "status": "publication_metadata_raw_source_preserved"})
                    self.metrics["metadata_attributes_not_projected"] += len(node["attributes"])
                continue
            if path in self.inline_nodes:
                continue
            attrs = node["attributes"]
            rows = self.actual_attributes.get(path, [])
            self.equal(len(rows), 1 if attrs else 0, "block_attribute_cardinality", path)
            if len(rows) == 1:
                self.equal(rows[0][1].get("annotation_attributes"), attrs, "block_attributes", path)
                suffix = "".join(" " + k + "=" + v for k, v in sorted(attrs.items()))
                self.equal(rows[0][1].get("text"), f"[[Government Watch XML: attributes {node['tag']}{suffix}]]", "block_attribute_marker_text", path)
            self.metrics["block_attributes_checked"] += len(attrs)
        for path in set(self.actual_attributes) - self.structural_nodes:
            self.fail("unexpected_block_attributes", path)
        for heading in self.inv["associations"]["heading_scopes"]:
            path = heading["path"]
            rows = [s for s in self.segments if s.get("structure_role") == "heading_level" and self.path(s.get("source_xml_path", "")) == path]
            self.equal(len(rows), 1, "heading_level_cardinality", path)
            if len(rows) == 1:
                self.equal(rows[0]["text"], f"[[Government Watch XML: Heading level={heading['attributes'].get('level')}]]", "heading_level_value", path)

    def associations(self):
        for note in self.inv["associations"]["marginal_notes"]:
            path, owner = note["path"], note["owner_path"]
            ok = self.actual_parents.get(path) == owner
            if note["precedes_owner_label"]:
                labels = [p for p in self.nodes[owner]["children"] if self.nodes[p]["tag"] == "Label"]
                ok = ok and bool(labels) and self.end_indices.get(path, float("inf")) < self.begin_indices.get(labels[0], -1)
            if not ok:
                self.fail("marginal_note_ownership_or_order", path, expected_owner=owner)
            self.association_evidence.append({"kind": "marginal_note", "path": path, "owner_path": owner, "precedes_owner_label": note["precedes_owner_label"], "verified": ok})
        for amendment in self.inv["associations"]["amended_text"]:
            path, expected_parent = amendment["path"], amendment["parent_path"]
            ok = self.actual_parents.get(path) == expected_parent
            ancestor_rows = []
            for ancestor in amendment["provision_ancestors"]:
                a = ancestor["path"]
                enclosed = self.begin_indices.get(a, float("inf")) < self.begin_indices.get(path, -1) < self.end_indices.get(path, float("inf")) < self.end_indices.get(a, -1)
                ok = ok and enclosed
                ancestor_rows.append({"path": a, "labels_raw": ancestor["labels_raw"], "verified_enclosure": enclosed})
            if not ok:
                self.fail("amendment_ancestor_context", path, expected_parent=expected_parent)
            self.association_evidence.append({"kind": "amendment", "path": path, "parent_path": expected_parent, "ancestors": ancestor_rows, "conditional_ancestors": amendment["conditional_ancestors"], "verified": ok})
        for ref in self.inv["associations"]["semantic_inline"]:
            if ref["tag"] != "XRefExternal":
                continue
            path = ref["path"]
            rows = self.actual_annotations.get(path, [])
            ok = len(rows) == 1 and rows[0][1].get("annotation_attributes") == ref["attributes"]
            if ok:
                a = rows[0][1]
                block_rows = self.actual_blocks.get(self.path(a.get("source_block_xml_path", "")), [])
                ok = len(block_rows) == 1 and block_rows[0][1]["text"][a["source_start"]:a["source_end"]] == ref["value_raw"]
            if not ok:
                self.fail("external_reference_value_or_type", path)
            self.association_evidence.append({"kind": "external_reference", "path": path, "value_raw": ref["value_raw"], "attributes": ref["attributes"], "verified": ok})

    def run(self):
        self.prepare()
        self.blocks_and_slots()
        self.topology()
        self.annotations_and_attributes()
        self.associations()
        self.equal(self.meta.get("title"), self.inv["long_title_raw"], "version_specific_title")
        for n in self.inv["elements"]:
            path = n["path"]
            status = "declared_metadata_omission_raw_source_preserved" if path in self.omitted else "inline_annotation" if path in self.inline_nodes else "structural_begin_end"
            self.node_evidence.append({"path": path, "evidence": status})
        self.metrics["source_elements_total"] = len(self.nodes)
        self.metrics["metadata_elements_not_projected"] = len(self.omitted)
        self.metrics["source_direct_slots_total"] = len(self.inv["direct_text_slots"])
        self.metrics["source_attributes_total"] = sum(len(n["attributes"]) for n in self.nodes.values())
        return {"projection_passed": not self.errors, "metrics": dict(self.metrics), "errors": self.errors, "declared_metadata_omissions": self.omissions, "metadata_attributes": self.metadata_attributes, "element_evidence": self.node_evidence, "direct_slot_evidence": self.slot_evidence, "association_evidence": self.association_evidence}


def review_bundle(case, bundle):
    manifest_path, pair_path = bundle / "manifest.json", bundle / "pair.json"
    manifest_raw, pair_raw = manifest_path.read_bytes(), pair_path.read_bytes()
    manifest, pair = json.loads(manifest_raw), json.loads(pair_raw)
    result = {"case_id": case["case_id"], "bundle": str(bundle), "fingerprints": [fingerprint(manifest_path), fingerprint(pair_path)], "errors": [], "versions": {}}

    def equal(actual, expected, code, side=None):
        if actual != expected:
            result["errors"].append({"code": code, "side": side, "expected": expected, "actual": actual})
    # The bundle contract's pair_sha256 binds canonical JSON content. The
    # separate fingerprint above binds the exact saved pair.json bytes.
    canonical_pair = json.dumps(pair, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    equal(sha(canonical_pair), manifest.get("pair_sha256"), "canonical_pair_hash")
    result["canonical_pair_sha256"] = sha(canonical_pair)
    for side, source in case["versions"].items():
        for kind in ("xml", "html"):
            path = bundle / "sources" / f"{side}.{kind}"
            fp = fingerprint(path)
            result["fingerprints"].append(fp)
            equal(fp["sha256"], source["documents"][kind]["sha256"], "sealed_source_hash_" + kind, side)
            equal(fp["bytes"], source["documents"][kind]["bytes"], "sealed_source_bytes_" + kind, side)
            equal(fp["sha256"], manifest["sources"][side][kind]["sha256"], "manifest_source_hash_" + kind, side)
            equal(manifest["sources"][side][kind]["url"], source["documents"][kind]["source_url"], "source_url_" + kind, side)
        extracted_path, text_path = bundle / "extraction" / f"{side}.json", bundle / "text" / f"{side}.txt"
        raw = extracted_path.read_bytes()
        extracted = json.loads(raw)
        text_raw = text_path.read_bytes()
        text = text_raw.decode()
        result["fingerprints"].extend([fingerprint(extracted_path), fingerprint(text_path)])
        msource = manifest["sources"][side]
        equal(sha(raw), msource["extraction"]["sha256"], "extraction_file_hash", side)
        equal(sha(text_raw), msource["text"]["sha256"], "text_file_hash", side)
        equal(len(text), msource["text"]["unicode_codepoints"], "text_codepoint_count", side)
        equal(extracted["extraction"], msource["extraction_metadata"], "manifest_extraction_metadata", side)
        equal(extracted["extraction"].get("source_sha256"), source["documents"]["xml"]["sha256"], "extraction_source_hash", side)
        equal(extracted["extraction"].get("text_sha256"), sha(text_raw), "extraction_text_hash", side)
        equal(extracted["extraction"].get("version"), "1.3", "profile_version", side)
        equal(pair[side].get("text"), text, "pair_canonical_text", side)
        equal(pair[side].get("source_url"), source["documents"]["xml"]["source_url"], "pair_source_url", side)
        segments = extracted["segments"]
        equal("\n\n".join(s["text"] for s in segments) + "\n", text, "canonical_join", side)
        cursor = 0
        for seg in segments:
            equal(seg.get("start"), cursor, "segment_start:" + seg["path"], side)
            equal(seg.get("end"), cursor + len(seg["text"]), "segment_end:" + seg["path"], side)
            equal(text[seg["start"]:seg["end"]], seg["text"], "canonical_segment_slice:" + seg["path"], side)
            cursor += len(seg["text"]) + 2
        projection = ProjectionReview(source["xml"], extracted).run()
        discovery = msource.get("discovery", {})
        equal(discovery.get("publication_title"), source["xml"]["long_title_raw"], "printed_publication_title", side)
        equal(discovery.get("display_title"), source["discovery"]["title"], "contextual_display_title", side)
        equal(discovery.get("page_title"), source["discovery"]["page_title"], "contextual_page_title", side)
        printed_contexts = {t["path"]: t for t in source["html"]["title_contexts"] if "matches_xml_long_title" in t["roles"]}
        title_evidence = discovery.get("publication_title_evidence", {})
        for place in ("cover", "body"):
            ev = title_evidence.get(place, {})
            equal(ev.get("text"), source["xml"]["long_title_raw"], "title_evidence_value_" + place, side)
            if ev.get("path") not in printed_contexts:
                result["errors"].append({"code": "title_evidence_source_context_" + place, "side": side, "actual": ev.get("path"), "expected_paths": sorted(printed_contexts)})
        projection["title_provenance"] = {"xml_title": source["xml"]["long_title_raw"], "printed_title": discovery.get("publication_title"), "page_context_title": discovery.get("display_title"), "page_context_disagrees": discovery.get("display_title") != source["xml"]["long_title_raw"], "printed_title_evidence": title_evidence}
        result["versions"][side] = projection
    result["passed"] = not result["errors"] and all(v["projection_passed"] for v in result["versions"].values())
    return result


def mutation_checks(cases, bindings):
    """Exercise semantic checks directly: candidates are not rejected by hashes.

    Each mutation retains every unmodified field. The expected semantic error
    must be present; generic serialization/hash errors cannot satisfy a probe.
    """
    results = []
    by_id = {c["case_id"]: c for c in cases}
    specifications = [
        ("e01_c241", "leading_note_dropped", "marginal_note", "drop", "source_block_cardinality"),
        ("e04_c291", "nested_insertion_parent_changed", "nested_ins", "parent", "inline_inline_parent_ordinal"),
        ("e04_c291", "nested_insertion_annotation_dropped", "nested_ins", "drop", "inline_annotation_cardinality"),
        ("e04_c291", "reference_span_shifted", "reference", "span", "inline_source_start"),
        ("e04_c291", "reference_type_changed", "reference", "attribute", "inline_annotation_attributes"),
        ("e01_c241", "amendment_change_attribute_dropped", "change_attribute", "drop", "block_attribute_cardinality"),
        ("e06_c320", "conditional_introduction_dropped", "condition", "drop", "source_block_cardinality"),
        ("e06_c320", "nested_amendment_parent_changed", "nested_amendment", "path", "source_parent"),
        ("e04_c291", "version_title_replaced_by_page_title", "title", "title", "version_specific_title"),
        ("e06_c320", "external_reference_visible_value_changed", "reference", "value", "source_block_text"),
    ]
    for case_id, name, selector, operation, expected_code in specifications:
        if case_id not in by_id:
            continue
        case = by_id[case_id]
        source = case["versions"]["old"]
        data = json.loads((bindings[case_id] / "extraction/old.json").read_text())
        candidate = copy.deepcopy(data)
        target = None
        for s in candidate["segments"]:
            if selector == "marginal_note" and not s.get("generated") and "/Paragraph[1]/MarginalNote[1]" in s["path"]:
                target = s
            elif selector == "nested_ins" and s.get("inline_tag") == "Ins" and s.get("inline_parent_ordinal", 0) > 0:
                target = s
            elif selector == "reference" and s.get("inline_tag") == "XRefExternal":
                target = s
            elif selector == "change_attribute" and s.get("structure_role") == "block_attributes" and "change" in s.get("annotation_attributes", {}):
                target = s
            elif selector == "condition" and not s.get("generated") and s["text"].startswith("If section 6 of the other Act comes into force before"):
                target = s
            elif selector == "nested_amendment" and s.get("structure_role") == "begin" and "/Paragraph[2]/AmendedText[1]/@" in s["path"]:
                target = s
            if target is not None:
                break
        if operation == "title":
            candidate["extraction"]["title"] = source["discovery"]["title"]
        elif target is None:
            results.append({"name": name, "detected": False, "reason": "mutation target missing"})
            continue
        elif operation == "drop":
            candidate["segments"].remove(target)
        elif operation == "parent":
            target["inline_parent_ordinal"] = 0
        elif operation == "span":
            target["source_start"] += 1
        elif operation == "attribute":
            target["annotation_attributes"]["reference-type"] = "standard"
        elif operation == "path":
            target["source_xml_path"] = target["source_xml_path"].replace("/Paragraph[2]/AmendedText[1]", "/AmendedText[1]")
        elif operation == "value":
            b = next(s for s in candidate["segments"] if s["path"] == target["source_block_xml_path"])
            b["text"] = b["text"][:target["source_start"]] + "X" + b["text"][target["source_start"] + 1:]
        reviewed = ProjectionReview(source["xml"], candidate).run()
        codes = sorted({e["code"] for e in reviewed["errors"]})
        results.append({"name": name, "case_id": case_id, "expected_semantic_error": expected_code, "observed_error_codes": codes, "detected": expected_code in codes})
    return results


def notes(report):
    rows = []
    for case in report["cases"]:
        for side, v in case["versions"].items():
            m = v["metrics"]
            rows.append(f"| {case['case_id']} | {side} | {m.get('source_blocks_checked', 0)} | {m.get('direct_slots_exact', 0)}/{m.get('direct_slots_checked', 0)} | {m.get('metadata_direct_slots_not_projected', 0)} | {m.get('structural_nodes_checked', 0)} | {m.get('inline_annotations_checked', 0)} | {len(v['errors'])} |")
    failures = [{"case_id": c["case_id"], **e} for c in report["cases"] for e in c["errors"]]
    failures += [{"case_id": c["case_id"], "side": side, **e} for c in report["cases"] for side, v in c["versions"].items() for e in v["errors"]]
    title_conflicts = [{"case": c["case_id"], "side": side, **v["title_provenance"]} for c in report["cases"] for side, v in c["versions"].items() if v["title_provenance"]["page_context_disagrees"]]
    return "\n".join([
        f"# Independent retention review: {report['review_label']}", "",
        f"Outcome: **{'PASS for the stated substantive projection, with explicit metadata scope below' if report['passed'] else 'FAIL / unresolved findings'}**. This is a retention review of saved artifacts, not an overall profile acceptance or a legal conclusion.", "",
        f"Source inventory seal: `{report['inventory_seal_commit']}`. Inventory SHA-256: `{report['inventory']['sha256']}`.", "",
        "The source requirements were sealed before output inspection. This verifier reads the sealed inventory, raw bundle sources, manifests, source-text segments, generated annotation records and canonical text. It imports only the Python standard library; production parser code and parser tests were not consulted. Its span and topology expectations are reconstructed from source inventory values, not from candidate annotations.", "",
        "## Coverage", "",
        "| Case | Side | Source blocks | Exact substantive slots | Declared metadata slots | Block tree nodes | Inline nodes | Projection errors |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |", *rows, "",
        "Every source-text block is checked against its full raw source value. Every included direct text/tail slot is checked at the source-derived Unicode character offset, with its original owner and occurrence. The entire rendered block-tree event order, parent relationships, source-block roles, inline spans/ordinals/parent ordinals, reference values, source attributes and annotation occurrence order are checked. Separate checks cover marginal-note ownership and leading position, all amendment ancestor chains and conditions, version-specific title versus HTML title context, source hashes, saved-file hashes, canonical joins and every canonical segment offset.", "",
        "## Scope accounting", "",
        "Publication metadata omitted from canonical substantive text remains explicitly listed by source path and exact element count. Its raw XML is preserved and verified against the sealed source hash. Root identification attributes are also preserved in the raw XML; they are not claimed to appear in the generated substantive annotation projection. The JSON records every XML element, direct slot and metadata attribute's evidence category. The report does not convert declared metadata omissions into a claim that all XML slots are rendered in canonical text. No Body or Introduction omission is permitted by this verifier.", "",
        f"Aggregate metrics: `{json.dumps(report['totals'], sort_keys=True)}`.", "",
        "## Title provenance", "",
        "The older C-291 HTML page metadata uses the later title, while XML and printed HTML use the earlier title. The verifier requires the earlier version-specific extraction/publication title and retains the differing page/display title separately, including both printed-title evidence paths." if title_conflicts else "No page-context/version-specific title conflict was observed in these reviewed pairs.", "",
        "## Findings", "",
        "No content, association, span, topology, title-provenance or integrity discrepancy was found against the sealed source requirements within the stated substantive projection." if not failures else "```json\n" + json.dumps(failures, ensure_ascii=False, indent=2) + "\n```", "",
        "## Mutation sensitivity", "",
        "Mutation probes invoke the semantic projection verifier directly, bypassing serialized-file/hash gates. A probe passes only if its named semantic check detects the intentional loss or association change. These probes validate the reviewer, not the production parser.", "",
        *[f"- {r['name']}: {'detected' if r['detected'] else 'NOT DETECTED'} ({r.get('expected_semantic_error', r.get('reason'))})." for r in report["mutation_checks"]], "",
        "## Rebinding final artifacts", "",
        "The JSON report fingerprints every reviewed manifest, pair, XML, HTML, extraction JSON and canonical text file. Run the same verifier with the same sealed inventory and new --bundle bindings, a distinct --review-label, and new output paths for a later frozen bundle review. Existing reports are never overwritten. A new report is required if any bound artifact changes; this exploratory review must not be cited as though it reviewed later bytes.", "",
        "This review covers the source patterns actually present in the named cohort. It is not evidence for unseen XML vocabulary, all legislative documents, current consolidated law, semantic legal correctness, or production behavior on unsupported inputs.", "",
    ])


def main():
    here = Path(__file__).resolve().parent
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--inventory", type=Path, default=here / "development-source-inventory.json")
    p.add_argument("--inventory-sha256", default="a36a0247eaa63d7fe09d5b706e37c84febffefa8c9e429ae4406259a7d61cef7")
    p.add_argument("--inventory-seal-commit", default="9be175568d131b06b591d54778d5000db300cae6")
    p.add_argument("--bundle", action="append", default=[], metavar="CASE_ID=PATH", help="Explicit binding; alternative to --bundle-root")
    p.add_argument("--bundle-root", type=Path, help="Read bundles below this root; default: milestone results directory")
    p.add_argument("--review-label", default="development-read-only")
    p.add_argument("--write-review", action="store_true", help="Create a new report and notes; the default only checks saved inputs")
    p.add_argument("--output", type=Path)
    p.add_argument("--notes", type=Path)
    p.add_argument("--mutation-checks", action="store_true")
    args = p.parse_args()
    if args.write_review:
        if args.output is None or args.notes is None:
            p.error("--write-review requires distinct --output and --notes paths")
        if args.output.exists() or args.notes.exists():
            p.error("Review outputs already exist; choose new filenames to preserve prior findings")
    elif args.output is not None or args.notes is not None:
        p.error("--output and --notes require explicit --write-review")
    raw = args.inventory.read_bytes()
    if sha(raw) != args.inventory_sha256:
        p.error("Source inventory SHA-256 does not match the sealed expected value")
    inventory = json.loads(raw)
    bindings = {}
    for binding in args.bundle:
        case, path = binding.split("=", 1)
        if case in bindings:
            p.error("Duplicate bundle case binding: " + case)
        bindings[case] = Path(path)
    if args.bundle and args.bundle_root is not None:
        p.error("Use either --bundle or --bundle-root, not both")
    if not args.bundle:
        bundle_root = args.bundle_root or here.parent / "results"
        source_pairs = {(c["versions"]["old"]["documents"]["xml"]["sha256"], c["versions"]["new"]["documents"]["xml"]["sha256"]): c["case_id"] for c in inventory["cases"]}
        for manifest_path in sorted(bundle_root.rglob("manifest.json")):
            manifest = json.loads(manifest_path.read_bytes())
            if manifest.get("bundle_type") != "parliament_bill_versions":
                continue
            sources = manifest.get("sources", {})
            source_pair = tuple(sources.get(side, {}).get("xml", {}).get("sha256") for side in ("old", "new"))
            case = source_pairs.get(source_pair)
            if case is not None:
                if case in bindings:
                    p.error("Ambiguous duplicate bundles for sealed source pair " + case)
                bindings[case] = manifest_path.parent
    if set(bindings) != set(inventory["case_ids"]):
        p.error("Bundle bindings must cover exactly the sealed inventory case IDs")
    report = {
        "schema": "government-watch-independent-retention-review/1.0",
        "review_label": args.review_label, "inventory": fingerprint(args.inventory),
        "inventory_seal_commit": args.inventory_seal_commit,
        "verifier": fingerprint(Path(__file__)),
        "production_code_imported": False, "network_requests": 0, "model_api_calls": 0,
        "cases": [review_bundle(c, bindings[c["case_id"]]) for c in inventory["cases"]],
    }
    totals = Counter()
    for c in report["cases"]:
        for v in c["versions"].values():
            totals.update(v["metrics"])
    report["totals"] = dict(totals)
    report["mutation_checks"] = mutation_checks(inventory["cases"], bindings) if args.mutation_checks else []
    report["passed"] = all(c["passed"] for c in report["cases"]) and all(r["detected"] for r in report["mutation_checks"])
    if args.write_review:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.notes.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        args.notes.write_text(notes(report))
    summary = {"passed": report["passed"], "mode": "write_review" if args.write_review else "read_only", "totals": report["totals"], "bundle_integrity_errors": sum(len(c["errors"]) for c in report["cases"]), "projection_errors": sum(len(v["errors"]) for c in report["cases"] for v in c["versions"].values()), "mutation_checks": len(report["mutation_checks"]), "mutations_detected": sum(r["detected"] for r in report["mutation_checks"])}
    if args.write_review:
        summary.update(output=str(args.output), notes=str(args.notes))
    if not report["passed"]:
        summary["error_examples"] = ([{"case_id": c["case_id"], **e} for c in report["cases"] for e in c["errors"]] + [{"case_id": c["case_id"], "side": side, **e} for c in report["cases"] for side, v in c["versions"].items() for e in v["errors"]])[:12]
        summary["undetected_mutations"] = [r for r in report["mutation_checks"] if not r["detected"]]
    print(json.dumps(summary, sort_keys=True))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
