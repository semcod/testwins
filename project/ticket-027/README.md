# ticket-027 — Shared WEB/CLI/API scenario (TW-082-04)

- **Status**: DONE

## Goal

One declared scenario, one scenario identifier, three interfaces. A consumer can
group WEB, CLI and API evidence for the same declared application revision
instead of matching three unrelated configurations by hand.

## Approach: compile, do not re-implement

`testwins.shared-scenario` compiles the scenario into documents Testwins already
runs and already validates, so there is no fourth executor and no second
definition of "step" or "expectation":

| Interface | Compiled document | Validator that owns it |
|---|---|---|
| WEB | `testwins.config/v1` with one journey | `config.validate` |
| CLI | one `testwins.task/v1` (`terminal`) per step | `tasks.validate_task` |
| API | one `testwins.api/v1` suite, request id = step id | `api_contracts.load` |

## Scope

- `testwins/shared_scenario.py`: closed `testwins.scenario/v1` validation,
  `compile_web`, `compile_cli`, `compile_api`, deterministic `plan`
  (`testwins.scenario-plan/v1`), and `dispatch` for the CLI.
- `testwins/cli.py`: new `shared-scenario {validate,compile}` subcommand. The
  existing `scenario` command stays untouched (it runs TestQL files).
- `scenarios/shared.example.yaml`, `tests/test_scenario.py`,
  `docs/information/shared-scenario.md`.

## Non-goals

No execution of the scenario, no receipts, no execution id, no VUI interface.
Mapping artefacts to UriPot receipts stays TW-082-11; execution identity stays
TW-082-07.

## Acceptance criteria

- [ ] A step that declares no interface, an unknown key at any level, an unsafe
      or duplicated id, and a non-argv `command` are rejected.
- [ ] Compiled WEB config, CLI task and API suite are accepted by the native
      validators — and rejected by them when a native rule is broken (web step
      without `expect`, API request off-origin, mutation without
      `allow_mutation`).
- [ ] `plan` is deterministic, contains no timestamps or absolute paths, and
      lists interfaces, steps and artefacts.
- [ ] `compile` writes only after a successful validation; the shipped example
      validates and compiles, and its `web.yaml` passes `testwins validate`.
- [ ] `make test` passes without a browser.
