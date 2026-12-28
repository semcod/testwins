import json
from pathlib import Path
from testwins.config import load
from testwins.gate import evaluate
from testwins.reporting import finalize

def data():
    return {'schema':'testwins.report/v1','run_id':'fixture','created':'2026-09-22T00:00:00Z','project':'p','tool_version':'0.1.0',
            'config_hash':'a'*64,'matrix':'chromium','environment':{},'snapshots':[],'occurrences':[],'checks':[],'run_gaps':[],
            'cells':[{'id':'chromium-desktop','browser':'chromium','device':'desktop','transport':'cdp','version':None,
                      'errors':[{'code':'TW-BROWSER-UNAVAILABLE'}],'observed_scenes':0,'expected_scenes':2}]}

def test_missing_browser_never_passes(tmp_path):
    r=data();finalize(tmp_path,r,load())
    assert r['coverage']['state']=='incomplete'
    assert r['cells'][0]['status']=='incomplete'
    assert '<error ' in (tmp_path/'junit.xml').read_text()
    assert json.loads((tmp_path/'manifest.json').read_text())['assessment']=='incomplete'

def test_bounded_crawl_error_not_full_coverage(tmp_path):
    r=data();r['cells'][0].update(errors=[],observed_scenes=2)
    r['run_gaps']=[{'kind':'crawl_failure'}];finalize(tmp_path,r,load())
    assert r['coverage']['state']=='incomplete'


def test_single_unverified_overlay_cannot_pass_without_repeatable_findings(tmp_path):
    from testwins.overlays import assess_overlays
    cfg=load();cfg['overlays']=[{'id':'menu','trigger':'#trigger','overlay':'#menu','background':['#behind']}]
    snapshot={}
    findings,allowed=assess_overlays(snapshot,cfg)
    assert findings and not allowed
    r=data();r['cells'][0].update(errors=[],observed_scenes=2)
    r['snapshots']=[{'meta':{'browser':'chromium','device':'desktop'},'gaps':snapshot['gaps']}]
    finalize(tmp_path,r,cfg)
    assert r['summary']['confirmed']==0
    assert r['gate']['status']=='incomplete'
    assert json.loads((tmp_path/'manifest.json').read_text())['assessment']=='incomplete'


def test_focused_fully_clipped_control_is_not_a_clean_visual_audit(tmp_path):
    r = data()
    r['cells'][0].update(errors=[], observed_scenes=2)
    r['snapshots'] = [{'meta': {'browser': 'chromium', 'device': 'desktop'},
                      'gaps': [{'kind': 'focused_clipped_control', 'selector': '#action'}]}]
    finalize(tmp_path, r, load())
    assert r['summary']['confirmed'] == 0
    assert r['coverage']['state'] == 'incomplete'
    assert r['gate']['status'] == 'incomplete'
    assert r['cells'][0]['scope_gaps'][0]['selector'] == '#action'


def test_single_repeat_with_visual_candidate_cannot_pass_silently(tmp_path):
    (tmp_path / 'a.png').write_bytes(b'\x89PNG\r\n\x1a\n')
    (tmp_path / 'a.json').write_text('{}')
    cfg = load()
    cfg['matrix'] = 'chromium'
    cfg['devices'] = {'desktop': cfg['devices']['desktop']}
    cfg['routes'] = []
    cfg['journeys'] = [{'id': 'flow', 'path': '/', 'steps': [{'id': 'open', 'action': 'wait'}]}]
    cfg['capture']['repeats'] = 1
    r = data()
    r['cells'][0].update(errors=[], observed_scenes=1, expected_scenes=1)
    r['checks'] = [{'cell': 'chromium-desktop', 'repeat': 1, 'scene': 'flow', 'step': 'open', 'status': 'passed'}]
    r['snapshots'] = [{
        'meta': {'browser': 'chromium', 'device': 'desktop', 'viewport_profile': {'width': 1280, 'height': 720}},
        'repeat': 1, 'gaps': [],
    }]
    r['occurrences'] = [{
        'fingerprint': 'fp-overflow', 'rule': 'TW-VIEWPORT-OVERFLOW', 'title': 'Overflow',
        'message': 'Horizontal overflow', 'selectors': ['body'], 'severity': 'high', 'stage': '/',
        'confidence': 0.9, 'cell': 'chromium-desktop', 'repeat': 1, 'evidence': ['a.png', 'a.json'],
        'rects': [{'x': 0, 'y': 0, 'width': 1500, 'height': 100}], 'details': {}, 'stable': True, 'candidate': False,
    }]
    finalize(tmp_path, r, cfg)
    assert r['summary']['confirmed'] == 0
    assert r['summary']['candidate'] == 1
    assert r['gate']['confirmation_possible'] is False
    assert r['gate']['status'] == 'incomplete'
    assert r['gate']['exit_code'] == 2
    assert 'visual_confirmation_impossible' in r['gate']['reasons']
    assert json.loads((tmp_path / 'manifest.json').read_text())['assessment'] == 'incomplete'
    assert 'confirmation_possible: false' in (tmp_path / 'REPORT.md').read_text()
    assert 'confirmation_possible: false' in (tmp_path / 'index.html').read_text()
    assert 'name="confirmation_possible" value="false"' in (tmp_path / 'junit.xml').read_text()


