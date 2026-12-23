"""One declared scenario compiled into the interface contracts Testwins already runs.

The shared scenario does not introduce a fourth executor: each step carries the
native body for WEB, CLI or API, and the compiler wraps it into the document the
existing validator and runner already accept. Everything here is deterministic
and side-effect free except `dispatch`, which only writes the compiled files.

A scenario id is the stable key a consumer groups receipts by; it is not an
execution id and grants no authority.
"""
from __future__ import annotations
import argparse
import copy
import json
import re
from pathlib import Path
from typing import Any
import yaml
from .util import atomic_json

SCENARIO = 'testwins.scenario/v1'
PLAN = 'testwins.scenario-plan/v1'
ID = r'[a-z][a-z0-9_-]{0,63}'
INTERFACES = ('web', 'cli', 'api')
WEB_KEYS = {'path', 'action', 'selector', 'value', 'key', 'expect', 'allow_mutation', 'ux', 'frame'}
CLI_KEYS = {'command', 'args', 'cwd', 'steps', 'expected_exit_code', 'timeout_seconds',
            'step_timeout_ms', 'cols', 'rows', 'color', 'max_output_bytes', 'templates'}
API_KEYS = {'path', 'method', 'body', 'allow_mutation', 'expect'}
STEP_KEYS = {'id', *INTERFACES}


