# ticket-028 — Execution id and durable evidence descriptor (TW-082-07/08 producer half)

- **Status**: DONE

## Why only the producer half

TW-082-07 is owned by `uritime/uribus` and TW-082-08 by `uritime/urtlog`. Both are
blocked by existing work, verified before writing any code:

- `uritime/urtlog`: `project/new-ticket.sh` returned `GOV-WORK-START-001`,
  `route: ASSIST_READ_ONLY`. Workstream `application` is scope-reserved by
  `ticket-128` (`IN_PROGRESS`, owner `unresolved:human`), whose `allowedPaths`
  already contain `src/urtlog/cli.py` — the file an ingest subcommand needs.
  `--force-new` requires human authorization and was not used.
- `uritime/uribus`: `main` (`b9cbcba`) has no `src/`; the SDK lives only in
  `ticket/001-uri-bus-sdk` (`IN_PROGRESS`, owner `agent:codex`).

What is missing on the Testwins side, and what this ticket adds, is the artefact
those two need: an explicit execution id and a compact, verifiable evidence
descriptor that a consumer can ingest without Testwins importing UrtLog.

## Scope

- `testwins/runner.py`: report carries `execution_id` (= the run id).
- `testwins/reporting.py`: manifest carries `execution_id`; writes
  `evidence.json` (`testwins.evidence/v1`) before the evidence inventory, so the
  manifest hashes it like every other artefact.
- `testwins/reports.py`: `EvidenceV1`, plus `execution_id` on `ReportV1` and
  `ReportManifestV1`; schema regenerated.
- `testwins/verification.py`: when the manifest inventories `evidence.json`, its
  `execution_id` and `report_sha256` must match the report; legacy runs without
  the descriptor keep verifying exactly as before.

## Non-goals

No UrtLog import, no span, no chain append, no UriBus call — those belong to the
blocked tickets. The descriptor is a declaration plus recomputable digests; it is
not a signature and does not prove authorship.

## Acceptance criteria

- [ ] `evidence.json` validates against its committed schema and is listed in the
      manifest evidence inventory with a matching hash.
- [ ] `execution_id` is identical in report, manifest and descriptor.
- [ ] `verify_run` fails on a tampered descriptor, on a mismatched
      `execution_id`, and on a report hash that no longer matches; a legacy run
      without the descriptor still verifies.
- [ ] Typed models parse and round-trip the descriptor including unknown keys.
- [ ] `make test` passes without a browser.
