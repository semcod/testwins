"""Reference VUI transcripts and their comparison.

A voice interface cannot be judged by a screenshot: the evidence is a transcript
of turns. This module validates a declared transcript, compares it with a
reference and reports the exact turn and field that differs. It never calls an
ASR or TTS engine and never claims speech quality: a matched transcript means the
recorded text matched, not that recognition was good or the audio was audible.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any, Iterable, Mapping

TRANSCRIPT = 'testwins.vui-transcript/v1'
REPORT = 'testwins.vui-report/v1'
ROLES = ('user', 'system')
STATUSES = ('match', 'mismatch', 'incomplete')
MAX_TURNS = 500
MAX_TEXT = 4000
ID = re.compile(r'[a-z][a-z0-9_-]{0,63}')


class VuiSchemaError(ValueError):
    """A transcript or report does not match the declared schema."""


def normalize(text: str) -> str:
    """Whitespace and letter case are not speech content; nothing else is rewritten."""
    return ' '.join(str(text).split()).casefold()


def validate_transcript(document: Any) -> dict:
    if not isinstance(document, Mapping) or set(document) != {'schema', 'id', 'turns'}:
        raise VuiSchemaError('transcript requires exactly schema, id and turns')
    if document['schema'] != TRANSCRIPT:
        raise VuiSchemaError(f"unsupported transcript schema {document['schema']!r}")
    identifier = document['id']
    if not isinstance(identifier, str) or not ID.fullmatch(identifier):
        raise VuiSchemaError('transcript id must be a stable lowercase identifier')
    turns = document['turns']
    if not isinstance(turns, list) or not 1 <= len(turns) <= MAX_TURNS:
        raise VuiSchemaError(f'transcript requires 1..{MAX_TURNS} turns')
    for index, turn in enumerate(turns):
        if not isinstance(turn, Mapping) or set(turn) - {'role', 'text'} or not {'role', 'text'} <= set(turn):
            raise VuiSchemaError(f'turn[{index}] requires exactly role and text')
        if turn['role'] not in ROLES:
            raise VuiSchemaError(f'turn[{index}] role must be one of {", ".join(ROLES)}')
        text = turn['text']
        if not isinstance(text, str) or not text.strip():
            raise VuiSchemaError(f'turn[{index}] needs non-empty text')
        if len(text) > MAX_TEXT:
            raise VuiSchemaError(f'turn[{index}] text exceeds {MAX_TEXT} characters')
    return document


def load_transcript(path: Path) -> dict:
    if path.stat().st_size > 1_000_000:
        raise VuiSchemaError('transcript file is too large')
    return validate_transcript(json.loads(path.read_text('utf-8')))


def digest_turns(turns: Iterable[Mapping[str, Any]]) -> str:
    payload = json.dumps([[turn['role'], normalize(turn['text'])] for turn in turns],
                         ensure_ascii=False, separators=(',', ':'))
    return hashlib.sha256(payload.encode('utf-8')).hexdigest()


def _selected(turns: list[dict], roles: tuple[str, ...]) -> list[dict]:
    return [turn for turn in turns if turn['role'] in roles]


def compare(reference: dict, observed: dict, *, roles: Iterable[str] = ROLES,
            ordered: bool = True) -> dict:
    """Compare a reference transcript with an observed one, turn by turn."""
    validate_transcript(reference)
    validate_transcript(observed)
    chosen = tuple(role for role in ROLES if role in set(roles))
    if not chosen:
        raise VuiSchemaError('at least one comparable role is required')
    expected = _selected(reference['turns'], chosen)
    actual = _selected(observed['turns'], chosen)
    report: dict[str, Any] = {
        'schema': REPORT, 'id': reference['id'], 'roles': list(chosen),
        'ordered': ordered, 'status': 'match', 'differences': [],
        'reference_digest': digest_turns(expected), 'observed_digest': digest_turns(actual),
        'reference_turns': len(expected), 'observed_turns': len(actual),
    }
    if not expected or not actual:
        report['status'] = 'incomplete'
        report['reasons'] = ['empty comparable transcript']
        return report
    if ordered:
        for index in range(max(len(expected), len(actual))):
            left = expected[index] if index < len(expected) else None
            right = actual[index] if index < len(actual) else None
            if left is None:
                report['differences'].append({'turn': index, 'issue': 'extra',
                                              'role': right['role'], 'actual': right['text']})
            elif right is None:
                report['differences'].append({'turn': index, 'issue': 'missing',
                                              'role': left['role'], 'expected': left['text']})
            elif left['role'] != right['role']:
                report['differences'].append({'turn': index, 'field': 'role',
                                              'expected': left['role'], 'actual': right['role']})
            elif normalize(left['text']) != normalize(right['text']):
                report['differences'].append({'turn': index, 'field': 'text',
                                              'expected': left['text'], 'actual': right['text']})
    else:
        remaining = list(actual)
        for index, turn in enumerate(expected):
            match = next((row for row in remaining
                          if row['role'] == turn['role']
                          and normalize(row['text']) == normalize(turn['text'])), None)
            if match is None:
                report['differences'].append({'turn': index, 'issue': 'missing',
                                              'role': turn['role'], 'expected': turn['text']})
            else:
                remaining.remove(match)
        for row in remaining:
            report['differences'].append({'turn': len(expected), 'issue': 'extra',
                                          'role': row['role'], 'actual': row['text']})
    if report['differences']:
        report['status'] = 'mismatch'
    return report


def exit_code(report: dict) -> int:
    return {'match': 0, 'mismatch': 1, 'incomplete': 2}[report['status']]


def summarize(report: dict) -> str:
    lines = [f"{report['id']}: {report['status']} "
             f"({report['reference_turns']} reference / {report['observed_turns']} observed "
             f"turns, roles {', '.join(report['roles'])})"]
    for reason in report.get('reasons', []):
        lines.append(f"  incomplete: {reason}")
    for difference in report['differences']:
        where = f"turn {difference['turn']}"
        if difference.get('issue'):
            lines.append(f"  {where}: {difference['issue']} {difference['role']} turn")
        else:
            lines.append(f"  {where} {difference['field']}: expected "
                         f"{difference['expected']!r}, got {difference['actual']!r}")
    return '\n'.join(lines)

def write_report(root: Path, report: dict) -> Path:
    """Persist the comparison so a receipt can quote it; the input transcripts stay untouched."""
    from .util import atomic_json
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    atomic_json(root/'report.json', report)
    return root/'report.json'


def dispatch(args: argparse.Namespace) -> int:
    """CLI entry: compare two declared transcripts and print or persist the report."""
    reference = load_transcript(args.reference)
    observed = load_transcript(args.observed)
    roles = tuple(role.strip() for role in args.roles.split(',') if role.strip())
    report = compare(reference, observed, roles=roles, ordered=not args.unordered)
    if args.out:
        write_report(args.out, report)
    print(json.dumps(report, indent=2, ensure_ascii=False) if args.json else summarize(report))
    return exit_code(report)