def _ident(value: Any, label: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(ID, value):
        raise ValueError(f'{label} must be a stable lowercase identifier')
    return value


def validate(scenario: Any) -> dict:
    """Closed shape only; every compiled artifact is then checked by its own parser."""
    if not isinstance(scenario, dict) or set(scenario) != {'schema', 'id', 'steps'}:
        raise ValueError('scenario requires exactly schema, id and steps')
    if scenario['schema'] != SCENARIO:
        raise ValueError(f"unsupported scenario schema {scenario['schema']!r}")
    _ident(scenario['id'], 'scenario id')
    steps = scenario['steps']
    if not isinstance(steps, list) or not 1 <= len(steps) <= 100:
        raise ValueError('scenario requires 1..100 steps')
    seen = set()
    for index, step in enumerate(steps):
        if not isinstance(step, dict) or not set(step) <= STEP_KEYS:
            raise ValueError(f'step[{index}] has unknown keys')
        name = _ident(step.get('id'), f'step[{index}] id')
        if name in seen:
            raise ValueError(f'duplicated step id {name!r}')
        seen.add(name)
        declared = [key for key in INTERFACES if key in step]
        if not declared:
            raise ValueError(f'step {name!r} declares no interface')
        if 'web' in step:
            body = step['web']
            if not isinstance(body, dict) or set(body) - WEB_KEYS:
                raise ValueError(f'step {name!r} web body has unknown keys')
            if 'path' in body and (not isinstance(body['path'], str)
                                   or not body['path'].startswith('/')):
                raise ValueError(f'step {name!r} web path must start with /')
        if 'cli' in step:
            body = step['cli']
            if not isinstance(body, dict) or set(body) - CLI_KEYS:
                raise ValueError(f'step {name!r} cli body has unknown keys')
            command = body.get('command')
            if not isinstance(command, list) or not command or not all(
                    isinstance(part, str) and part for part in command):
                raise ValueError(f'step {name!r} cli command must be a non-empty argv list')
            if not isinstance(body.get('steps'), list) or not body['steps']:
                raise ValueError(f'step {name!r} cli steps must be a non-empty list')
        if 'api' in step:
            body = step['api']
            if not isinstance(body, dict) or set(body) - API_KEYS:
                raise ValueError(f'step {name!r} api body has unknown keys')
            if not isinstance(body.get('path'), str):
                raise ValueError(f'step {name!r} api path is required')
    return scenario


def load(path: Path) -> dict:
    if path.stat().st_size > 1_000_000:
        raise ValueError('scenario file too large')
    return validate(yaml.safe_load(path.read_text('utf-8')))


def compile_web(scenario: dict) -> dict:
    """A runnable config whose single journey replays the declared web steps."""
    from .config import DEFAULT, validate as validate_config
    steps = []
    entry = '/'
    for step in scenario['steps']:
        body = step.get('web')
        if body is None:
            continue
        body = dict(body)
        if 'path' in body:
            entry = body.pop('path')
        steps.append({'id': step['id'], **body})
    if not steps:
        return {}
    cfg = copy.deepcopy(DEFAULT)
    cfg['project'] = scenario['id']
    cfg['routes'] = []
    cfg['journeys'] = [{'id': scenario['id'], 'path': entry, 'steps': steps}]
    # The native validator owns step semantics: a web step without `expect` fails here.
    return validate_config(cfg)


def compile_cli(scenario: dict) -> list[dict]:
    """One terminal task per declared cli step, accepted by the native task validator."""
    from .tasks import validate_task
    tasks = []
    for step in scenario['steps']:
        body = step.get('cli')
        if body is None:
            continue
        task_id = f"{scenario['id']}-{step['id']}"
        if len(task_id) > 64:
            raise ValueError('cli task id exceeds 64 characters; shorten scenario or step id')
        tasks.append(validate_task({'schema': 'testwins.task/v1', 'id': task_id,
                                    'backend': 'terminal', **dict(body)}))
    ids = [task['id'] for task in tasks]
    if len(set(ids)) != len(ids):
        raise ValueError('compiled cli task ids collide')
    return tasks


def compile_api(scenario: dict, base_url: str) -> dict:
    """One HTTP suite whose request ids are the scenario step ids."""
    from .util import origin
    requests = []
    for step in scenario['steps']:
        body = step.get('api')
        if body is None:
            continue
        requests.append({'id': step['id'], **dict(body)})
    if not requests:
        return {}
    origin(base_url)
    return {'schema': 'testwins.api/v1', 'id': scenario['id'], 'base_url': base_url,
            'requests': requests}


def plan(scenario: dict, base_url: str | None = None) -> dict:
    """Deterministic inventory of what one scenario contributes to each interface."""
    units = []
    for step in scenario['steps']:
        declared = [name for name in INTERFACES if name in step]
        units.append({'step': step['id'], 'interfaces': declared})
    declared = [name for name in INTERFACES if any(name in step for step in scenario['steps'])]
    artifacts = {'web': 'web.yaml' if 'web' in declared else None,
                 'cli': [f"cli-{step['id']}.yaml" for step in scenario['steps'] if 'cli' in step],
                 'api': 'api.yaml' if 'api' in declared else None}
    return {'schema': PLAN, 'scenario': scenario['id'], 'base_url': base_url,
            'interfaces': declared, 'steps': units, 'artifacts': artifacts,
            'note': 'A scenario id groups receipts; it is not an execution id.'}


def _dump(path: Path, document: Any) -> None:
    path.write_text(yaml.safe_dump(document, allow_unicode=True, sort_keys=True), 'utf-8')


def dispatch(args: argparse.Namespace) -> int:
    """Validate, or compile into the native documents plus a plan."""
    scenario = load(args.scenario)
    if args.action == 'validate':
        print(json.dumps({'valid': True, 'scenario': scenario['id'],
                          'interfaces': plan(scenario)['interfaces']}))
        return 0
    from .api_contracts import load as load_api
    web = compile_web(scenario)
    cli = compile_cli(scenario)
    api = compile_api(scenario, args.base_url)
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    written: dict[str, Any] = {'web': None, 'cli': [], 'api': None}
    if web:
        _dump(output/'web.yaml', web)
        written['web'] = str(output/'web.yaml')
    for task in cli:
        path = output/f"cli-{task['id']}.yaml"
        _dump(path, task)
        written['cli'].append(str(path))
    if api:
        # The native loader owns the API contract; it runs on the written file.
        path = output/'api.yaml'
        _dump(path, api)
        load_api(path)
        written['api'] = str(path)
    document = dict(plan(scenario, args.base_url or None))
    document['written'] = written
    atomic_json(output/'plan.json', document)
    print(json.dumps({'scenario': scenario['id'], 'interfaces': document['interfaces'],
                      'output': str(output), 'written': written}))
    return 0
