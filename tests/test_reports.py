import json

import jsonschema
import pytest

from testwins import reports
from testwins.gate import evaluate


def report_payload(**over):
    payload = {
        'schema': 'testwins.report/v1', 'run_id': '2026-12-09T100000-000Z-abcd1234',
        'created': '2026-12-09T10:00:00Z', 'project': 'demo', 'tool_version': '0.4.2',
        'config_hash': 'a'*64, 'matrix': 'engines',
        'environment': {'platform': 'linux', 'playwright': '1.57.0',
                        'sandbox_enabled': True, 'headless': True, 'fixture_mode': 'none'},
        'ux_strategy': None, 'cell_plan': ['chromium-desktop'],
        'check_plan': [{'cell': 'chromium-desktop', 'repeat': 1, 'scene': 'home', 'step': 'open'}],
        'cells': [{'id': 'chromium-desktop', 'browser': 'chromium', 'device': 'desktop',
                   'version': '141', 'transport': 'cdp', 'errors': [], 'observed_scenes': 1,
                   'expected_scenes': 1, 'complete': True, 'scope_gaps': [], 'confirmed': 0,
                   'candidates': 0, 'failed_checks': 0, 'performance_failures': 0,
                   'status': 'observed'}],
        'snapshots': [{'meta': {'browser': 'chromium', 'device': 'desktop'},
                       'gaps': [], 'data': 'evidence/chromium-desktop/r1/0.png'}],
        'checks': [{'cell': 'chromium-desktop', 'repeat': 1, 'scene': 'home', 'step': 'open',
                    'status': 'passed', 'before': 'evidence/a.png', 'after': 'evidence/b.png'}],
        'findings': [], 'run_gaps': [], 'limitations': ['Rendered observations only.'],
        'observation_stability': {'measured': 1, 'unmeasured': 0, 'layout_changed': 0,
                                  'state_changed': 0, 'content_changed': 0},
        'overlay_observations': [], 'sticky_observations': [],
        'coverage': {'expected_cells': 1, 'observed_cells': 1, 'incomplete_cells': 0,
                     'state': 'complete', 'unit': 'browser-device',
                     'scope': 'configured scenes and bounded observations only'},
        'summary': {'confirmed': 0, 'candidate': 0, 'suppressed': 0},
        'gate': {'schema': 'testwins.gate/v1', 'status': 'passed', 'exit_code': 0,
                 'expected_checks': 1, 'passed_checks': 1, 'failed_checks': 0,
                 'blocked_checks': 0, 'reasons': [], 'scope': 'mandatory UI assertions'},
    }
    payload.update(over)
    return payload


def api_payload():
    return {'schema': 'testwins.api-report/v1', 'id': 'demo-api',
            'scope': 'explicit API contracts, once per request',
            'created': '2026-12-09T10:00:00Z', 'config_sha256': 'b'*64, 'status': 'passed',
            'plan': ['health'], 'privacy': 'No bodies retained',
            'checks': [{'id': 'health', 'status': 'passed', 'response_status': 200,
                        'response_bytes': 12, 'response_sha256': 'c'*64, 'duration_ms': 3.5,
                        'reasons': []}],
            'exit_code': 0}


def tui_payload():
    return {'schema': 'testwins.tui-report/v1', 'status': 'failed', 'exit_code': 1,
            'cols': 80, 'rows': 24, 'boxes': [{'row': 0, 'col': 0, 'cols': 80, 'rows': 3}],
            'findings': [{'rule': 'TW-TUI-TEXT-MISSING', 'severity': 'error',
                          'message': 'missing'}],
            'missing_text': ['Prompt:'], 'matched_text': {}, 'lines': ['hello']}


def task_payload():
    return {'schema': 'testwins.task-result/v1', 'task_id': 'smoke-cli',
            'project_key': 'unspecified', 'timestamp': '2026-12-09T10:00:00Z',
            'status': 'passed', 'backend': 'testql', 'engine_version': '1.2.66',
            'engine_contract': 'testql.verification/v1', 'request_hash': 'd'*64,
            'result_hash': 'e'*64, 'files': 1, 'counters': {'steps': 2}}


def manifest_payload():
    base = report_payload()
    return {'schema': 'testwins.report-manifest/v1', 'authority': 'none',
            'report': 'report.json', 'report_sha256': 'f'*64, 'assessment': 'passed',
            'coverage': base['coverage'], 'gate': base['gate'],
            'wellmanifest_logs': {'event_schema': 'wellmanifest.logs/event/v1'},
            'wellmanifest_docs': {'status': 'unverified'},
            'redaction': {'state': 'selective_masks_only'},
            'evidence': [{'path': 'report.json', 'sha256': 'f'*64, 'bytes': 42}]}


PAYLOADS = [(reports.REPORT, report_payload), (reports.API_REPORT, api_payload),
            (reports.TUI_REPORT, tui_payload), (reports.TASK_RESULT, task_payload),
            (reports.MANIFEST, manifest_payload)]


@pytest.mark.parametrize('schema_id,make', PAYLOADS)
def test_round_trip_returns_the_same_payload(schema_id, make):
    payload = make()
    assert reports.parse(schema_id, payload).to_dict() == payload


