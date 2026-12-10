import json

import jsonschema
import pytest

from testwins import reports
from testwins.config import load
from testwins.events import EventLog
from testwins.reporting import finalize
from testwins.verification import verify_descriptor, verify_run


def report(**over):
    payload = {
        'schema': 'testwins.report/v1', 'run_id': 'run-1', 'execution_id': 'run-1',
        'created': '2026-12-09T00:00:00Z', 'project': 'demo', 'tool_version': '0.4.2',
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


def run_dir(tmp_path, payload=None):
    """A finalized run with its lifecycle log, ready for verify_run."""
    log = EventLog(tmp_path, 'run-1')
    log.append('run_started', input_hash='a'*64)
    finalize(tmp_path, payload or report(), load())
    log.append('run_completed', input_hash='a'*64,
               evidence=['report.json', 'manifest.json', 'proposals.json', 'evidence.json'])
    return tmp_path


def descriptor(root):
    return json.loads((root/'evidence.json').read_text('utf-8'))


def manifest(root):
    return json.loads((root/'manifest.json').read_text('utf-8'))


def reseal(root, path='evidence.json'):
    """Recompute one inventory entry, as a forger who rewrites hashes would."""
    import hashlib
    target = root/path
    document = manifest(root)
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    for row in document['evidence']:
        if row['path'] == path:
            row['sha256'] = digest
            row['bytes'] = target.stat().st_size
    (root/'manifest.json').write_text(json.dumps(document), 'utf-8')


# --- descriptor content --------------------------------------------------

def test_finalize_writes_a_typed_descriptor(tmp_path):
    root = run_dir(tmp_path)
    payload = descriptor(root)
    model = reports.parse(reports.EVIDENCE, payload)
    assert isinstance(model, reports.EvidenceV1)
    assert model.to_dict() == payload
    assert model.execution_id == 'run-1' and model.run_id == 'run-1'


def test_descriptor_is_the_schema_documented_dialect(tmp_path):
    root = run_dir(tmp_path)
    document = json.loads((reports.SCHEMA_ROOT/'evidence.v1.schema.json').read_text('utf-8'))
    jsonschema.validate(descriptor(root), document)
    assert document['$id'] == 'testwins.evidence/v1'


def test_execution_id_is_identical_in_report_manifest_and_descriptor(tmp_path):
    root = run_dir(tmp_path)
    produced = json.loads((root/'report.json').read_text('utf-8'))
    assert produced['execution_id'] == manifest(root)['execution_id'] == descriptor(root)['execution_id']


def test_manifest_inventories_the_descriptor(tmp_path):
    root = run_dir(tmp_path)
    paths = {row['path'] for row in manifest(root)['evidence']}
    assert 'evidence.json' in paths
    assert manifest(root)['evidence_descriptor'] == 'evidence.json'


def test_descriptor_carries_gate_and_digests(tmp_path):
    root = run_dir(tmp_path)
    payload = descriptor(root)
    assert payload['gate']['status'] == manifest(root)['assessment']
    assert payload['digests']['report'] == manifest(root)['report_sha256']
    assert payload['digests']['config'] == 'a'*64
    assert payload['coverage']['state'] == 'complete'


def test_descriptor_records_revision_and_business_digest(tmp_path):
    payload = report(app_revision={'revision': '9f2c1ab', 'kind': 'git', 'required': True})
    root = run_dir(tmp_path, payload)
    entry = descriptor(root)
    assert entry['app_revision']['revision'] == '9f2c1ab'
    assert entry['digests']['business_result'] is None


# --- verification --------------------------------------------------------

def test_a_complete_run_verifies(tmp_path):
    root = run_dir(tmp_path)
    result = verify_run(root)
    assert result['manifest'] == 'verified'
    assert result['files'] >= 4


def test_tampered_descriptor_is_detected(tmp_path):
    root = run_dir(tmp_path)
    path = root/'evidence.json'
    payload = json.loads(path.read_text('utf-8'))
    payload['note'] = 'rewritten'
    path.write_text(json.dumps(payload), 'utf-8')
    with pytest.raises(ValueError, match='Evidence integrity failure: evidence.json'):
        verify_run(root)


def test_mismatched_execution_id_is_detected(tmp_path):
    root = run_dir(tmp_path)
    path = root/'evidence.json'
    payload = json.loads(path.read_text('utf-8'))
    payload['execution_id'] = 'other-run'
    path.write_text(json.dumps(payload), 'utf-8')
    with pytest.raises(ValueError, match='identity mismatch'):
        verify_descriptor(root, manifest(root), json.loads((root/'report.json').read_text('utf-8')))


def test_mismatched_report_digest_in_descriptor_is_detected(tmp_path):
    root = run_dir(tmp_path)
    path = root/'evidence.json'
    payload = json.loads(path.read_text('utf-8'))
    payload['digests']['report'] = 'b'*64
    path.write_text(json.dumps(payload), 'utf-8')
    with pytest.raises(ValueError, match='report digest mismatch'):
        verify_descriptor(root, manifest(root), json.loads((root/'report.json').read_text('utf-8')))


def test_missing_descriptor_is_not_tolerated_when_the_manifest_declares_it(tmp_path):
    root = run_dir(tmp_path)
    (root/'evidence.json').unlink()
    with pytest.raises(ValueError, match='Evidence integrity failure: evidence.json'):
        verify_run(root)


def test_legacy_run_without_the_descriptor_still_verifies(tmp_path):
    log = EventLog(tmp_path, 'run-1')
    log.append('run_started', input_hash='a'*64)
    legacy = report()
    del legacy['execution_id']
    finalize(tmp_path, legacy, load())
    document = manifest(tmp_path)
    document['evidence'] = [row for row in document['evidence']
                            if row['path'] != 'evidence.json']
    document.pop('evidence_descriptor', None)
    document.pop('execution_id', None)
    (tmp_path/'manifest.json').write_text(json.dumps(document), 'utf-8')
    (tmp_path/'evidence.json').unlink()
    log.append('run_completed', input_hash='a'*64,
               evidence=['report.json', 'manifest.json', 'proposals.json'])
    assert verify_run(tmp_path)['manifest'] == 'verified'
