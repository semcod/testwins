import json
from pathlib import Path

import pytest
import yaml

from testwins import shared_scenario as shared
from testwins.config import validate as validate_config
from testwins.tasks import validate_task


def scenario(**over):
    value = {
        'schema': 'testwins.scenario/v1',
        'id': 'cart-total',
        'steps': [
            {'id': 'open-cart',
             'web': {'path': '/cart', 'action': 'assert',
                     'selector': '#total', 'expect': {'kind': 'visible', 'selector': '#total'}},
             'cli': {'command': ['python', '-m', 'demo', 'cart'],
                     'steps': [{'action': 'expect', 'value': 'Total:'},
                               {'action': 'eof'}]},
             'api': {'path': '/v1/cart', 'expect': {'status': 200,
                                                    'json_min_length': {'/items': 1}}}},
        ],
    }
    value.update(over)
    return value


# --- validation ----------------------------------------------------------

@pytest.mark.parametrize('payload', [
    None, [], {'schema': 'testwins.scenario/v1', 'id': 'x'},
    dict(scenario(), extra='x'),
])
def test_unknown_or_incomplete_documents_are_rejected(payload):
    with pytest.raises(ValueError):
        shared.validate(payload)


def test_unsupported_schema_is_rejected():
    with pytest.raises(ValueError, match='unsupported scenario schema'):
        shared.validate(dict(scenario(), schema='testwins.scenario/v2'))


@pytest.mark.parametrize('name', ['Cart', '1cart', 'cart total', 'x'*65])
def test_unsafe_scenario_ids_are_rejected(name):
    with pytest.raises(ValueError, match='scenario id'):
        shared.validate(scenario(id=name))


def test_duplicated_step_ids_are_rejected():
    step = dict(scenario()['steps'][0])
    with pytest.raises(ValueError, match='duplicated step id'):
        shared.validate(scenario(steps=[step, step]))


def test_step_without_interface_is_rejected():
    with pytest.raises(ValueError, match='declares no interface'):
        shared.validate(scenario(steps=[{'id': 'noop'}]))


def test_step_with_unknown_key_is_rejected():
    with pytest.raises(ValueError, match='unknown keys'):
        shared.validate(scenario(steps=[{'id': 'x', 'web': {'action': 'assert'}, 'vui': {}}]))


def test_unknown_web_key_is_rejected():
    with pytest.raises(ValueError, match='web body has unknown keys'):
        shared.validate(scenario(steps=[{'id': 'x', 'web': {'action': 'assert', 'js': 'x'}}]))


def test_web_path_must_be_absolute():
    with pytest.raises(ValueError, match='web path must start with /'):
        shared.validate(scenario(steps=[{'id': 'x', 'web': {'path': 'cart', 'action': 'assert'}}]))


def test_cli_command_must_be_an_argv_list():
    with pytest.raises(ValueError, match='cli command'):
        shared.validate(scenario(steps=[{'id': 'x', 'cli': {'command': 'python demo',
                                                            'steps': [{'action': 'eof'}]}}]))


def test_cli_steps_are_required():
    with pytest.raises(ValueError, match='cli steps'):
        shared.validate(scenario(steps=[{'id': 'x', 'cli': {'command': ['python'], 'steps': []}}]))


def test_api_path_is_required():
    with pytest.raises(ValueError, match='api path'):
        shared.validate(scenario(steps=[{'id': 'x', 'api': {'expect': {'status': 200}}}]))


def test_too_many_steps_are_rejected():
    steps = [{'id': f's{index}', 'api': {'path': '/'}} for index in range(101)]
    with pytest.raises(ValueError, match='1..100 steps'):
        shared.validate(scenario(steps=steps))


def test_load_reads_yaml(tmp_path):
    path = tmp_path/'scenario.yaml'
    path.write_text(yaml.safe_dump(scenario()), 'utf-8')
    assert shared.load(path)['id'] == 'cart-total'


# --- compilation into the native contracts -------------------------------

