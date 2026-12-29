import copy
import datetime
from pathlib import Path
import pytest
from testwins.config import load,validate,DEFAULT,MATRICES
from testwins.util import atomic_json, canonical, digest

def test_default_matrix_is_nine_cells():
    c=load();assert len(MATRICES[c['matrix']])*len(c['devices'])==9

def test_demo_valid():load(Path('configs/demo.yaml'))

@pytest.mark.parametrize('mutate',[
 lambda c:c.update(unknown=True),
 lambda c:c.update(base_url='file:///etc/passwd'),
 lambda c:c['routes'][0].update(path='https://example.com'),
 lambda c:c['capture'].update(repeats=0),
 lambda c:c['capture'].update(repeats=True),
 lambda c:c.update(headless='false'),
 lambda c:c['rules'].update(overlap_fraction=-.5),
 lambda c:c['crawl'].update(enabled=True,allow_paths=[]),
 lambda c:c['suppressions'].append({'rule':'*','reason':'x','expires':'2099-01-01'}),
])
def test_invalid_config(mutate):
    c=copy.deepcopy(DEFAULT);mutate(c)
    with pytest.raises((ValueError,KeyError,TypeError)):validate(c)

def test_mutation_requires_operator_opt_in():
    c=load();c['journeys']=[{'id':'checkout','path':'/','steps':[{'id':'buy','action':'click','selector':'#buy','expect':{'kind':'visible','selector':'#receipt'}}]}]
    with pytest.raises(ValueError,match='allow_mutation'):validate(c)

def test_arbitrary_js_not_in_dsl():
    c=load();c['journeys']=[{'id':'x','path':'/','steps':[{'id':'x','action':'eval','selector':'#x','expect':{'kind':'changed'}}]}]
    with pytest.raises(ValueError,match='arbitrary'):validate(c)


def test_unquoted_yaml_suppression_expires_normalizes_and_serializes(tmp_path):
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(
        "suppressions:\n"
        "  - {rule: TW-TEXT-DUPLICATE, selector: '*', reason: repro, owner: me, expires: 2027-06-30}\n",
        encoding="utf-8",
    )
    cfg = load(cfg_path)
    expires = cfg["suppressions"][0]["expires"]
    assert expires == "2027-06-30"
    assert type(expires) is str
    assert b'"expires":"2027-06-30"' in canonical(cfg)
    assert len(digest(cfg)) == 64
    out = tmp_path / "cfg.json"
    atomic_json(out, cfg)
    assert '"expires": "2027-06-30"' in out.read_text(encoding="utf-8")


def test_validate_normalizes_date_and_rejects_datetime_or_non_date_expires():
    cfg = copy.deepcopy(DEFAULT)
    cfg["suppressions"] = [
        {"rule": "TW-*", "selector": "*", "reason": "repro", "owner": "me", "expires": datetime.date(2027, 6, 30)}
    ]
    validated = validate(cfg)
    assert validated["suppressions"][0]["expires"] == "2027-06-30"
    assert type(validated["suppressions"][0]["expires"]) is str

    for bad in (
        datetime.datetime(2027, 6, 30, 12, 0),
        20270630,
        True,
        "20270630",
        "2027-13-45",
        "2027-06-30T00:00:00",
    ):
        invalid = copy.deepcopy(DEFAULT)
        invalid["suppressions"] = [
            {"rule": "TW-*", "selector": "*", "reason": "repro", "owner": "me", "expires": bad}
        ]
        with pytest.raises(ValueError, match="ISO date"):
            validate(invalid)


def test_suppression_covering_validation():
    cfg = copy.deepcopy(DEFAULT)
    cfg["suppressions"] = [
        {"rule": "TW-CONTROL-OCCLUDED", "covering": "#app-tabs*", "reason": "sticky", "owner": "qa", "expires": "2027-06-30"}
    ]
    assert validate(cfg)["suppressions"][0]["covering"] == "#app-tabs*"

    for bad in ("", "   ", 123, None, ["#app-tabs"]):
        invalid = copy.deepcopy(DEFAULT)
        invalid["suppressions"] = [
            {"rule": "TW-CONTROL-OCCLUDED", "covering": bad, "reason": "sticky", "owner": "qa", "expires": "2027-06-30"}
        ]
        with pytest.raises(ValueError, match="covering"):
            validate(invalid)
