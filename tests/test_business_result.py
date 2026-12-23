import json

import pytest

from testwins import reports
from testwins.business import assess
from testwins.config import load
from testwins.gate import evaluate
from testwins.reporting import finalize
from testwins.util import atomic_json


def spec(**over):
    value = {'required': False, 'fields': []}
    value.update(over)
    return value


def field(**over):
    value = {'id': 'total', 'selector': '#total'}
    value.update(over)
    return value


def snapshot(tmp_path, name, texts=(), blocks=()):
    payload = {'schema': 'testwins.snapshot/v1',
               'texts': [{'selector': selector, 'text': text} for selector, text in texts],
               'content_blocks': [{'selector': selector, 'text': text} for selector, text in blocks]}
    path = tmp_path/name
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_json(path, payload)
    return path.relative_to(tmp_path).as_posix()


def data(*rows):
    return {'snapshots': list(rows)}


def row(relative, stage='home', browser='chromium', stable=True):
    return {'meta': {'browser': browser, 'device': 'desktop', 'stage': stage},
            'data': relative, 'stable': stable, 'repeat': 1}


# --- configuration -------------------------------------------------------

def test_default_section_is_absent_and_optional():
    assert load()['business_result'] == spec()


def test_unknown_key_is_rejected():
    with pytest.raises(ValueError, match='unknown business_result fields'):
        load(**{'business_result': spec(collector='#x')})


def test_unknown_field_key_is_rejected():
    with pytest.raises(ValueError, match='unknown keys'):
        load(**{'business_result': spec(fields=[field(pointer='/a')])})


@pytest.mark.parametrize('name', ['Total', '1total', 'a b', 'x'*65])
def test_unsafe_ids_are_rejected(name):
    with pytest.raises(ValueError, match='unique safe identifiers'):
        load(**{'business_result': spec(fields=[field(id=name)])})


def test_duplicate_ids_are_rejected():
    with pytest.raises(ValueError, match='unique safe identifiers'):
        load(**{'business_result': spec(fields=[field(), field()])})


@pytest.mark.parametrize('selector', ['', '   ', 'a\nb', 'x'*301])
def test_invalid_selectors_are_rejected(selector):
    with pytest.raises(ValueError, match='selector'):
        load(**{'business_result': spec(fields=[field(selector=selector)])})


@pytest.mark.parametrize('stage', ['Home', 'home--Step', '-home'])
def test_invalid_stage_is_rejected(stage):
    with pytest.raises(ValueError, match='stage'):
        load(**{'business_result': spec(fields=[field(stage=stage)])})


def test_required_without_fields_is_rejected():
    with pytest.raises(ValueError, match='at least one declared field'):
        load(**{'business_result': spec(required=True)})


def test_more_than_fifty_fields_are_rejected():
    fields = [field(id=f'f{index}', selector=f'#f{index}') for index in range(51)]
    with pytest.raises(ValueError, match='at most 50'):
        load(**{'business_result': spec(fields=fields)})


# --- extraction ----------------------------------------------------------

def test_absent_declaration_is_skipped(tmp_path):
    assert assess(tmp_path, data(), load())['status'] == 'skipped'


def test_observed_value_is_exported_with_a_digest(tmp_path):
    cfg = load(**{'business_result': spec(fields=[field()])})
    relative = snapshot(tmp_path, 'a/snapshot.json', texts=[('#total', '1 234,00 zł')])
    rows = data(row(relative))
    result = assess(tmp_path, rows, cfg)
    assert result['status'] == 'complete'
    entry = result['fields'][0]
    assert entry['value'] == '1 234,00 zł'
    assert len(entry['sha256']) == 64
    assert result['digest'] == assess(tmp_path, rows, cfg)['digest']


def test_whitespace_is_normalized_before_comparison(tmp_path):
    cfg = load(**{'business_result': spec(fields=[field(expect='1234,00 zł')])})
    relative = snapshot(tmp_path, 'a/snapshot.json', texts=[('#total', '1234,00\n   zł')])
    entry = assess(tmp_path, data(row(relative)), cfg)['fields'][0]
    assert entry['matched'] is True


