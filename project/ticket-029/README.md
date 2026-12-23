# ticket-029 — Reference VUI transcripts and comparison (TW-082-05)

- **Status**: DONE

## Goal

A voice interface is judged by its transcript, not by a screenshot. Testwins
compares a declared reference transcript with an observed one and reports the
exact turn and field that differs.

## Scope

- `testwins/vui.py` — `validate_transcript`, `load_transcript`, `normalize`,
  `digest_turns`, `compare`, `exit_code`, `summarize`, `write_report`, `dispatch`.
- `testwins/cli.py` — `testwins vui --reference … --observed …` with `--roles`,
  `--unordered`, `--json`, `--out`.
- `testwins/reports.py` — `VuiTranscriptV1`, `VuiTurnV1`, `VuiReportV1` plus
  `testwins.vui-transcript/v1` and `testwins.vui-report/v1` schemas (9 dialects
  total now).
- `docs/information/vui-transcripts.md` — governed information document.
- `tests/test_vui.py` — 31 tests.

## Semantics

- Whitespace and letter case are not speech content; nothing else is rewritten.
- A missing turn, an extra turn, a different phrase and a swapped speaker are
  each reported with a turn index; `roles` narrows the comparison to one speaker.
- `ordered: false` compares turn sets instead of sequences.
- An empty comparable transcript is `incomplete` (exit 2), never a pass.
- Digests cover roles plus normalized text, so the same conversation has the same
  digest independent of spacing and case.

## Non-goals

No ASR, no TTS, no audio quality, no latency measurement, no translation. A
matched transcript does not prove recognition quality, loudness, or business
correctness; the transcript is a declaration, not a signature.

## Acceptance criteria

- [x] Closed transcript schema rejects an unknown key, unsafe id, empty/oversized
      turn list, invalid role, blank text and over-long text.
- [x] Identical and case/space-different transcripts match; a different phrase is
      reported at its turn and field; swapped roles are a `role` difference.
- [x] Missing and extra turns are reported; role filtering and unordered mode work.
- [x] An empty comparable transcript is `incomplete` with exit code 2.
- [x] CLI exits 0/1/2 and `--out` writes the report without touching the inputs.
- [x] Typed dialects parse, round-trip and validate against committed schemas.
