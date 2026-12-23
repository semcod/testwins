import json

import pytest

from testwins import reports
from testwins.vui import (REPORT, TRANSCRIPT, VuiSchemaError, compare, digest_turns,
                          dispatch, exit_code, load_transcript, normalize, summarize,
                          validate_transcript, write_report)


def transcript(identifier="checkout-flow", turns=None):
    return {"schema": TRANSCRIPT, "id": identifier,
            "turns": turns if turns is not None else [
                {"role": "user", "text": "Chcę zapłacić"},
                {"role": "system", "text": "Potwierdź kwotę 10 złotych"},
                {"role": "user", "text": "Tak"},
                {"role": "system", "text": "Zapłacono"},
            ]}


# --- validation ----------------------------------------------------------

@pytest.mark.parametrize("payload", [
    None, [], {"schema": TRANSCRIPT, "id": "x"},
    dict(transcript(), extra=1),
])
def test_open_or_incomplete_documents_are_rejected(payload):
    with pytest.raises(VuiSchemaError):
        validate_transcript(payload)


def test_unsupported_schema_is_rejected():
    with pytest.raises(VuiSchemaError, match="unsupported transcript schema"):
        validate_transcript(dict(transcript(), schema="testwins.vui-transcript/v2"))


@pytest.mark.parametrize("identifier", ["Checkout", "1flow", "flow one", "x"*65])
def test_unsafe_ids_are_rejected(identifier):
    with pytest.raises(VuiSchemaError, match="stable lowercase identifier"):
        validate_transcript(transcript(identifier))


def test_empty_and_oversized_transcripts_are_rejected():
    with pytest.raises(VuiSchemaError, match="1..500 turns"):
        validate_transcript(transcript(turns=[]))
    with pytest.raises(VuiSchemaError, match="1..500 turns"):
        validate_transcript(transcript(turns=[{"role": "user", "text": "x"}]*501))


def test_turn_shape_role_and_text_are_enforced():
    with pytest.raises(VuiSchemaError, match="exactly role and text"):
        validate_transcript(transcript(turns=[{"role": "user", "text": "x", "confidence": 0.9}]))
    with pytest.raises(VuiSchemaError, match="role must be one of"):
        validate_transcript(transcript(turns=[{"role": "operator", "text": "x"}]))
    with pytest.raises(VuiSchemaError, match="needs non-empty text"):
        validate_transcript(transcript(turns=[{"role": "user", "text": "   "}]))
    with pytest.raises(VuiSchemaError, match="exceeds 4000 characters"):
        validate_transcript(transcript(turns=[{"role": "user", "text": "x"*4001}]))


def test_transcript_loads_from_a_file(tmp_path):
    path = tmp_path/"reference.json"
    path.write_text(json.dumps(transcript()), encoding="utf-8")
    assert load_transcript(path)["id"] == "checkout-flow"


# --- normalization and digests -------------------------------------------

def test_whitespace_and_case_are_not_speech_content():
    assert normalize("  Potwierdź   KWOTĘ\n10 złotych ") == "potwierdź kwotę 10 złotych"


def test_digest_ignores_case_and_spacing_but_not_words():
    left = transcript()["turns"]
    right = [dict(turn, text=f"  {turn['text'].upper()}  ") for turn in left]
    assert digest_turns(left) == digest_turns(right)
    assert digest_turns(left) != digest_turns([*left[:-1], {"role": "system", "text": "odrzucono"}])


# --- comparison ----------------------------------------------------------

def test_identical_transcripts_match():
    report = compare(transcript(), transcript())
    assert report["schema"] == REPORT
    assert report["status"] == "match" and report["differences"] == []
    assert exit_code(report) == 0


def test_case_and_spacing_differences_still_match():
    observed = transcript(turns=[dict(turn, text=f"{turn['text'].upper()} ") for turn
                                 in transcript()["turns"]])
    assert compare(transcript(), observed)["status"] == "match"


def test_a_different_phrase_is_named_by_turn_and_field():
    observed = transcript(turns=[*transcript()["turns"][:1],
                                 {"role": "system", "text": "Potwierdź kwotę 12 złotych"},
                                 *transcript()["turns"][2:]])
    report = compare(transcript(), observed)
    assert report["status"] == "mismatch" and exit_code(report) == 1
    assert report["differences"][0]["turn"] == 1
    assert report["differences"][0]["field"] == "text"
    assert "12 złotych" in report["differences"][0]["actual"]


def test_a_swapped_role_is_reported_as_a_role_difference():
    observed = transcript(turns=[{"role": "system", "text": "Chcę zapłacić"},
                                 *transcript()["turns"][1:]])
    assert compare(transcript(), observed)["differences"][0]["field"] == "role"


