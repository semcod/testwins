# ticket-026 — Export the observed business result (TW-082-03)

- **Status**: DONE

## Goal

A consumer that needs the *outcome* (invoice total, order id, confirmation
number) stops scraping screenshots: Testwins exports declared business values as
a typed, digest-addressed payload that a receipt can quote and compare.

## Source of truth

Only evidence already collected during the run. `snapshot.json`
(`testwins.snapshot/v1`) records `texts` and `content_blocks` with their CSS
selector, so extraction is a pure function over committed files: no second page
load, no new JavaScript, no shell, no application source.

## Scope

- `testwins/config.py`: closed `business_result` section —
  `{required: bool, fields: [{id, selector, stage?, expect?}]}`.
- `testwins/business.py`: `validate_business_result`, `assess` — normalizes
  whitespace, reads the declared selector from every stable snapshot of the
  stage, and classifies the outcome as `complete`, `mismatch`, `missing`,
  `conflict` or `skipped` with a sha256 digest per field and per bundle.
- `testwins/reporting.py`: the report and the manifest carry the result, so an
  evidence receipt can quote the business outcome it was built from.
- `testwins/gate.py`: `required` and not `complete` is `incomplete`
  (`business_result_missing|conflict`), an `expect` mismatch is `failed`
  (`business_result_mismatch`).
- `testwins/reports.py`: `BusinessResultV1` / `BusinessFieldV1`; schemas
  regenerated.

## Non-goals

No backend, database or API assertion is implied. No value is invented when the
element is absent, differs between cells, or is longer than the collected text
(snapshot text is truncated: 160 chars for `texts`, 240 for `content_blocks`).
Digits formatting is compared after whitespace normalization only.

## Acceptance criteria

- [ ] Config rejects an unknown key, a duplicate or unsafe `id`, an empty or
      control-character selector, a malformed `stage`, and `required: true`
      without fields.
- [ ] A declared value present in stable evidence is exported with its sha256
      and an identical digest for two runs over the same values.
- [ ] A missing selector is `missing`, not an empty string; two cells with
      different values are `conflict` with per-cell detail.
- [ ] `expect` mismatch fails the gate; `required` without a value is
      `incomplete`; neither changes a report that declares nothing.
- [ ] `make test` passes without a browser.
