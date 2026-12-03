#!/usr/bin/env python3
"""Bounded offline parser and benchmark-record controls; no fresh source retrieval."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from government_watch import parliament_xml as parser
from government_watch.contracts import ContractError


def require(value, message):
    if not value:
        raise AssertionError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


PREFIX = ('<?xml version="1.0" encoding="utf-8"?>'
          '<Bill bill-origin="commons" bill-type="private-public" xml:lang="en">'
          '<Identification><BillNumber>C-999</BillNumber><Parliament><Session>1</Session>'
          '<Number>44</Number></Parliament><LongTitle>Synthetic review bill</LongTitle>'
          '<BillHistory><Stages stage="first-reading-house"><Date><YYYY>2026</YYYY>'
          '<MM>12</MM><DD>2</DD></Date></Stages></BillHistory></Identification>'
          '<Introduction><Enacts><Provision><Text>Parliament enacts.</Text></Provision>'
          '</Enacts></Introduction><Body>')
SUFFIX = '</Body></Bill>'


def bill(body):
    return (PREFIX + body + SUFFIX).encode('utf-8')


def section(text, extra='', attrs=''):
    return f'<Section{attrs}><Label>1</Label><Text>{text}</Text>{extra}</Section>'


def extract(raw):
    return parser.parse_bill_xml(raw, parliament=44, session=1, bill_number='C-999',
        language='en', source_url='https://www.parl.ca/Content/Bills/441/Private/C-999/C-999_1/C-999_E.xml',
        expected_version='first-reading', extraction_version='1.3')


def source_values(result):
    return [item['text'] for item in result['segments'] if not item.get('generated')]


def accepted(name, raw, check=None):
    result = extract(raw)
    if check:
        check(result)
    canonical = result['document']['text']
    for segment in result['segments']:
        require(canonical[segment['start']:segment['end']] == segment['text'], name + ': canonical offset mismatch')
    return {'id': name, 'expected': 'accepted', 'observed': 'accepted', 'input_sha256': sha(raw),
            'canonical_sha256': sha(canonical.encode()), 'canonical_codepoints': len(canonical),
            'source_sequence_sha256': sha(json.dumps(source_values(result), ensure_ascii=False).encode()),
            'inline_annotation_count': result['extraction']['counts']['inline_annotations']}


def rejected(name, raw):
    try:
        extract(raw)
    except ContractError as error:
        return {'id': name, 'expected': 'rejected', 'observed': 'rejected',
                'input_sha256': sha(raw), 'reason': str(error)}
    raise AssertionError(name + ': unexpectedly accepted')


def distinct(name, left, right):
    before, after = extract(left), extract(right)
    require(source_values(before) == source_values(after), name + ': controls must preserve source-word sequence')
    require(before['document']['text'] != after['document']['text'], name + ': structural contexts collapsed')
    return {'id': name, 'expected': 'distinct_context_same_wording', 'observed': 'distinct_context_same_wording',
            'left_input_sha256': sha(left), 'right_input_sha256': sha(right),
            'left_canonical_sha256': sha(before['document']['text'].encode()),
            'right_canonical_sha256': sha(after['document']['text'].encode())}


def parser_controls():
    results = []
    inline = 'α😀<DefinedTermEn>same<Ins>same</Ins>尾</DefinedTermEn>/<DefinitionRef>same<Ins>same</Ins></DefinitionRef><PageBreak/>!'
    def spans(result):
        target = [s for s in result['segments'] if s['path'] == '/Bill/Body[1]/Section[1]/Text[1]'][0]
        require(target['text'] == 'α😀samesame尾/samesame!', 'Unicode/tails changed')
        records = [s for s in result['segments'] if s.get('source_block_xml_path') == target['path']]
        expected = [('DefinedTermEn', 1, 0, 2, 11, 'samesame尾'), ('Ins', 2, 1, 6, 10, 'same'),
                    ('DefinitionRef', 3, 0, 12, 20, 'samesame'), ('Ins', 4, 3, 16, 20, 'same'),
                    ('PageBreak', 5, 0, 20, 20, '')]
        require(len(records) == len(expected), 'Unexpected inline record count')
        for row, (tag, ordinal, parent, start, end, wording) in zip(records, expected):
            require((row['inline_tag'], row['inline_ordinal'], row['inline_parent_ordinal'], row['source_start'], row['source_end'])
                    == (tag, ordinal, parent, start, end), 'Incorrect inline nesting/ordinal/span')
            require(target['text'][start:end] == wording, 'Incorrect inline codepoint slice')
    results.append(accepted('unicode_repeated_terms_nested_insertion_zero_width_pagebreak', bill(section(inline)), spans))
    results.append(distinct('insertion_relocation_same_repeated_word', bill(section('<Ins>same</Ins>same')), bill(section('same<Ins>same</Ins>'))))
    results.append(distinct('nested_vs_adjacent_insertion_same_words', bill(section('<DefinedTermEn>a<Ins>b</Ins></DefinedTermEn>')), bill(section('<DefinedTermEn>a</DefinedTermEn><Ins>b</Ins>'))))
    results.append(distinct('defined_term_vs_reference_same_words', bill(section('<DefinedTermEn>term</DefinedTermEn>')), bill(section('<DefinitionRef>term</DefinitionRef>'))))
    results.append(distinct('external_reference_type_distinguished', bill(section('<XRefExternal reference-type="act">Act</XRefExternal>')), bill(section('<XRefExternal reference-type="standard">Act</XRefExternal>'))))
    results.append(distinct('block_insertion_attribute_distinguished', bill(section('Rule.')), bill(section('Rule.', attrs=' change="ins"'))))
    note = '<MarginalNote>Term <DefinedTermEn>name<Ins>x</Ins></DefinedTermEn></MarginalNote>'
    paragraph = '<Paragraph>' + note + '<Label>(a)</Label><Text>Rule.</Text></Paragraph>'
    results.append(accepted('leading_paragraph_note_with_nested_term_insertion', bill(section('Condition.', paragraph))))
    for name, value in (
        ('duplicate_note', '<Paragraph>' + note + note + '<Label>(a)</Label><Text>Rule.</Text></Paragraph>'),
        ('note_after_label', '<Paragraph><Label>(a)</Label>' + note + '<Text>Rule.</Text></Paragraph>'),
        ('note_after_text', '<Paragraph><Label>(a)</Label><Text>Rule.</Text>' + note + '</Paragraph>'),
        ('duplicate_paragraph_text', '<Paragraph><Label>(a)</Label><Text>Rule.</Text><Text>Other.</Text></Paragraph>'),
    ):
        results.append(rejected(name, bill(section('Condition.', value))))
    amendment = '<AmendedText change="ins"><Subsection><Label>(1)</Label><Text>Rule.</Text></Subsection></AmendedText>'
    nested = '<Paragraph><Label>(a)</Label><Text>Condition.</Text>' + amendment + '</Paragraph>'
    lifted = '<Paragraph><Label>(a)</Label><Text>Condition.</Text></Paragraph>' + amendment
    results.append(distinct('nested_amendment_cannot_escape_condition', bill(section('Intro.', nested)), bill(section('Intro.', lifted))))
    for name, value in (
        ('duplicate_amendment', nested.replace(amendment, amendment + amendment)),
        ('mixed_subparagraph_amendment', nested.replace(amendment, '<Subparagraph><Label>(i)</Label><Text>Other.</Text></Subparagraph>' + amendment)),
        ('amendment_before_condition', '<Paragraph><Label>(a)</Label>' + amendment + '<Text>Condition.</Text></Paragraph>'),
    ):
        results.append(rejected(name, bill(section('Intro.', value))))
    for name, text in (
        ('term_with_nested_reference', '<DefinedTermEn>a<DefinitionRef>b</DefinitionRef></DefinedTermEn>'),
        ('insertion_with_nested_term', '<Ins>a<DefinedTermEn>b</DefinedTermEn></Ins>'),
        ('nested_insertions', '<Ins>a<Ins>b</Ins></Ins>'),
        ('empty_insertion', 'a<Ins> </Ins>b'),
        ('empty_defined_term', 'a<DefinedTermEn> </DefinedTermEn>b'),
        ('empty_definition_reference', 'a<DefinitionRef> </DefinitionRef>b'),
        ('missing_external_type', '<XRefExternal>Act</XRefExternal>'),
        ('unknown_external_type', '<XRefExternal reference-type="url">Act</XRefExternal>'),
        ('external_reference_url_attribute', '<XRefExternal reference-type="standard" href="https://example.invalid/">Act</XRefExternal>'),
        ('deletion_in_term', '<DefinedTermEn>a<Del>b</Del></DefinedTermEn>'),
        ('reserved_marker_across_inline_boundaries', '[[Government <Ins>Watch</Ins> XML: inline 1 Ins parent=0 chars=0:1]]'),
        ('reserved_marker_entity_encoded', '&#91;&#91;Government Watch XML: attributes Paragraph change=ins]]'),
    ):
        results.append(rejected(name, bill(section(text))))
    # Default byte ceiling; comment bytes are irrelevant to canonical wording.
    small = bill(section('Rule.'))
    comment_length = parser.MAX_BYTES - len(small) - 7
    exact_bytes = small.replace(b'<Body>', b'<!--' + b'x' * comment_length + b'--><Body>', 1)
    require(len(exact_bytes) == parser.MAX_BYTES, 'Byte-bound fixture is wrong')
    results.append(accepted('default_byte_limit_exact_2000000', exact_bytes))
    results.append(rejected('default_byte_limit_plus_one', exact_bytes + b' '))
    # Legal nested Section/AmendedText shape at exact default depth64, then65.
    deep = section('Rule.')
    for _ in range(30):
        deep = section('Condition.', '<AmendedText>' + deep + '</AmendedText>')
    def depth(node):
        return 1 + max((depth(child) for child in node), default=0)
    at_depth = bill(deep)
    require(depth(ET.fromstring(at_depth)) == 64, 'Depth fixture is wrong')
    results.append(accepted('default_depth_limit_exact_64', at_depth))
    results.append(rejected('default_depth_limit_plus_one', at_depth.replace(b'<Text>Rule.</Text>', b'<Text><Ins>Rule.</Ins></Text>')))
    # Canonical limit includes generated context, source wording and separators.
    base = extract(bill(section('x')))['document']['text']
    exact_text = bill(section('x' * (parser.MAX_TEXT_CHARS - len(base) + 1)))
    results.append(accepted('default_canonical_limit_exact_100000', exact_text))
    results.append(rejected('default_canonical_limit_plus_one', exact_text.replace(b'</Text></Section>', b'x</Text></Section>')))
    # Exercise element-parser boundary independently: full rendering of50k
    # PageBreak annotations is intentionally constrained by the canonical bound.
    base_elements = sum(1 for _ in ET.fromstring(bill(section('x'))).iter())
    exact_elements = bill(section('x' + '<PageBreak/>' * (parser.MAX_ELEMENTS - base_elements)))
    _, counts = parser._safe_tree(exact_elements)
    require(counts['elements'] == 50_000, 'Element-parser exact boundary failed')
    results.append({'id': 'default_element_parser_limit_exact_50000', 'expected': 'tree_accepted', 'observed': 'tree_accepted',
                    'input_sha256': sha(exact_elements), 'elements': counts['elements'], 'scope': 'XML tree parser only'})
    try:
        parser._safe_tree(exact_elements.replace(b'</Text></Section>', b'<PageBreak/></Text></Section>'))
    except ContractError as error:
        results.append({'id': 'default_element_parser_limit_plus_one', 'expected': 'rejected', 'observed': 'rejected', 'reason': str(error)})
    else:
        raise AssertionError('Element limit did not reject')
    # Defined-term insertion adjacency should scale linearly in counted source
    # visits; this deterministic counter has no wall-clock pass threshold.
    for count in (100, 200, 400):
        raw = bill(section('<DefinedTermEn>x<Ins>y</Ins></DefinedTermEn>' * count))
        visits = 0
        original = parser._text
        def counted(node):
            nonlocal visits
            visits += sum(1 for _ in node.iter())
            return original(node)
        with patch.object(parser, '_text', counted):
            result = extract(raw)
        require(result['extraction']['counts']['inline_annotations'] == 2 * count, 'Scaling output lost annotations')
        results.append({'id': f'bounded_inline_scaling_{count}', 'expected': 'accepted', 'observed': 'accepted',
                        'input_sha256': sha(raw), 'pairs': count, 'inline_annotations': 2 * count,
                        'text_subtree_element_visits': visits,
                        'canonical_codepoints': len(result['document']['text'])})
    scales = results[-3:]
    require(scales[1]['text_subtree_element_visits'] - scales[0]['text_subtree_element_visits']
            == (scales[2]['text_subtree_element_visits'] - scales[1]['text_subtree_element_visits']) // 2,
            'Repeated inline traversal is not linear in these probes')
    return results


def load_runner(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def harness_probe(module, mode):
    """Local retained-fixture controls; no actual network request is made."""
    with tempfile.TemporaryDirectory(prefix='gw-v13-binding-probe-') as tmp:
        corpus = Path(tmp)
        selection_raw = (ROOT / 'benchmarks/extraction-1.3-2026-12-02/selection.json').read_bytes()
        (corpus / 'selection.json').write_bytes(selection_raw)
        (corpus / 'execution.json').write_text(json.dumps({'frozen_at_utc': '2026-12-02T00:00:00+00:00'}))
        freeze = {'commit': '1' * 40, 'record_sha256': '2' * 64, 'committed_at_utc': '2026-12-02T00:00:00+00:00'}
        case = {'case_id': 'local_probe', 'split': 'post_freeze_evaluation', 'parliament': 44, 'session': 1,
                'bill_number': 'C-275', 'language': 'en', 'old_version': 'first-reading', 'new_version': 'third-reading'}
        folder = corpus / 'evaluation_sources/local_probe'
        folder.mkdir(parents=True)
        if mode.startswith('downloaded'):
            previous = ROOT / 'benchmarks/extraction-1.2-2026-12-02/evaluation_sources/e02_c275'
            manifest = json.loads((previous / 'manifest.json').read_bytes())
            for side in ('old', 'new'):
                entry = manifest['sources'][side]
                entry['network_requests'] = 0 if mode == 'downloaded_zero_requests' else 2
                entry['attempt_started_at_utc'] = '2026-12-02T19:20:50+00:00' if side == 'old' else '2026-12-02T19:20:58+00:00'
                entry['attempt_finished_at_utc'] = '2026-12-02T19:20:57+00:00' if side == 'old' else '2026-12-02T19:21:03+00:00'
                if mode == 'downloaded_outside_attempt_interval':
                    entry['attempt_started_at_utc'] = '2026-12-02T19:20:55+00:00' if side == 'old' else '2026-12-02T19:21:00+00:00'
                for record in entry['documents']:
                    path = folder / record['file']
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes((previous / record['file']).read_bytes())
            manifest['network_requests'] = sum(v['network_requests'] for v in manifest['sources'].values())
        else:
            sources = {side: {'status': 'failed', 'origin': 'bounded_official_https',
                             'error': 'Synthetic bounded request failure.', 'discovery': None, 'documents': [],
                             'network_requests': 0 if mode == 'failed_zero_requests' else 1,
                             'attempt_started_at_utc': '2026-12-02T19:20:50+00:00' if side == 'old' else '2026-12-02T19:20:58+00:00',
                             'attempt_finished_at_utc': '2026-12-02T19:20:57+00:00' if side == 'old' else '2026-12-02T19:21:03+00:00'} for side in ('old', 'new')}
            if mode == 'failed_reversed_attempt_interval':
                sources['new']['attempt_finished_at_utc'] = '2026-12-02T18:00:00+00:00'
            if mode == 'failed_missing_attempt_metadata':
                sources['old'].pop('attempt_started_at_utc')
            if mode == 'failed_overlapping_side_attempts':
                sources['new']['attempt_started_at_utc'] = '2026-12-02T19:20:56+00:00'
            manifest = {'schema_version': '1.0', 'sources': sources, 'status': 'incomplete',
                        'network_requests': sum(v['network_requests'] for v in sources.values()), 'model_api_calls': 0}
        manifest.update(case_id=case['case_id'], split=case['split'], selection_sha256=sha(selection_raw), freeze_record=freeze)
        if not mode.startswith('missing_'):
            (folder / 'manifest.json').write_text(json.dumps(manifest))
        with patch.object(module, 'ROOT', ROOT), patch.object(module, 'CORPUS', corpus), \
             patch.object(module, 'committed_freeze', return_value=freeze):
            try:
                if mode in {'failed_before_freeze', 'failed_before_attempt_finished', 'failed_after_attempt',
                            'missing_before_freeze', 'missing_after_freeze'}:
                    observed = ('2000-01-01T00:00:00+00:00' if mode.endswith('before_freeze') else
                                '2026-12-02T19:21:00+00:00' if mode == 'failed_before_attempt_finished' else
                                '2026-12-02T21:00:00+00:00')
                    result = module.execute_case(case, corpus / 'result', declaration={'frozen': True}, recorded_at_utc=observed)
                    return {'status': 'accepted', 'profile_statuses': {key: val['status'] for key, val in result['profiles'].items()}}
                source, transport = module.load_sources(case)
                return {'status': 'accepted', 'source_status': source['status'], 'declared_network_requests': source['network_requests'],
                        'retained_documents': len(transport)}
            except RuntimeError as error:
                return {'status': 'rejected', 'reason': str(error)}


def harness_controls():
    old = load_runner(HERE / 'before_binding_benchmark.py', 'v13_review_before')
    current = load_runner(ROOT / 'scripts/benchmark_extraction_v13.py', 'v13_review_current')
    modes = ('failed_before_freeze', 'downloaded_zero_requests', 'failed_zero_requests',
             'failed_reversed_attempt_interval', 'downloaded_outside_attempt_interval',
             'failed_before_attempt_finished', 'failed_missing_attempt_metadata',
             'failed_overlapping_side_attempts', 'missing_before_freeze',
             'failed_after_attempt', 'downloaded_two_requests', 'missing_after_freeze')
    records = []
    for mode in modes:
        before, after = harness_probe(old, mode), harness_probe(current, mode)
        positive = mode in {'failed_after_attempt', 'downloaded_two_requests', 'missing_after_freeze'}
        require(before['status'] == 'accepted', mode + ': archived observation changed')
        require(after['status'] == ('accepted' if positive else 'rejected'), mode + ': current binding outcome is wrong')
        records.append({'id': mode, 'before': before, 'after': after, 'positive_control': positive})
    return records


def import_origin_controls():
    current = load_runner(ROOT / 'scripts/benchmark_extraction_v13.py', 'v13_review_origin')
    code = current.code_hashes()
    require(code['src/government_watch/parliament_xml.py'] == sha((ROOT / 'src/government_watch/parliament_xml.py').read_bytes()),
            'Matching imported source origin did not bind the parser bytes')
    observations = [{'id': 'matching_imported_package_source_location', 'expected': 'accepted', 'observed': 'accepted'}]
    # Deliberately alter only reported origin metadata on the already-loaded
    # benign module. This does not import or execute a shadow package.
    with patch.object(parser, '__file__', str(ROOT / 'synthetic-unbound-origin/parliament_xml.py')):
        try:
            current.code_hashes()
        except RuntimeError as error:
            require('import origin differs' in str(error), 'Unexpected origin rejection')
            observations.append({'id': 'mismatched_imported_module_source_location', 'expected': 'rejected',
                                 'observed': 'rejected', 'reason': str(error)})
        else:
            raise AssertionError('Mismatched import source origin was accepted')
    return observations


def main():
    arguments = argparse.ArgumentParser(description=__doc__)
    arguments.add_argument('--write', action='store_true', help='Create initial observations; refuses overwrite.')
    args = arguments.parse_args()
    result = {'schema_version': '1.0', 'scope': 'bounded_offline_parser_and_record_consistency_controls',
              'parser_controls': parser_controls(), 'harness_controls': harness_controls(),
              'import_origin_controls': import_origin_controls(),
              'network_calls': 0, 'model_api_calls': 0,
              'source_sha256': {name: sha((ROOT / name).read_bytes()) for name in
                  ('src/government_watch/parliament_xml.py', 'scripts/benchmark_extraction_v13.py',
                   'scripts/fetch_extraction_v13_sources.py', 'scripts/verify_extraction_v13.py',
                   'scripts/verify_preserved_extraction.py')},
              'archive_sha256': {name: sha((HERE / name).read_bytes()) for name in
                                  ('before_binding_benchmark.py', 'before_binding_fetch.py',
                                   'before_import_origin_guard_results.json',
                                   'before_historical_replay_results.json')}}
    path = HERE / 'results.json'
    if args.write:
        with path.open('x', encoding='utf-8') as stream:
            stream.write(json.dumps(result, indent=2) + '\n')
    else:
        require(json.loads(path.read_bytes()) == result, 'Retained security observations changed')
    print(json.dumps({'result': 'pass', 'parser_controls': len(result['parser_controls']),
                      'harness_controls': len(result['harness_controls']),
                      'import_origin_controls': len(result['import_origin_controls']),
                      'network_calls': 0, 'model_api_calls': 0}))


if __name__ == '__main__':
    main()
