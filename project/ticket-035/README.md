# Ticket 035: Atlas r6.30 P07 synthetic repeat-gate and axe report

- **ID**: ticket-035
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-28

## Goal and scope

Zapisanie trwałego raportu kwalifikacji `P07` z `Atlas r6.30` w `semcod/testwins`
(`docs/analysis/atlas-r630-p07-repeat-gate-and-axe.md`, indeksowanego w
`docs/README.md`) dla rzeczywistych przebiegów przeglądarkowych porównujących
`repeats: 1` vs `repeats: 2` oraz włączone `axe` (`Google Chrome 157.0.8103.78`,
dane syntetyczne offline). Zakres nie obejmuje zmian kodu aplikacji, ingerencji
w otwarte `PR #41` (`ticket-034`), importu kandydatów `r6.29`/`r6.30` ani
działań na `maskservice/c2004` lub sprzęcie.

## Acceptance criteria

- [x] AC-01: Wykonano 4 syntetyczne przebiegi (`clean-r1`, `visual-r1`, `visual-r2`, `assert-fail-r1`) i zweryfikowano manifesty (`testwins verify`: `valid: true`).
- [x] AC-02: Zapisano `docs/analysis/atlas-r630-p07-repeat-gate-and-axe.md` (0 błędów/ostrzeżeń w `wellmanifest/docs@fdb0fcaa`) i dodano link w `docs/README.md`.
- [x] AC-03: `governance_check.py --base main --head HEAD` przechodzi na zakresie `ticket-035`.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 48/100 |
| Complexity | M |
| Estimated effort | 47 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