def test_web_step_becomes_a_validated_journey():
    cfg = shared.compile_web(scenario())
    validate_config(cfg)
    journey = cfg['journeys'][0]
    assert journey['id'] == 'cart-total' and journey['path'] == '/cart'
    assert journey['steps'][0]['id'] == 'open-cart'
    assert journey['steps'][0]['expect'] == {'kind': 'visible', 'selector': '#total'}


def test_web_step_without_expectation_fails_the_native_validator():
    payload = scenario(steps=[{'id': 'open', 'web': {'action': 'assert', 'selector': '#a'}}])
    with pytest.raises(ValueError, match='expectation'):
        shared.compile_web(payload)


def test_web_step_path_selects_the_entry_and_is_not_a_step_field():
    cfg = shared.compile_web(scenario(steps=[{'id': 'open', 'web': {
        'path': '/deep', 'action': 'hover', 'selector': '#a',
        'expect': {'kind': 'visible', 'selector': '#a'}}}]))
    assert cfg['journeys'][0]['path'] == '/deep'
    assert 'path' not in cfg['journeys'][0]['steps'][0]


def test_scenario_without_web_steps_compiles_to_nothing():
    assert shared.compile_web(scenario(steps=[{'id': 'x', 'api': {'path': '/'}}])) == {}


def test_cli_step_becomes_a_validated_terminal_task():
    tasks = shared.compile_cli(scenario())
    assert len(tasks) == 1
    validate_task(tasks[0])
    assert tasks[0]['id'] == 'cart-total-open-cart'
    assert tasks[0]['backend'] == 'terminal'
    assert tasks[0]['command'] == ['python', '-m', 'demo', 'cart']


def test_cli_requires_explicit_steps_and_fails_the_native_validator():
    payload = scenario(steps=[{'id': 'x', 'cli': {'command': ['true']}}])
    with pytest.raises(ValueError, match='steps'):
        shared.compile_cli(payload)


def test_cli_task_id_overflow_is_rejected():
    payload = scenario(id='a'*60, steps=[{'id': 'b'*10, 'cli': {
        'command': ['true'], 'steps': [{'action': 'eof'}]}}])
    with pytest.raises(ValueError, match='64 characters'):
        shared.compile_cli(payload)


def test_two_cli_steps_become_two_tasks():
    body = {'command': ['true'], 'steps': [{'action': 'eof'}]}
    tasks = shared.compile_cli(scenario(steps=[{'id': 'first', 'cli': body},
                                               {'id': 'second', 'cli': body}]))
    assert [task['id'] for task in tasks] == ['cart-total-first', 'cart-total-second']


def test_api_step_becomes_a_suite_accepted_by_the_native_loader(tmp_path):
    from testwins.api_contracts import load as load_api
    document = shared.compile_api(scenario(), 'http://127.0.0.1:8080')
    path = tmp_path/'api.yaml'
    path.write_text(yaml.safe_dump(document), 'utf-8')
    loaded = load_api(path)
    assert loaded['id'] == 'cart-total'
    assert loaded['requests'][0]['id'] == 'open-cart'


def test_api_step_outside_the_configured_origin_is_rejected_by_the_loader(tmp_path):
    from testwins.api_contracts import load as load_api
    document = shared.compile_api(
        scenario(steps=[{'id': 'evil', 'api': {'path': 'http://elsewhere.test/x',
                                               'expect': {'status': 200}}}]), 'http://127.0.0.1:8080')
    path = tmp_path/'api.yaml'
    path.write_text(yaml.safe_dump(document), 'utf-8')
    with pytest.raises(ValueError, match='origin'):
        load_api(path)


def test_api_mutation_requires_the_native_flag(tmp_path):
    from testwins.api_contracts import load as load_api
    document = shared.compile_api(
        scenario(steps=[{'id': 'pay', 'api': {'path': '/pay', 'method': 'POST',
                                              'expect': {'status': 201}}}]), 'http://127.0.0.1:8080')
    path = tmp_path/'api.yaml'
    path.write_text(yaml.safe_dump(document), 'utf-8')
    with pytest.raises(ValueError, match='allow_mutation'):
        load_api(path)


