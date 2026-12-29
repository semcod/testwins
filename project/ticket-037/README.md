# Ticket 037: Normalize unquoted YAML dates in suppressions[].expires (GITHUB-32)

- **ID**: ticket-037
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-29

## Goal and scope

Fix `GITHUB-32` (`Refs #32`): normalize unquoted YAML `datetime.date` values in
`suppressions[].expires` to canonical ISO `YYYY-MM-DD` strings during
`testwins.config.validate()`, and reject `datetime`, non-date integers,
booleans, and malformed date strings with an explicit `ValueError`.

## Acceptance criteria

- [x] AC-01: Unquoted `expires: 2027-06-30` loads as `str`, validates, and serializes via `canonical`, `digest`, and `atomic_json`.
- [x] AC-02: `datetime.datetime`, booleans, ints, and invalid date strings are rejected deterministically.
- [x] AC-03: Targeted and non-browser pytest checks plus `governance-check.sh` pass.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 44/100 |
| Complexity | M |
| Estimated effort | 34 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
