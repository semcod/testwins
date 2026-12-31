# Ticket 040: Add the error catalog index and the audit process contract

- **ID**: ticket-040
- **Owner**: agent:claude
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-31

## Goal and scope

`wellman check` reports a missing error catalog index and a missing process
contract (PLF-34342). The five runbooks already exist. Add their index and
describe the existing audit commands as a process contract.

## Acceptance criteria

- [x] AC-01: `errors/README.md` lists every runbook.
- [x] AC-02: `.governance/poa.json` is a valid `poa.process/v1` contract.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 52/100 |
| Complexity | M |
| Estimated effort | 51 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