def test_scenario_without_api_steps_compiles_to_nothing():
    payload = scenario(steps=[{'id': 'x', 'web': {'action': 'assert', 'selector': '#a',
                                                  'expect': {'kind': 'visible', 'selector': '#a'}}}])
    assert shared.compile_api(payload, 'http://127.0.0.1:8080') == {}


def test_plan_is_deterministic_and_names_the_interfaces():
    first = shared.plan(scenario())
    assert first == shared.plan(scenario())
    assert first['interfaces'] == ['web', 'cli', 'api']
    assert first['steps'] == [{'step': 'open-cart', 'interfaces': ['web', 'cli', 'api']}]
    assert first['artifacts'] == {'web': 'web.yaml', 'cli': ['cli-open-cart.yaml'],
                                  'api': 'api.yaml'}


def test_plan_requires_no_base_url():
    assert shared.plan(scenario())['base_url'] is None


def test_shipped_example_scenario_is_valid_and_compiles():
    example = Path(__file__).resolve().parents[1]/'scenarios'/'shared.example.yaml'
    loaded = shared.load(example)
    assert loaded['id'] == 'cart-total'
    assert [step['id'] for step in loaded['steps']] == ['open-cart', 'pay']
    assert shared.plan(loaded)['interfaces'] == ['web', 'cli', 'api']
    validate_config(shared.compile_web(loaded))
    for task in shared.compile_cli(loaded):
        validate_task(task)


# --- CLI dispatch --------------------------------------------------------

def args(**over):
    value = {'action': 'validate', 'scenario': None, 'output': None,
             'base_url': 'http://127.0.0.1:8080'}
    value.update(over)
    return type('Arguments', (), value)()


def write(tmp_path, payload=None):
    path = tmp_path/'scenario.yaml'
    path.write_text(yaml.safe_dump(payload or scenario()), 'utf-8')
    return path


def test_validate_action_reports_interfaces(tmp_path, capsys):
    assert shared.dispatch(args(scenario=write(tmp_path), output=tmp_path/'out')) == 0
    assert json.loads(capsys.readouterr().out) == {
        'valid': True, 'scenario': 'cart-total', 'interfaces': ['web', 'cli', 'api']}


def test_compile_action_writes_every_interface_and_a_plan(tmp_path, capsys):
    output = tmp_path/'out'
    assert shared.dispatch(args(action='compile', scenario=write(tmp_path), output=output)) == 0
    printed = json.loads(capsys.readouterr().out)
    assert sorted(path.name for path in output.iterdir()) == [
        'api.yaml', 'cli-cart-total-open-cart.yaml', 'plan.json', 'web.yaml']
    document = json.loads((output/'plan.json').read_text('utf-8'))
    assert document['schema'] == 'testwins.scenario-plan/v1'
    assert document['written'] == printed['written']
    web = yaml.safe_load((output/'web.yaml').read_text('utf-8'))
    assert web['journeys'][0]['id'] == 'cart-total'


def test_compile_rejects_an_invalid_scenario_before_writing(tmp_path):
    output = tmp_path/'out'
    with pytest.raises(ValueError, match='scenario id'):
        shared.dispatch(args(action='compile', scenario=write(tmp_path, scenario(id='Bad')),
                             output=output))
    assert not output.exists()


def test_compile_without_api_steps_writes_only_what_is_declared(tmp_path, capsys):
    payload = scenario(steps=[{'id': 'open', 'cli': {
        'command': ['true'], 'steps': [{'action': 'eof'}]}}])
    output = tmp_path/'out'
    assert shared.dispatch(args(action='compile', scenario=write(tmp_path, payload),
                                output=output)) == 0
    capsys.readouterr()
    assert sorted(path.name for path in output.iterdir()) == ['cli-cart-total-open.yaml',
                                                             'plan.json']
