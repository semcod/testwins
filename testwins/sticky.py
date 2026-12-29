"""Explicit, surface-scoped contracts for content scrolled behind opaque headers."""
import re

from .model import Finding

_STICKY_KEYS = {'id', 'selector', 'content', 'frame', 'devices', 'allow_partial', 'allow_controls'}


def validate_sticky_regions(cfg):
    from .config import closed
    regions = cfg.get('sticky_regions', [])
    if not isinstance(regions, list) or len(regions) > 16:
        raise ValueError('sticky_regions must be a list of at most 16 contracts')
    ids = set()
    frames = {f['id'] for f in cfg.get('frames', [])}
    configured_devices = set(cfg.get('devices', {}))
    for region in regions:
        closed(region, _STICKY_KEYS, 'sticky region')
        ident = region.get('id')
        if not isinstance(ident, str) or not re.fullmatch(r'[a-z][a-z0-9_-]{0,63}', ident) or ident in ids:
            raise ValueError('sticky region ids must be unique safe identifiers')
        ids.add(ident)
        for key in ('selector', 'content'):
            if not isinstance(region.get(key), str) or not region[key].strip() or len(region[key]) > 500:
                raise ValueError('sticky region selectors must be nonempty (max 500 characters)')
        if 'frame' in region and (not isinstance(region['frame'], str) or region['frame'] not in frames):
            raise ValueError('sticky region frame must reference a configured frame')
        if 'devices' in region:
            devices = region['devices']
            if (not isinstance(devices, list) or not devices
                    or not all(isinstance(d, str) and d in configured_devices for d in devices)
                    or len(set(devices)) != len(devices)):
                raise ValueError('sticky region devices must be a non-empty list of unique configured devices')
        for flag in ('allow_partial', 'allow_controls'):
            if flag in region and type(region[flag]) is not bool:
                raise ValueError(f'sticky region {flag} must be boolean')


def scoped_regions(cfg, scope, device=None):
    frame = scope.get('id') if scope.get('kind') == 'frame' else None
    result = []
    for region in cfg.get('sticky_regions', []):
        if region.get('frame') != frame:
            continue
        if device is not None and 'devices' in region and device not in region['devices']:
            continue
        result.append(region)
    return result


def assess_sticky_coverage(snapshot, cfg, *, device=None):
    """Assess declared sticky contracts and return verified text/control exclusions."""
    dev = device if device is not None else snapshot.get('device') or snapshot.get('meta', {}).get('device')
    findings = []
    hidden_text = set()
    partial_text_headers: dict[int, set[str]] = {}
    control_coverage: dict[str, list[dict]] = {}
    nodes = snapshot.get('nodes', [])

    for contract in scoped_regions(cfg, snapshot.get('scope', {}), device=dev):
        matches = [r for r in snapshot.get('sticky_regions', []) if r.get('id') == contract['id']]
        evidence = matches[0] if len(matches) == 1 else None
        valid = (evidence and evidence.get('state') in ('active', 'inactive')
                 and evidence.get('selector') == contract['selector']
                 and evidence.get('content') == contract['content'])
        if not valid:
            gap = {'kind': 'sticky_contract', 'contract': contract['id'],
                   'reason': 'Declared opaque sticky region could not be verified.'}
            if gap not in snapshot.setdefault('gaps', []):
                snapshot['gaps'].append(gap)
            findings.append(Finding(
                'TW-STICKY-CONTRACT', 'Unverified sticky region',
                gap['reason'], [contract['selector'], contract['content']], [], 'high', .99,
                details={'contract': contract['id'],
                         'errors': (evidence or {}).get('errors', ['missing observation'])}).to_dict())
            continue

        if evidence['state'] != 'active' or snapshot.get('stable') is False:
            continue

        header_sel = evidence.get('header')
        allow_partial = bool(contract.get('allow_partial', False))
        allow_controls = bool(contract.get('allow_controls', False))

        for coverage in evidence.get('coverage', []):
            index = coverage.get('text_index')
            if type(index) is not int or not 0 <= index < len(snapshot['texts']):
                continue
            text = snapshot['texts'][index]
            if (coverage.get('selector') != text['selector']
                    or coverage.get('rect') != text['rect']
                    or coverage.get('hit_samples') != 5):
                continue
            if text.get('protectedStickyCore', False):
                continue
            if not allow_controls:
                if text.get('protectedFromSticky', True) is not False:
                    continue
            else:
                is_unprotected = text.get('protectedFromSticky', True) is False
                is_eligible_control = (
                    text.get('protectedFromSticky') is True
                    and text.get('protectedStickyCore', True) is False
                    and coverage.get('from_control') is True
                )
                if not (is_unprotected or is_eligible_control):
                    continue

            if coverage.get('partial') is True:
                if allow_partial and isinstance(header_sel, str) and header_sel:
                    partial_text_headers.setdefault(index, set()).add(header_sel)
            else:
                hidden_text.add(index)

        if allow_controls and isinstance(header_sel, str) and header_sel:
            for cc in evidence.get('control_coverage', []):
                n_idx = cc.get('node_index')
                if type(n_idx) is not int or not 0 <= n_idx < len(nodes):
                    continue
                node = nodes[n_idx]
                if (node.get('interactive') is not True
                        or node.get('focused')
                        or cc.get('selector') != node['selector']
                        or cc.get('covering') != node.get('covering', [])
                        or cc.get('occluded') != node.get('occluded', 0)
                        or cc.get('occluded', 0) <= 0
                        or not cc.get('covering')):
                    continue
                control_coverage.setdefault(node['selector'], []).append({
                    'covering': list(cc['covering']),
                    'occluded': cc['occluded'],
                })

    return {
        'findings': findings,
        'hidden_text': hidden_text,
        'partial_text_headers': partial_text_headers,
        'control_coverage': control_coverage,
    }


def assess_sticky_regions(snapshot, cfg):
    """Backward-compatible wrapper returning (findings, hidden_text)."""
    result = assess_sticky_coverage(snapshot, cfg)
    return result['findings'], result['hidden_text']
