# ticket-024 — Typed public report SDK (TW-082-01)

- **Status**: DONE

## Goal

Give consumers one typed, versioned surface for the four report dialects Testwins
already writes, so they stop parsing ad-hoc dictionaries and stop importing
`testwins.config`, `testwins.runner` and `testwins.verification` internals.

## Scope

- `testwins/reports.py`: strict models for `testwins.report/v1`,
  `testwins.api-report/v1`, `testwins.tui-report/v1`, `testwins.task-result/v1`,
  plus the nested `testwins.gate/v1` and `testwins.report-manifest/v1`.
  A model round-trips its input unchanged, so no producer has to change and no
  unknown field is silently dropped.
- `testwins/schemas/*.schema.json`: JSON Schema 2020-12 documents generated from
  the models and committed, so a consumer needs no Python to validate a payload.
- `testwins/__init__.py`: stable public names.
- `testwins/gate.py`, `testwins/verification.py`: accept the typed models in
  addition to the dictionaries they read today.

## Non-goals

No new report field, no schema rename, no change of exit codes or gate
semantics, no authority: a model never verifies hashes, never accepts a run and
never replaces `testwins verify` or `testwins gate`. Application revision binding
(TW-082-02) and business-result export (TW-082-03) stay separate tickets.

## Acceptance criteria

- [ ] Each of the four dialects has a model that raises `ReportSchemaError` on a
      foreign or missing `schema` value.
- [ ] `Model.from_dict(payload).to_dict() == payload` for a finished report of
      every dialect, including fields the model does not name.
- [ ] Committed JSON Schemas validate representative payloads with `jsonschema`
      and are byte-identical to the generated ones (drift test).
- [ ] `gate.evaluate` and `verification.verify_run` accept typed models with the
      same results as the dictionaries they accepted before.
- [ ] `make test` passes without a browser.
