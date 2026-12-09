import json

import pytest

from testwins import reports
from testwins.config import load
from testwins.gate import evaluate
from testwins.reporting import finalize


def revision(**over):
    value = {'revision': None, 'kind': 'declared', 'required': False}
    value.update(over)
    return value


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
    }
    payload.update(over)
    return payload


def test_default_config_declares_no_revision_but_is_not_required():
    assert load()['app_revision'] == revision()


@pytest.mark.parametrize('kind', ['git', 'build', 'image', 'assets', 'declared'])
def test_accepted_revision_kinds(kind):
    assert load(**{'app_revision': revision(revision='v1', kind=kind)})['app_revision']['kind'] == kind


def test_unknown_kind_is_rejected():
    with pytest.raises(ValueError, match='app_revision.kind'):
        load(**{'app_revision': revision(revision='v1', kind='container')})


def test_required_without_a_revision_is_rejected_by_config():
    with pytest.raises(ValueError, match='needs a declared revision'):
        load(**{'app_revision': revision(required=True)})


@pytest.mark.parametrize('value', ['', ' lead', 'trail ', 'x'*201, 'tab\there', 'zwölf'])
def test_invalid_revision_values_are_rejected(value):
    with pytest.raises(ValueError, match='app_revision.revision'):
        load(**{'app_revision': revision(revision=value)})


def test_non_boolean_required_is_rejected():
    with pytest.raises(ValueError, match='must be boolean'):
        load(**{'app_revision': revision(revision='v1', required='yes')})


def test_unknown_app_revision_field_is_rejected():
    with pytest.raises(ValueError, match='unknown app_revision fields'):
        load(**{'app_revision': revision(revision='v1', commit='abc')})


def test_report_and_manifest_carry_the_declared_revision(tmp_path):
    cfg = load(**{'app_revision': revision(revision='9f2c1ab', kind='git', required=True)})
    payload = report(app_revision=dict(cfg['app_revision']))
    finalize(tmp_path, payload, cfg)
    produced = json.loads((tmp_path/'report.json').read_text('utf-8'))
    manifest = json.loads((tmp_path/'manifest.json').read_text('utf-8'))
    expected = {'revision': '9f2c1ab', 'kind': 'git', 'required': True}
    assert produced['app_revision'] == expected
    assert manifest['app_revision'] == expected
    assert produced['gate']['status'] != 'incomplete'


def test_required_revision_missing_is_unbound_never_a_pass():
    verdict = evaluate(report(app_revision=revision(required=True)))
    assert verdict['status'] == 'incomplete'
    assert verdict['exit_code'] == 2
    assert 'app_revision_unbound' in verdict['reasons']


def test_blank_revision_does_not_satisfy_a_required_identity():
    verdict = evaluate(report(app_revision=revision(revision='   ', required=True)))
    assert 'app_revision_unbound' in verdict['reasons']


def test_optional_revision_missing_keeps_the_previous_verdict():
    without = evaluate(report())
    optional = evaluate(report(app_revision=revision()))
    assert without['status'] == optional['status']
    assert 'app_revision_unbound' not in optional['reasons']


def test_reports_written_before_the_field_still_parse_and_pass():
    legacy = report()
    model = reports.parse(reports.REPORT, legacy)
    assert model.app_revision is None
    assert model.to_dict() == legacy
    assert evaluate(model) == evaluate(legacy)


def test_typed_revision_is_a_model_with_declared_fields():
    payload = report(app_revision=revision(revision='42', kind='build', required=True))
    model = reports.parse(reports.REPORT, payload)
    assert isinstance(model.app_revision, reports.AppRevisionV1)
    assert (model.app_revision.revision, model.app_revision.kind) == ('42', 'build')
    assert model.to_dict() == payload


def test_manifest_revision_is_typed_too():
    payload = {'schema': 'testwins.report-manifest/v1', 'authority': 'none',
               'report': 'report.json', 'report_sha256': 'f'*64,
               'app_revision': revision(revision='42', kind='image', required=False)}
    model = reports.parse(reports.MANIFEST, payload)
    assert isinstance(model.app_revision, reports.AppRevisionV1)
    assert model.to_dict() == payload
