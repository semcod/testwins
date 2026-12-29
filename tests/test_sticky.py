import copy

import pytest

from testwins.config import load, validate
from testwins.observation import assess_stability
from testwins.sticky import assess_sticky_regions, scoped_regions

CONTRACT = {'id': 'toolbar', 'selector': '#toolbar', 'content': '#content'}


@pytest.mark.parametrize('change', [
    {'id': '../x'}, {'content': ''}, {'selector': None}, {'frame': 'unknown'},
    {'frame': None}, {'ignore_headings': True},
])
def test_invalid_sticky_config_cannot_authorize_coverage(change):
    cfg = load(); cfg['sticky_regions'] = [dict(CONTRACT, **change)]
    with pytest.raises(ValueError): validate(cfg)


def test_contract_ids_and_count_are_bounded():
    cfg = load(); cfg['sticky_regions'] = [CONTRACT, CONTRACT]
    with pytest.raises(ValueError): validate(cfg)
    cfg['sticky_regions'] = [dict(CONTRACT, id=f'x{i}') for i in range(17)]
    with pytest.raises(ValueError): validate(cfg)


def test_scope_and_missing_evidence_fail_closed():
    cfg = load(); cfg['frames'] = [{'id': 'guide', 'selector': 'iframe'}]
    cfg['sticky_regions'] = [CONTRACT, dict(CONTRACT, id='child', frame='guide')]
    validate(cfg)
    assert scoped_regions(cfg, {'kind': 'root'}) == [CONTRACT]
    snap = {'scope': {'kind': 'frame', 'id': 'guide'}}
    findings, hidden = assess_sticky_regions(snap, cfg)
    assert not hidden and findings[0]['rule'] == 'TW-STICKY-CONTRACT'
    assert snap['gaps'][0]['contract'] == 'child'


def test_evidence_changes_invalidate_observation():
    before = {'nodes': [], 'texts': [], 'sticky_regions': [{'id': 'toolbar', 'state': 'active', 'coverage': [1]}]}
    after = copy.deepcopy(before); after['sticky_regions'][0]['coverage'] = []
    assert assess_stability(before, after)['state'] is False


def test_unstable_or_mismatched_range_is_never_hidden():
    text = {'selector': '#old', 'rect': {'x': 0}, 'protectedFromSticky': False}
    evidence = dict(CONTRACT, state='active', coverage=[{'text_index': 0, 'selector': '#old', 'rect': {'x': 0}, 'hit_samples': 5}])
    snap = {'texts': [text], 'sticky_regions': [evidence], 'stable': False}
    assert assess_sticky_regions(snap, {'sticky_regions': [CONTRACT]})[1] == set()
    snap['stable'] = True; text['rect'] = {'x': 1}
    assert assess_sticky_regions(snap, {'sticky_regions': [CONTRACT]})[1] == set()


def test_report_exposes_coverage_separately():
    from testwins.reporting import sticky_text
    text = sticky_text({'sticky_observations': [
        {'state': 'active', 'stable': True, 'coverage': [{}, {}]},
        {'state': 'active', 'stable': False, 'coverage': [{}]},
        {'state': 'invalid', 'stable': True, 'coverage': []}]})
    assert '2 stable text-range observations' in text and '1 unverified' in text


@pytest.mark.parametrize('change', [
    {'devices': []},
    {'devices': ['unknown']},
    {'devices': ['desktop', 'desktop']},
    {'devices': 'desktop'},
    {'allow_partial': 'yes'},
    {'allow_controls': 1},
])
def test_invalid_sticky_opt_in_fields_rejected(change):
    cfg = load()
    cfg['sticky_regions'] = [dict(CONTRACT, **change)]
    with pytest.raises(ValueError):
        validate(cfg)


def test_responsive_device_scoping_and_opt_in_partial_controls():
    from testwins.sticky import assess_sticky_coverage
    cfg = load()
    contract = dict(CONTRACT, devices=['desktop'], allow_partial=True, allow_controls=True)
    cfg['sticky_regions'] = [contract]
    validate(cfg)
    assert scoped_regions(cfg, {'kind': 'root'}, device='desktop') == [contract]
    assert scoped_regions(cfg, {'kind': 'root'}, device='mobile') == []

    snap = {
        'scope': {'kind': 'root'},
        'device': 'desktop',
        'stable': True,
        'texts': [
            {'selector': '#old', 'rect': {'x': 0}, 'protectedFromSticky': False, 'protectedStickyCore': False},
            {'selector': '#h2', 'rect': {'x': 0}, 'protectedFromSticky': True, 'protectedStickyCore': True},
            {'selector': '#btn', 'rect': {'x': 0}, 'protectedFromSticky': True, 'protectedStickyCore': False},
        ],
        'nodes': [
            {'selector': '#btn', 'interactive': True, 'focused': False, 'covering': ['#toolbar'], 'occluded': 3},
        ],
        'sticky_regions': [{
            'id': 'toolbar',
            'selector': '#toolbar',
            'content': '#content',
            'header': '#toolbar',
            'state': 'active',
            'coverage': [
                {'text_index': 0, 'selector': '#old', 'rect': {'x': 0}, 'hit_samples': 5, 'partial': True},
                {'text_index': 1, 'selector': '#h2', 'rect': {'x': 0}, 'hit_samples': 5, 'partial': True, 'from_control': True},
                {'text_index': 2, 'selector': '#btn', 'rect': {'x': 0}, 'hit_samples': 5, 'partial': True, 'from_control': True},
            ],
            'control_coverage': [
                {'node_index': 0, 'selector': '#btn', 'covering': ['#toolbar'], 'occluded': 3},
            ],
        }],
    }
    res = assess_sticky_coverage(snap, cfg)
    assert res['partial_text_headers'] == {0: {'#toolbar'}, 2: {'#toolbar'}}
    assert 1 not in res['partial_text_headers']
    assert res['control_coverage'] == {'#btn': [{'covering': ['#toolbar'], 'occluded': 3}]}

    # Without opt-in flags, partial and control coverage are ignored.
    strict_cfg = load()
    strict_cfg['sticky_regions'] = [dict(CONTRACT, devices=['desktop'])]
    strict_res = assess_sticky_coverage(snap, strict_cfg)
    assert strict_res['partial_text_headers'] == {}
    assert strict_res['control_coverage'] == {}
    assert strict_res['hidden_text'] == set()

    # Mobile device skips the desktop-only contract without emitting TW-STICKY-CONTRACT.
    mobile_res = assess_sticky_coverage({'scope': {'kind': 'root'}, 'device': 'mobile'}, cfg)
    assert mobile_res['findings'] == []
