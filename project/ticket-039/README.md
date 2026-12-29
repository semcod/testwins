# Ticket 039: Record per-scene screenshot_only_freezes and narrow CSP style catch (GITHUB-25)

- **ID**: ticket-039
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-29

## Goal and scope

Fix `GITHUB-25` (`Refs #25`): narrow the animation-freeze fallback in
`testwins/runner.py` to `PlaywrightError` style CSP violations, record
per-scene `screenshot_only_freezes` on the cell, keep `reduced_motion="reduce"`,
and let all other Playwright errors propagate normally.

## Acceptance criteria

- [x] AC-01: Strict `style-src` CSP records `screenshot_only_freezes` on the cell and completes stably.
- [x] AC-02: Non-CSP `PlaywrightError` propagates and marks the cell incomplete with errors.
- [x] AC-03: `test_observation_browser.py`, non-browser pytest suite, and `governance-check.sh` pass.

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