def test_content_block_is_used_when_no_text_entry_matches(tmp_path):
    cfg = load(**{'business_result': spec(fields=[field(selector='#summary')])})
    relative = snapshot(tmp_path, 'a/snapshot.json', blocks=[('#summary', 'Zamówienie 7')])
    entry = assess(tmp_path, data(row(relative)), cfg)['fields'][0]
    assert entry['value'] == 'Zamówienie 7'


def test_missing_selector_is_missing_not_empty(tmp_path):
    cfg = load(**{'business_result': spec(fields=[field()])})
    relative = snapshot(tmp_path, 'a/snapshot.json', texts=[('#other', 'x')])
    entry = assess(tmp_path, data(row(relative)), cfg)['fields'][0]
    assert entry['status'] == 'missing'
    assert entry['value'] is None


def test_two_cells_with_different_values_conflict(tmp_path):
    cfg = load(**{'business_result': spec(fields=[field()])})
    first = snapshot(tmp_path, 'a/snapshot.json', texts=[('#total', '10,00')])
    second = snapshot(tmp_path, 'b/snapshot.json', texts=[('#total', '12,00')])
    result = assess(tmp_path, data(row(first), row(second, browser='firefox')), cfg)
    assert result['status'] == 'conflict'
    assert set(result['fields'][0]['observed']) == {'chromium-desktop', 'firefox-desktop'}


def test_one_selector_with_two_texts_is_ambiguous(tmp_path):
    cfg = load(**{'business_result': spec(fields=[field()])})
    relative = snapshot(tmp_path, 'a/snapshot.json',
                        texts=[('#total', '10,00'), ('#total', '12,00')])
    result = assess(tmp_path, data(row(relative)), cfg)
    assert result['status'] == 'conflict'
    assert result['fields'][0]['observed']['chromium-desktop']['state'] == 'ambiguous'


def test_unstable_observations_are_not_a_business_result(tmp_path):
    cfg = load(**{'business_result': spec(fields=[field()])})
    relative = snapshot(tmp_path, 'a/snapshot.json', texts=[('#total', '10,00')])
    assert assess(tmp_path, data(row(relative, stable=False)),
                  cfg)['fields'][0]['status'] == 'missing'


def test_declared_stage_selects_the_observation(tmp_path):
    cfg = load(**{'business_result': spec(fields=[field(stage='cart--paid')])})
    before = snapshot(tmp_path, 'a/snapshot.json', texts=[('#total', '10,00')])
    after = snapshot(tmp_path, 'b/snapshot.json', texts=[('#total', '0,00')])
    result = assess(tmp_path, data(row(before, stage='cart--open'),
                                   row(after, stage='cart--paid')), cfg)
    assert result['fields'][0]['value'] == '0,00'


def test_evidence_path_outside_the_run_is_ignored(tmp_path):
    cfg = load(**{'business_result': spec(fields=[field()])})
    entry = assess(tmp_path, data(row('../../etc/passwd')), cfg)['fields'][0]
    assert entry['status'] == 'missing'


def test_unreadable_evidence_is_missing(tmp_path):
    cfg = load(**{'business_result': spec(fields=[field()])})
    (tmp_path/'bad.json').write_text('{not json', 'utf-8')
    entry = assess(tmp_path, data(row('bad.json')), cfg)['fields'][0]
    assert entry['status'] == 'missing'


# --- gate and report integration -----------------------------------------