def test_missing_and_extra_turns_are_reported():
    shorter = transcript(turns=transcript()["turns"][:-1])
    longer = transcript(turns=[*transcript()["turns"], {"role": "system", "text": "Do widzenia"}])
    assert compare(transcript(), shorter)["differences"][-1]["issue"] == "missing"
    assert compare(transcript(), longer)["differences"][-1]["issue"] == "extra"


def test_role_filter_compares_only_the_selected_speaker():
    observed = transcript(turns=[turn for turn in transcript()["turns"] if turn["role"] == "user"])
    assert compare(transcript(), observed, roles=("user",))["status"] == "match"
    assert compare(transcript(), observed, roles=("system",))["status"] == "incomplete"


def test_unordered_comparison_accepts_a_permuted_transcript():
    turns = transcript()["turns"]
    permuted = transcript(turns=[turns[2], turns[0], turns[3], turns[1]])
    assert compare(transcript(), permuted)["status"] == "mismatch"
    assert compare(transcript(), permuted, ordered=False)["status"] == "match"


def test_empty_comparable_transcript_is_incomplete_never_a_pass():
    empty = transcript(turns=[{"role": "system", "text": "x"}])
    report = compare(transcript(), empty, roles=("user",))
    assert report["status"] == "incomplete" and exit_code(report) == 2
    assert report["reasons"] == ["empty comparable transcript"]


def test_no_comparable_role_is_rejected():
    with pytest.raises(VuiSchemaError, match="at least one comparable role"):
        compare(transcript(), transcript(), roles=("operator",))


def test_summary_names_status_and_every_difference():
    observed = transcript(turns=[*transcript()["turns"][:1],
                                 {"role": "system", "text": "inna kwota"},
                                 *transcript()["turns"][2:]])
    text = summarize(compare(transcript(), observed))
    assert "checkout-flow: mismatch" in text and "turn 1 text" in text


# --- CLI and typed contracts --------------------------------------------

def args(tmp_path, **over):
    value = {"reference": tmp_path/"reference.json", "observed": tmp_path/"observed.json",
             "roles": "user,system", "unordered": False, "json": False, "out": None}
    value.update(over)
    return type("Arguments", (), value)()


def write_pair(tmp_path, observed=None):
    (tmp_path/"reference.json").write_text(json.dumps(transcript()), encoding="utf-8")
    (tmp_path/"observed.json").write_text(json.dumps(observed or transcript()), encoding="utf-8")


def test_cli_match_exits_zero(tmp_path, capsys):
    write_pair(tmp_path)
    assert dispatch(args(tmp_path)) == 0
    assert "match" in capsys.readouterr().out


def test_cli_mismatch_exits_one_and_can_emit_json(tmp_path, capsys):
    changed = transcript(turns=[{"role": "user", "text": "coś innego"}])
    write_pair(tmp_path, changed)
    assert dispatch(args(tmp_path, json=True)) == 1
    document = json.loads(capsys.readouterr().out)
    assert document["schema"] == REPORT and document["status"] == "mismatch"


def test_cli_incomplete_exits_two(tmp_path, capsys):
    observed = transcript(turns=[{"role": "system", "text": "x"}])
    write_pair(tmp_path, observed)
    assert dispatch(args(tmp_path, roles="user")) == 2
    capsys.readouterr()


def test_cli_persists_the_report_without_touching_the_inputs(tmp_path, capsys):
    write_pair(tmp_path)
    out = tmp_path/"run"
    assert dispatch(args(tmp_path, out=out)) == 0
    capsys.readouterr()
    report = json.loads((out/"report.json").read_text("utf-8"))
    assert report["status"] == "match"
    assert json.loads((tmp_path/"reference.json").read_text("utf-8")) == transcript()


def test_write_report_returns_the_written_path(tmp_path):
    assert write_report(tmp_path/"run", compare(transcript(), transcript())).name == "report.json"


def test_transcript_and_report_are_typed_dialects(tmp_path):
    model = reports.parse(reports.VUI_TRANSCRIPT, transcript())
    assert isinstance(model, reports.VuiTranscriptV1)
    assert isinstance(model.turns[0], reports.VuiTurnV1)
    assert model.to_dict() == transcript()
    report = compare(transcript(), transcript())
    parsed = reports.parse(reports.VUI_REPORT, report)
    assert isinstance(parsed, reports.VuiReportV1)
    assert parsed.to_dict() == report


def test_committed_schemas_validate_the_new_dialects(tmp_path):
    import jsonschema
    for dialect, payload in ((reports.VUI_TRANSCRIPT, transcript()),
                             (reports.VUI_REPORT, compare(transcript(), transcript()))):
        name = reports.FILENAMES[dialect]
        document = json.loads((reports.SCHEMA_ROOT/f"{name}.schema.json").read_text("utf-8"))
        jsonschema.validate(payload, document)
