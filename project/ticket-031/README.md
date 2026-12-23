# Ticket 031: Adopt native new-project governance

- **ID**: ticket-031
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-23

## Goal and scope

SESSION_EXECUTION_AUTHORIZATION: the owner approved this adoption on 2026-12-23
(Planfile PLF-2563, GitHub issue #26).

Replace the partial Wellman scaffold with the published `new-project` 0.20.183
standard, so that tickets can be allocated and checked in this repository. The
default manifest leaves `testwins/**` and other product directories without an
owner; this ticket assigns them to workstreams. Earlier tickets were merged
without a machine-readable status, so each gets `Status: DONE`.

## Acceptance criteria

- [x] AC-01: The standard's adopter reports no drift.
- [x] AC-02: `governance-check.sh` passes.
- [x] AC-03: The non-browser tests pass and no package file changes.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 68/100 |
| Complexity | L |
| Estimated effort | 133 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