def report(**over):
    payload = {
        'schema': 'testwins.report/v1', 'run_id': 'fixture',
        'created': '2026-12-09T00:00:00Z', 'project': 'p', 'tool_version': '0.4.2',
        'config_hash': 'a'*64, 'matrix': 'chromium', 'environment': {},
        'ux_strategy': None, 'snapshots': [], 'occurrences': [], 'checks': [],
        'run_gaps': [], 'findings': [], 'limitations': [],
        'cells': [{'id': 'chromium-desktop', 'browser': 'chromium', 'device': 'desktop',
                   'transport': 'cdp', 'version': None, 'errors': [],
                   'observed_scenes': 1, 'expected_scenes': 1, 'complete': True,
                   'scope_gaps': [], 'confirmed': 0, 'candidates': 0, 'failed_checks': 0,
                   'performance_failures': 0, 'status': 'observed'}],
        'cell_plan': ['chromium-desktop'], 'check_plan': [],
        'coverage': {'expected_cells': 1, 'observed_cells': 1,
                     'incomplete_cells': 0, 'state': 'complete',
                     'unit': 'browser-device', 'scope': 's'},
    }
    payload.update(over)
    return payload


def business(status, required=True, fields=()):
    return {'required': required, 'status': status, 'digest': 'd'*64, 'fields': list(fields)}


def test_report_and_manifest_carry_the_business_result(tmp_path):
    cfg = load(**{'business_result': spec(required=True, fields=[field()])})
    relative = snapshot(tmp_path, 'evidence/snapshot.json', texts=[('#total', '10,00')])
    payload = report(snapshots=[{'meta': {'browser': 'chromium', 'device': 'desktop',
                                        'stage': 'home'},
                                'data': relative, 'stable': True, 'gaps': []}])
    finalize(tmp_path, payload, cfg)
    produced = json.loads((tmp_path/'report.json').read_text('utf-8'))
    manifest = json.loads((tmp_path/'manifest.json').read_text('utf-8'))
    assert produced['business_result']['status'] == 'complete'
    assert produced['business_result']['fields'][0]['value'] == '10,00'
    assert manifest['business_result'] == produced['business_result']


def test_required_business_result_missing_is_incomplete():
    verdict = evaluate(report(business_result=business('missing')))
    assert verdict['status'] == 'incomplete'
    assert verdict['exit_code'] == 2
    assert 'business_result_missing' in verdict['reasons']


def test_required_business_result_conflict_is_incomplete():
    verdict = evaluate(report(business_result=business('conflict')))
    assert 'business_result_conflict' in verdict['reasons']


def test_expected_value_mismatch_fails_the_gate():
    entry = {'id': 'total', 'selector': '#total', 'status': 'mismatch',
             'value': '12,00', 'sha256': 'e'*64, 'matched': False}
    verdict = evaluate(report(business_result=business('mismatch', fields=[entry])))
    assert verdict['status'] == 'failed'
    assert verdict['exit_code'] == 1
    assert 'business_result_mismatch' in verdict['reasons']


def test_unexpected_value_mismatch_still_fails():
    entry = {'id': 'total', 'selector': '#total', 'status': 'mismatch',
             'value': '12,00', 'sha256': 'e'*64, 'matched': False}
    verdict = evaluate(report(business_result=business('mismatch', required=False,
                                                       fields=[entry])))
    assert verdict['status'] == 'failed'


def test_optional_business_result_missing_keeps_the_previous_verdict():
    without = evaluate(report())
    optional = evaluate(report(business_result=business('missing', required=False)))
    assert without['status'] == optional['status']
    assert 'business_result_missing' not in optional['reasons']


def test_reports_without_the_field_still_parse_and_keep_their_verdict():
    legacy = report()
    model = reports.parse(reports.REPORT, legacy)
    assert model.business_result is None
    assert model.to_dict() == legacy
    assert evaluate(model) == evaluate(legacy)


def test_typed_business_result_is_models():
    entry = {'id': 'total', 'selector': '#total', 'status': 'complete',
             'value': '10,00', 'sha256': 'e'*64, 'matched': True}
    payload = report(business_result=business('complete', fields=[entry]))
    model = reports.parse(reports.REPORT, payload)
    assert isinstance(model.business_result, reports.BusinessResultV1)
    assert isinstance(model.business_result.fields[0], reports.BusinessFieldV1)
    assert model.business_result.fields[0].value == '10,00'
    assert model.to_dict() == payload
