# ticket-025 — Bind report evidence to the tested application revision (TW-082-02)

- **Status**: DONE

## Goal

Every report and manifest names the application revision it observed, so a
consumer (UriPot receipts, TwinPilot verification) can scope evidence to one
revision instead of trusting a project name.

## Why declared, not proven

Testwins is black-box: it cannot know whether a commit was actually deployed.
The operator declares the identity; Testwins records it verbatim next to the
config hash, and the gate can require its presence. Proving that a declaration
matches served bytes is a separate contract (served-asset digests) and is not
claimed here.

## Scope

- `testwins/config.py`: closed `app_revision` section —
  `{revision: str|null, kind: git|build|image|assets|declared, required: bool}`.
- `testwins/runner.py`: report carries `app_revision` as observed from config.
- `testwins/reporting.py`: manifest carries the same value so an evidence
  receipt can quote it.
- `testwins/gate.py`: `required: true` and no revision is `incomplete` with
  `app_revision_unbound`; it is never a silent pass.
- `testwins/reports.py`: `AppRevisionV1` joined to `ReportV1` and
  `ReportManifestV1`; schemas regenerated.

## Non-goals

No `git` subprocess, no container inspection, no asset hashing, no new exit
code. A revision string is evidence of a declaration, never proof of deployment.

## Acceptance criteria

- [ ] Config rejects an unknown `kind`, a control character, an over-long value,
      and `required: true` without a revision.
- [ ] A run report and its manifest carry `{revision, kind, required}` unchanged.
- [ ] `gate.evaluate` returns `incomplete` / exit 2 with `app_revision_unbound`
      when the revision is required and empty, and unchanged verdicts otherwise.
- [ ] Reports written before this field existed still parse and still pass.
- [ ] `make test` passes without a browser.