def test_unknown_keys_survive_and_stay_out_of_the_typed_surface():
    payload = report_payload(future_field={'nested': [1, 2]})
    model = reports.parse(reports.REPORT, payload)
    assert model.to_dict()['future_field'] == {'nested': [1, 2]}
    assert 'future_field' not in reports.ReportV1.__dataclass_fields__


def test_typed_members_are_models():
    model = reports.parse(reports.REPORT, report_payload())
    assert isinstance(model, reports.ReportV1)
    assert isinstance(model.cells[0], reports.CellV1)
    assert isinstance(model.checks[0], reports.CheckV1)
    assert isinstance(model.gate, reports.GateV1)
    assert isinstance(model.coverage, reports.CoverageV1)
    assert model.gate.exit_code == 0


@pytest.mark.parametrize('schema_id,make', PAYLOADS)
def test_foreign_schema_is_rejected(schema_id, make):
    payload = dict(make(), schema='testwins.unknown/v9')
    with pytest.raises(reports.ReportSchemaError, match='unsupported report schema'):
        reports.parse(schema_id, payload)


def test_missing_required_field_is_rejected():
    payload = report_payload()
    del payload['run_id']
    with pytest.raises(reports.ReportSchemaError, match='missing required field'):
        reports.parse(reports.REPORT, payload)


def test_wrong_type_is_rejected_without_silent_coercion():
    payload = report_payload()
    payload['checks'][0]['repeat'] = '1'
    with pytest.raises(reports.ReportSchemaError, match='integer'):
        reports.parse(reports.REPORT, payload)


def test_boolean_is_not_an_integer():
    payload = report_payload()
    payload['coverage']['expected_cells'] = True
    with pytest.raises(reports.ReportSchemaError, match='integer'):
        reports.parse(reports.REPORT, payload)


def test_unknown_schema_id_is_rejected():
    with pytest.raises(reports.ReportSchemaError, match='unsupported report schema'):
        reports.parse('testwins.nope/v1', {})


def test_nested_model_needs_no_schema_key():
    coverage = reports.CoverageV1.from_dict(report_payload()['coverage'])
    assert 'schema' not in coverage.to_dict()


def test_gate_accepts_a_model_with_the_same_verdict():
    payload = report_payload()
    assert evaluate(reports.parse(reports.REPORT, payload)) == evaluate(payload)


def test_gate_still_fails_a_model_with_a_failed_check():
    payload = report_payload()
    payload['checks'][0]['status'] = 'failed'
    model = reports.parse(reports.REPORT, payload)
    assert evaluate(model)['status'] == 'failed'
    assert evaluate(model)['exit_code'] == 1


def test_gate_never_trusts_a_foreign_dialect_wrapped_as_a_report():
    api = reports.parse(reports.API_REPORT, api_payload())
    assert evaluate(api)['status'] == 'incomplete'
    assert 'unsupported_report_schema' in evaluate(api)['reasons']


def test_committed_schemas_match_the_models():
    for name, text in reports.schema_documents().items():
        committed = (reports.SCHEMA_ROOT/name).read_text('utf-8')
        assert committed == text, name


@pytest.mark.parametrize('schema_id,make', PAYLOADS)
def test_committed_schema_validates_a_real_payload(schema_id, make):
    document = json.loads((reports.SCHEMA_ROOT/f'{reports.FILENAMES[schema_id]}.schema.json')
                          .read_text('utf-8'))
    jsonschema.validate(make(), document)
    assert document['$id'] == schema_id


@pytest.mark.parametrize('schema_id,make', PAYLOADS)
def test_committed_schema_rejects_a_foreign_payload(schema_id, make):
    document = json.loads((reports.SCHEMA_ROOT/f'{reports.FILENAMES[schema_id]}.schema.json')
                          .read_text('utf-8'))
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(dict(make(), schema='testwins.unknown/v9'), document)


def test_every_dialect_has_a_model_and_a_schema_file():
    declared = [schema_id for schema_id, _ in PAYLOADS] + [
        reports.GATE, reports.EVIDENCE, reports.VUI_TRANSCRIPT, reports.VUI_REPORT]
    assert sorted(reports.MODELS) == sorted(declared)
    assert sorted(reports.schema_documents()) == sorted(
        f'{reports.FILENAMES[schema_id]}.schema.json' for schema_id in reports.MODELS)


def test_real_producer_output_round_trips(tmp_path):
    """The models must accept what `reporting.finalize` actually writes."""
    from testwins.config import load
    from testwins.reporting import finalize

    payload = report_payload()
    for produced_only in ('gate', 'coverage', 'summary'):
        payload.pop(produced_only)
    payload['occurrences'] = []
    finalize(tmp_path, payload, load())

    produced = json.loads((tmp_path/'report.json').read_text('utf-8'))
    model = reports.parse(reports.REPORT, produced)
    assert model.to_dict() == produced
    assert model.gate.status == produced['gate']['status']
    assert evaluate(model) == produced['gate']

    manifest = json.loads((tmp_path/'manifest.json').read_text('utf-8'))
    assert reports.parse(reports.MANIFEST, manifest).to_dict() == manifest
    document = json.loads((reports.SCHEMA_ROOT/'report.v1.schema.json').read_text('utf-8'))
    jsonschema.validate(produced, document)
