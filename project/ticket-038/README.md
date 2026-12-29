# Ticket 038: Support sticky partial coverage, controls, responsive devices, and covering suppressions (GITHUB-33)

- **ID**: ticket-038
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-29

## Goal and scope

Implement `GITHUB-33` (`Refs #33`): add explicit opt-in support for partial
coverage (`allow_partial`), non-focused interactive control occlusion
(`allow_controls`), responsive device scoping (`devices`) on `sticky_regions`,
and `covering` matching on `suppressions` while preserving strict default
fail-closed behavior for headings, `:target`, `:focus`, and unproven/transparent
bars.

## Acceptance criteria

- [x] AC-01: Default sticky safety guarantees remain unchanged (`tests/test_sticky.py`, `tests/test_sticky_browser.py`).
- [x] AC-02: Opt-in `allow_partial`, `allow_controls`, and responsive `devices` work in real Chromium while headings, focused controls, and transparent bars still fail closed.
- [x] AC-03: `suppressions[].covering` validates cleanly and matches only when all covering selectors match.
- [x] AC-04: `node --check`, unit tests, `test_sticky_browser.py`, and `project/governance-check.sh` pass.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 60/100 |
| Complexity | M |
| Estimated effort | 58 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