def test_single_repeat_without_candidates_marks_confirmation_impossible(tmp_path):
    cfg = load()
    cfg['matrix'] = 'chromium'
    cfg['devices'] = {'desktop': cfg['devices']['desktop']}
    cfg['routes'] = []
    cfg['journeys'] = [{'id': 'flow', 'path': '/', 'steps': [{'id': 'open', 'action': 'wait'}]}]
    cfg['capture']['repeats'] = 1
    r = data()
    r['cells'][0].update(errors=[], observed_scenes=1, expected_scenes=1)
    r['checks'] = [{'cell': 'chromium-desktop', 'repeat': 1, 'scene': 'flow', 'step': 'open', 'status': 'passed'}]
    r['snapshots'] = [{'meta': {'browser': 'chromium', 'device': 'desktop'}, 'repeat': 1, 'gaps': []}]
    finalize(tmp_path, r, cfg)
    assert r['summary']['confirmed'] == 0
    assert r['summary']['candidate'] == 0
    assert r['gate']['confirmation_possible'] is False
    assert r['gate']['status'] == 'passed'
    assert r['gate']['exit_code'] == 0
    assert 'confirmation_possible: false' in (tmp_path / 'REPORT.md').read_text()
    assert 'confirmation_possible: false' in (tmp_path / 'index.html').read_text()
    assert 'name="confirmation_possible" value="false"' in (tmp_path / 'junit.xml').read_text()


def test_mixed_cell_single_repeat_blocks_silent_pass_with_candidate():
    report = {
        'schema': 'testwins.report/v1',
        'app_revision': {'required': True, 'revision': 'rev-1'},
        'business_result': {'required': True, 'status': 'matched', 'fields': []},
        'cell_plan': ['cell-A', 'cell-B'],
        'cells': [{'id': 'cell-A', 'complete': True}, {'id': 'cell-B', 'complete': True}],
        'check_plan': [
            {'cell': 'cell-A', 'repeat': 1, 'scene': 'home', 'step': 'open'},
            {'cell': 'cell-A', 'repeat': 2, 'scene': 'home', 'step': 'open'},
            {'cell': 'cell-B', 'repeat': 1, 'scene': 'home', 'step': 'open'},
        ],
        'checks': [
            {'cell': 'cell-A', 'repeat': 1, 'scene': 'home', 'step': 'open', 'status': 'passed'},
            {'cell': 'cell-A', 'repeat': 2, 'scene': 'home', 'step': 'open', 'status': 'passed'},
            {'cell': 'cell-B', 'repeat': 1, 'scene': 'home', 'step': 'open', 'status': 'passed'},
        ],
        'coverage': {'state': 'complete'},
        'run_gaps': [],
        'summary': {'candidate': 1, 'confirmed': 0, 'suppressed': 0},
        'snapshots': [{'cell': 'cell-B', 'repeat': 1, 'scene': 'home', 'step': 'open'}],
    }
    result = evaluate(report)
    assert result['confirmation_possible'] is False
    assert result['status'] == 'incomplete'
    assert result['exit_code'] == 2
    assert 'visual_confirmation_impossible' in result['reasons']


def test_lone_repeat_index_2_is_not_two_observations():
    report = {
        'schema': 'testwins.report/v1',
        'app_revision': {'required': True, 'revision': 'rev-1'},
        'business_result': {'required': True, 'status': 'matched', 'fields': []},
        'cell_plan': ['chromium-desktop'],
        'cells': [{'id': 'chromium-desktop', 'complete': True}],
        'check_plan': [{'cell': 'chromium-desktop', 'repeat': 2, 'scene': 'home', 'step': 'open'}],
        'checks': [{'cell': 'chromium-desktop', 'repeat': 2, 'scene': 'home', 'step': 'open', 'status': 'passed'}],
        'coverage': {'state': 'complete'},
        'run_gaps': [],
        'summary': {'candidate': 1, 'confirmed': 0, 'suppressed': 0},
        'snapshots': [{'meta': {'browser': 'chromium', 'device': 'desktop'}, 'repeat': 2}],
    }
    result = evaluate(report)
    assert result['confirmation_possible'] is False
    assert result['status'] == 'incomplete'
    assert result['exit_code'] == 2
    assert 'visual_confirmation_impossible' in result['reasons']
