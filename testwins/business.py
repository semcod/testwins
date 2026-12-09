"""Declared business results extracted from collected evidence.

The application is never re-run and no page JavaScript is injected. A declared
selector is read from the `texts` and `content_blocks` a snapshot already
recorded, so the exported value is exactly what the comparison used. Snapshot
text is truncated (160/240 characters), and a value that is absent, ambiguous or
different between cells is reported as such instead of being guessed.
"""
from __future__ import annotations
import json
from pathlib import Path
from typing import Any
from .util import confined, digest

STATUSES = ('complete', 'mismatch', 'missing', 'conflict', 'skipped')
ID = r'[a-z][a-z0-9_-]{0,63}'
STAGE = r'[a-z][a-z0-9_-]{0,63}(--[a-z0-9_-]{1,64})?'


def normalize(value: str) -> str:
    """Whitespace is layout, not business data; nothing else is rewritten."""
    return ' '.join(value.split())


def validate_business_result(cfg: dict) -> None:
    import re
    spec = cfg['business_result']
    if type(spec['required']) is not bool:
        raise ValueError('business_result.required must be boolean')
    fields = spec['fields']
    if not isinstance(fields, list) or len(fields) > 50:
        raise ValueError('business_result.fields must be a list of at most 50 entries')
    seen = set()
    for field in fields:
        if not isinstance(field, dict) or set(field) - {'id', 'selector', 'stage', 'expect'}:
            raise ValueError('business_result field has unknown keys')
        name = field.get('id')
        if not isinstance(name, str) or not re.fullmatch(ID, name) or name in seen:
            raise ValueError('business_result ids must be unique safe identifiers')
        seen.add(name)
        selector = field.get('selector')
        if not isinstance(selector, str) or not selector.strip() or len(selector) > 300:
            raise ValueError('business_result selector must be a non-empty selector up to 300 chars')
        if any(ord(char) < 32 for char in selector):
            raise ValueError('business_result selector must not contain control characters')
        if 'stage' in field and (not isinstance(field['stage'], str)
                                 or not re.fullmatch(STAGE, field['stage'])):
            raise ValueError('business_result stage must be a route or route--step id')
        if 'expect' in field:
            expected = field['expect']
            if not isinstance(expected, str) or not expected.strip() or len(expected) > 200:
                raise ValueError('business_result expect must be a non-empty string up to 200 chars')
    if spec['required'] and not fields:
        raise ValueError('business_result.required needs at least one declared field')


def _snapshot_text(snapshot: dict, selector: str) -> tuple[str | None, int]:
    """Distinct normalized texts an exact selector produced in one snapshot."""
    found = []
    for collection in ('texts', 'content_blocks'):
        for entry in snapshot.get(collection) or []:
            if not isinstance(entry, dict) or entry.get('selector') != selector:
                continue
            text = entry.get('text')
            if isinstance(text, str) and text.strip():
                value = normalize(text)
                if value not in found:
                    found.append(value)
    if not found:
        return None, 0
    # One selector with two different texts in one snapshot is ambiguous, not a value.
    return (found[0] if len(found) == 1 else None), len(found)


def _stage_snapshots(data: dict, stage: str | None) -> list[dict]:
    stable = [row for row in data.get('snapshots') or []
              if row.get('stable') and isinstance(row.get('meta'), dict)
              and (stage is None or row['meta'].get('stage') == stage)]
    if stage is not None:
        return stable
    # Without a declared stage, every cell contributes its last stable observation.
    latest: dict[tuple, dict] = {}
    for row in stable:
        latest[(row['meta'].get('browser'), row['meta'].get('device'))] = row
    return list(latest.values())


def _read(root: Path, row: dict) -> dict | None:
    relative = row.get('data')
    if not isinstance(relative, str):
        return None
    try:
        path = confined(root, relative)
    except ValueError:
        return None
    if not path.is_file():
        return None
    try:
        snapshot = json.loads(path.read_text('utf-8'))
    except (OSError, ValueError):
        return None
    return snapshot if isinstance(snapshot, dict) else None


def assess(root: Path, data: dict, cfg: dict) -> dict:
    """Classify every declared business field from evidence already on disk."""
    spec = cfg['business_result']
    result: dict[str, Any] = {'required': spec['required'], 'status': 'skipped',
                              'fields': [], 'digest': None}
    if not spec['fields']:
        return result
    conflicts = False
    missing = False
    mismatched = False
    for field in spec['fields']:
        rows = _stage_snapshots(data, field.get('stage'))
        observed: dict[str, Any] = {}
        ambiguous = False
        for row in rows:
            snapshot = _read(root, row)
            if snapshot is None:
                continue
            cell = f"{row['meta'].get('browser')}-{row['meta'].get('device')}"
            value, matches = _snapshot_text(snapshot, field['selector'])
            if matches > 1:
                ambiguous = True
                observed[cell] = {'state': 'ambiguous', 'matches': matches}
            elif value is not None:
                observed[cell] = {'state': 'observed', 'value': value}
        values = sorted({row['value'] for row in observed.values() if row['state'] == 'observed'})
        entry: dict[str, Any] = {'id': field['id'], 'selector': field['selector'],
                                 'stage': field.get('stage'), 'value': None,
                                 'sha256': None, 'matched': None}
        if ambiguous or len(values) > 1:
            entry['status'] = 'conflict'
            entry['observed'] = observed
            conflicts = True
        elif not values:
            entry['status'] = 'missing'
            missing = True
        else:
            entry['value'] = values[0]
            entry['sha256'] = digest(values[0])
            entry['status'] = 'complete'
            if 'expect' in field:
                entry['matched'] = normalize(field['expect']) == values[0]
                if not entry['matched']:
                    entry['status'] = 'mismatch'
                    mismatched = True
        result['fields'].append(entry)
    result['status'] = ('conflict' if conflicts else 'missing' if missing
                        else 'mismatch' if mismatched else 'complete')
    result['digest'] = digest({'v': 1, 'fields': {row['id']: row['sha256'] or row['status']
                                                  for row in result['fields']}})
    return result
