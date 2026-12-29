from __future__ import annotations
import csv
import fnmatch
import html
import json
from collections import defaultdict
from datetime import date
from pathlib import Path
from xml.etree import ElementTree as ET
from .util import atomic_json, file_digest


def suppression_for(f: dict, rules: list[dict]) -> dict | None:
    for rule in rules:
        if date.fromisoformat(str(rule["expires"]))<date.today():continue
        if not fnmatch.fnmatchcase(f["rule"],rule["rule"]):continue
        if not fnmatch.fnmatchcase(f["stage"],rule.get("route","*")):continue
        pattern=rule.get("selector","*")
        if not any(s==pattern or fnmatch.fnmatchcase(s,pattern) for s in f["selectors"]):continue
        if "covering" in rule:
            cov_pat=rule["covering"]
            raw_cov=[]
            if "occurrences" in f:
                for occ in f["occurrences"]:
                    val=(occ.get("details") or {}).get("covering")
                    if isinstance(val,list):raw_cov.extend(val)
                    elif isinstance(val,str):raw_cov.append(val)
            else:
                val=(f.get("details") or {}).get("covering")
                if isinstance(val,list):raw_cov.extend(val)
                elif isinstance(val,str):raw_cov.append(val)
            if not raw_cov or not all(isinstance(c,str) and (c==cov_pat or fnmatch.fnmatchcase(c,cov_pat)) for c in raw_cov):
                continue
        return {k:str(v) for k,v in rule.items()}
    return None


def aggregate(data: dict, cfg: dict) -> list[dict]:
    groups=defaultdict(list)
    for o in data["occurrences"]:groups[o["fingerprint"]].append(o)
    result=[]
    for key,obs in sorted(groups.items()):
        exemplar=obs[0];percell=defaultdict(set)
        for o in obs:
            if o["stable"] and not o["candidate"]:percell[o["cell"]].add(o["repeat"])
        reproduced=sorted(c for c,rs in percell.items() if len(rs)>=2)
        status="confirmed" if reproduced else "candidate"
        f={"id":key,**{k:exemplar[k] for k in ("rule","title","message","selectors","severity","stage")},
           "confidence":max(o["confidence"] for o in obs),"status":status,"reproduced_cells":reproduced,
           "occurrences":[{k:o[k] for k in ("cell","repeat","stage","evidence","rects","details","stable")} for o in obs]}
        suppression=suppression_for(f,cfg["suppressions"])
        if suppression:f["status"]="suppressed";f["suppression"]=suppression
        result.append(f)
    order={"confirmed":0,"candidate":1,"suppressed":2}
    return sorted(result,key=lambda f:(order[f["status"]],f["rule"],f["id"]))


def finalize(root: Path, data: dict, cfg: dict) -> None:
    data["findings"]=aggregate(data,cfg)
    from .gate import plan_checks, evaluate
    data.setdefault("cell_plan",[c["id"] for c in data["cells"]])
    data.setdefault("check_plan",plan_checks(cfg,cfg["journeys"],data["cell_plan"]))
    for cell in data["cells"]:
        ss=[s for s in data["snapshots"] if s["meta"]["browser"]==cell["browser"] and s["meta"]["device"]==cell["device"]]
        gaps=[g for s in ss for g in s["gaps"]]
        blocking={"required_detector_missing","required_detector_failed","capture_limit","detector_limit",
                  "unstable_layout","alignment_contract","overlay_contract","fonts_pending","baseline_incompatible","required_performance_missing",
                  "frame_unavailable","frame_nested","sticky_contract","focused_clipped_control"}
        skipped=any(c["status"] in ("not_run","blocked") for c in data["checks"] if c["cell"]==cell["id"])
        cell["complete"]=not cell["errors"] and cell["observed_scenes"]==cell["expected_scenes"] and not skipped and not any(g["kind"] in blocking for g in gaps)
        cell["scope_gaps"]=gaps
        relevant=[f for f in data["findings"] if any(o["cell"]==cell["id"] for o in f["occurrences"])]
        cell["confirmed"]=sum(f["status"]=="confirmed" and cell["id"] in f["reproduced_cells"] for f in relevant)
        cell["candidates"]=sum(f["status"]!="suppressed" and cell["id"] not in f["reproduced_cells"] for f in relevant)
        cell["failed_checks"]=sum(c["status"]=="failed" for c in data["checks"] if c["cell"]==cell["id"])
        cell["performance_failures"]=sum(s.get("performance",{}).get("status")=="failed" for s in ss)
        cell["status"]="incomplete" if not cell["complete"] else "failed" if cell["confirmed"] or cell["failed_checks"] or cell["performance_failures"] else "observed"
    data["cells"].sort(key=lambda c:c["id"])
    data["coverage"]={"expected_cells":len(data["cells"]),"observed_cells":sum(c["observed_scenes"]>0 for c in data["cells"]),
                      "incomplete_cells":sum(not c["complete"] for c in data["cells"]),
                      "state":"incomplete" if any(not c["complete"] for c in data["cells"]) or data["run_gaps"] else "complete",
                      "unit":"browser-device","scope":"configured scenes and bounded rendered observations only"}
    data["summary"]={k:sum(f["status"]==k for f in data["findings"]) for k in ("confirmed","candidate","suppressed")}
    measured=[s['stability'] for s in data['snapshots'] if s.get('stability')]
    data['observation_stability']={
        'measured':len(measured),'unmeasured':len(data['snapshots'])-len(measured),
        'layout_changed':sum(s['layout'] is False for s in measured),
        'state_changed':sum(s['state'] is False for s in measured),
        'content_changed':sum(s['content'] is False for s in measured)}
    data['overlay_observations'] = [
        {'cell': s['meta']['browser']+'-'+s['meta']['device'],
         'stage': s['meta']['stage'], 'repeat': s['repeat'],
         'stable': s['stable'], 'evidence': s['data'], **o}
        for s in data['snapshots'] for o in s.get('overlays', [])]
    data['sticky_observations'] = [
        {'cell': s['meta']['browser']+'-'+s['meta']['device'], 'stage': s['meta']['stage'],
         'scope': s['meta'].get('scope', {}), 'repeat': s['repeat'], 'stable': s['stable'],
         'evidence': s['data'], **o}
        for s in data['snapshots'] for o in s.get('sticky_regions', [])]
    from .business import assess as assess_business
    data["business_result"]=assess_business(root,data,cfg)
    data["gate"]=evaluate(data)
    data["limitations"]=[
        "Confirmed means a repeatable detector/explicit UI-contract violation, not proof of product intent or a guarantee of all defects.",
        "GUI diagnosis uses rendered observations. Opt-in CDP counters and downloaded-file contracts are separately labelled; no source code or backend state was used.",
        "Device profiles are emulations, not physical iOS/Android devices. Firefox mobile uses viewport and touch without is_mobile.",
        "WebKit on Linux is not the Safari browser. Chrome/Edge/Brave share the Chromium engine.",
        "Only open shadow DOM is inspected. Frame interiors, closed shadow DOM, canvas and video need additional visual/manual coverage.",
        "Masking is selective, not a guarantee of anonymization. Use synthetic test accounts and inspect artifacts before sharing.",
        "UI assertions and filename/byte/prefix/hash checks do not prove backend persistence, semantic invoice correctness or business intent. API contracts, when run, are a separate report.",
        "Reports use a locally versioned manifest. wellmanifest/docs could not be verified publicly (404 at review time)."
    ]
    # Occurrences are already retained per finding; drop the redundant full collector finding projection.
    del data["occurrences"]
    atomic_json(root/"report.json",data)
    from .proposals import build
    proposals=build(data,root);atomic_json(root/"proposals.json",proposals)
    markdown(root,data)
    html_report(root,data)
    matrix_csv(root,data)
    junit(root,data)
    descriptor={"schema":"testwins.evidence/v1","execution_id":data.get("execution_id",data["run_id"]),
        "run_id":data["run_id"],"project":data["project"],"created":data["created"],
        "tool_version":data["tool_version"],"app_revision":data.get("app_revision"),
        "gate":{"status":data["gate"]["status"],"exit_code":data["gate"]["exit_code"],
                "reasons":data["gate"]["reasons"]},
        "coverage":{"state":data["coverage"]["state"],"expected_cells":data["coverage"]["expected_cells"],
                    "incomplete_cells":data["coverage"]["incomplete_cells"]},
        "digests":{"report":file_digest(root/"report.json"),"report_schema":"testwins.report/v1",
                   "config":data["config_hash"],
                   "business_result":(data.get("business_result") or {}).get("digest")},
        "note":"A declaration plus recomputable digests; not a signature and not proof of authorship."}
    atomic_json(root/"evidence.json",descriptor)
    inventory=[]
    for p in sorted(root.rglob("*")):
        if p.is_file() and p.name not in ("manifest.json",) and "logs" not in p.relative_to(root).parts:
            inventory.append({"path":p.relative_to(root).as_posix(),"sha256":file_digest(p),"bytes":p.stat().st_size})
    atomic_json(root/"manifest.json",{"schema":"testwins.report-manifest/v1","authority":"none",
        "report":"report.json","report_sha256":file_digest(root/"report.json"),"coverage":data["coverage"],
        "assessment":data["gate"]["status"],"gate":data["gate"],
        "execution_id":descriptor["execution_id"],
        "evidence_descriptor":"evidence.json",
        "app_revision":data.get("app_revision"),
        "business_result":data.get("business_result"),
        "wellmanifest_logs":{"event_schema":"wellmanifest.logs/event/v1","upstream_contract":"0.5.0",
                              "upstream_conformance":"not_executed_here; run standards command with trusted upstream checkout"},
        "wellmanifest_docs":{"status":"unverified","reason":"Public repository returned 404; no conformity claim"},
        "redaction":{"state":"selective_masks_only","requires_review_before_publication":True},"evidence":inventory})


def representative(f: dict,d: dict) -> dict:
    """Prefer evidence where the affected geometry is actually visible, not an off-screen layout measurement."""
    sizes={c["id"]:None for c in d["cells"]}
    for s in d["snapshots"]:
        sizes[s["meta"]["browser"]+"-"+s["meta"]["device"]]=s["meta"]["viewport_profile"]
    def score(o):
        v=sizes.get(o["cell"])
        if not v:return 0
        def fraction(r):
            overlap=max(0,min(v["width"],r["x"]+r["width"])-max(0,r["x"]))*max(0,min(v["height"],r["y"]+r["height"])-max(0,r["y"]))
            return overlap/max(1,r["width"]*r["height"])
        return sum(fraction(r) for r in o["rects"])/max(1,len(o["rects"]))
    return max(f["occurrences"],key=score)


def markdown(root: Path,d: dict) -> None:
    lines=[f"# Testwins — {d['project']}","",f"Run: `{d['run_id']}`", "",
           f"Powtarzalne naruszenia: **{d['summary']['confirmed']}**; kandydaci: **{d['summary']['candidate']}**; "
           f"niepełne komórki: **{d['coverage']['incomplete_cells']}/{d['coverage']['expected_cells']}**.","",]
    if d['gate'].get('confirmation_possible') is False:
        lines += ["> **Uwaga:** `capture.repeats < 2` — potwierdzenie powtarzalności znalezisk wizualnych było niemożliwe (`confirmation_possible: false`).",""]
    lines += ["## Macierz","","| Przeglądarka | Urządzenie | Transport | Stan | Naruszenia | Kandydaci |",
              "|---|---|---|---|---:|---:|"]
    for c in d["cells"]:lines.append(f"| {c['browser']} | {c['device']} | {c['transport']} | {c['status']} | {c['confirmed']} | {c['candidates']} |")
    lines += ['', stability_text(d), '', overlay_text(d), '', sticky_text(d), '']
    lines += ["", "## Bramka obowiązkowych kontraktów", "", f"Wynik: **{d['gate']['status']}**, kod wyjścia: {d['gate']['exit_code']}.",
              f"Wymagane kroki: {d['gate']['expected_checks']}; zaliczone: {d['gate']['passed_checks']}; nieudane: {d['gate']['failed_checks']}; zablokowane/niewykonane: {d['gate']['blocked_checks']}.", ""]
    for c in d['checks']:
        lines.append(f"- {c['cell']} / {c['scene']} / {c['step']} / repeat {c['repeat']}: **{c['status']}**")
        if c.get('ux'):
            u=c['ux'];o=u.get('observations',{})
            lines.append(f"  UX: {u['strategy']} / {u['habit']}; {u['status']}; response ms: {o.get('response_ms')}; feedback ms: {o.get('feedback_ms')}. "
                         f"Unobserved layers: {', '.join(u.get('unobserved_layers', []))}. "
                         f"[Evidence]({c.get('ux_evidence', 'report.json')})")
    for f in d["findings"]:
        lines += ["",f"## {f['rule']} — {f['status']}","",f["title"],"",f["message"],"",f"Stan: `{f['stage']}`. ID: `{f['id']}`.",""]
        for s in f["selectors"]:lines.append("    "+s.replace("\n"," "))
        o=representative(f,d);lines += ["",f"Dowód: [{o['cell']}]({o['evidence'][0]})."]
    lines += ["","## Ograniczenia",""]+d["limitations"]
    (root/"REPORT.md").write_text("\n".join(lines)+"\n","utf-8")


def overlay_text(data: dict) -> str:
    observations=data.get('overlay_observations', [])
    allowed=sum(len(o['coverage']) for o in observations if o['state']=='active' and o['stable'])
    invalid=sum(o['state']=='invalid' for o in observations)
    return (f"Overlay contracts: {len(observations)} observations; {allowed} stable control-coverage observations "
            f"declared intentional; {invalid} invalid relationships. Hit evidence and state are retained in report.json and snapshots.") if observations else ''


def sticky_text(data: dict) -> str:
    observations = data.get('sticky_observations', [])
    hidden = sum(len(o['coverage']) for o in observations if o['state'] == 'active' and o['stable'])
    controls = sum(len(o.get('control_coverage', [])) for o in observations if o['state'] == 'active' and o['stable'])
    invalid = sum(o['state'] == 'invalid' for o in observations)
    ctrl_part = f' and {controls} stable control observations' if controls else ''
    return (f'Sticky regions: {hidden} stable text-range observations{ctrl_part} covered by declared opaque headers; '
            f'{invalid} unverified contracts. Headings, fragment targets and focused controls remain checked. '
            'Scoped coverage evidence is retained in report.json and snapshots.') if observations else ''


def stability_text(data: dict) -> str:
    s=data.get('observation_stability')
    if not s:return 'Brak osobnego pomiaru stabilności geometrii, stanu i treści.'
    return (f"Stabilność obserwacji: {s['measured']} pomiarów, {s['unmeasured']} bez pomiaru. "
            f"Zmiana geometrii: {s['layout_changed']}; stanu detektorów: {s['state_changed']}; "
            f"treści: {s['content_changed']}. Sama zmiana treści przy stałej geometrii "
            "nie oznacza przesunięcia układu. Poprawność treści wymaga osobnego kontraktu.")


def matrix_csv(root: Path,d: dict) -> None:
    with (root/"matrix.csv").open("w",newline="",encoding="utf-8") as h:
        w=csv.writer(h);w.writerow(["finding_id","rule","status","stage",*[c["id"] for c in d["cells"]]])
        for f in d["findings"]:
            w.writerow([f["id"],f["rule"],f["status"],f["stage"],*[sum(o["cell"]==c["id"] for o in f["occurrences"]) or ("not_observed" if c["complete"] else "unknown") for c in d["cells"]]])


def junit(root: Path,d: dict) -> None:
    suite=ET.Element("testsuite",name="testwins")
    for c in d["cells"]:
        test=ET.SubElement(suite,"testcase",name=c["id"],classname="ui.matrix")
        if not c["complete"]:ET.SubElement(test,"error",message="Incomplete execution or evidence; never a pass").text=json.dumps(c["errors"])
        elif c["confirmed"] or c.get("performance_failures"):ET.SubElement(test,"failure",message="Repeated visual violation or explicit performance budget").text="See report.json."
    for c in d["checks"]:
        test=ET.SubElement(suite,"testcase",name=f"{c['cell']}/{c['scene']}/{c['step']}/r{c['repeat']}",classname="ui.required_contract")
        if c['status']=='failed':ET.SubElement(test,'failure',message='Mandatory assertion failed, independent of visual confidence')
        elif c['status']!='passed':ET.SubElement(test,'error',message='Mandatory step blocked or not executed')
    # Anchor gate inconsistencies, including empty or missing matrices.
    test=ET.SubElement(suite,'testcase',name='mandatory-gate',classname='execution.gate')
    if d['gate'].get('confirmation_possible') is False:
        props=ET.SubElement(test,'properties')
        ET.SubElement(props,'property',name='confirmation_possible',value='false')
    if d['gate']['exit_code']:
        ET.SubElement(test,'error' if d['gate']['exit_code']==2 else 'failure',message=d['gate']['status']).text=json.dumps(d['gate']['reasons'])
    suite.set('tests',str(len(suite)))
    suite.set('failures',str(len(suite.findall('testcase/failure'))))
    suite.set('errors',str(len(suite.findall('testcase/error'))))
    ET.ElementTree(suite).write(root/"junit.xml",encoding="utf-8",xml_declaration=True)


def html_report(root: Path,d: dict) -> None:
    e=html.escape
    rows=[]
    for c in d["cells"]:
        rows.append(f"<tr><td>{e(c['browser'])}<small>{e(c['version'] or 'not launched')}</small></td><td>{e(c['device'])}</td><td>{e(c['transport'])}</td><td class='{c['status']}'>{c['status']}</td><td>{c['confirmed']}</td><td>{c['candidates']}</td></tr>")
    cards=[]
    for f in d["findings"]:
        o=representative(f,d);img=o["evidence"][0];annotation=str(Path(img).with_name("annotated.png"))
        cells=", ".join(sorted({x["cell"] for x in f["occurrences"]}))
        cards.append(f"<details class='finding'><summary><span class='badge {f['status']}'>{f['status']}</span> {e(f['title'])}<small>{e(f['rule'])} · {e(f['stage'])}</small></summary><p>{e(f['message'])}</p><pre>{e(chr(10).join(f['selectors']))}</pre><p>{e(cells)}</p><p><a href='{e(img)}'>Screenshot</a> · <a href='{e(o['evidence'][1])}'>DOM / geometry</a></p><a href='{e(annotation)}'><img loading='lazy' src='{e(annotation)}' alt='Annotated screenshot'></a></details>")
    contracts="".join(f"<tr><td>{e(c['cell'])}</td><td>{e(c['scene'])} / {e(c['step'])}</td><td>{c['repeat']}</td><td>{e(c['status'])}</td></tr>" for c in d['checks'])
    ux_rows=[]
    for c in d['checks']:
        if not c.get('ux'):continue
        u=c['ux'];o=u.get('observations',{})
        label=f"{c['cell']} / {c['scene']} / {c['step']} / r{c['repeat']}"
        def ms(value):return '—' if value is None else f'{value:.1f}'
        ux_rows.append(f"<tr><td>{e(label)}</td><td>{e(u['strategy'])} / {e(u['habit'])}</td><td>{e(u['status'])}</td>"
                       f"<td>{ms(o.get('response_ms'))}</td><td>{ms(o.get('feedback_ms'))}</td>"
                       f"<td>{e(', '.join(u.get('unobserved_layers', [])))}</td>"
                       f"<td><a href='{e(c.get('ux_evidence','report.json'))}'>Dowód UX</a></td></tr>")
    ux_table=("<h2>Strategia i reakcje UX</h2><p>Pomiary od zdarzenia wejścia do obserwacji; nie są metryką INP ani badaniem prawdziwych użytkowników.</p>"
              "<div class='scroll'><table><thead><tr><th>Krok</th><th>Strategia / nawyk</th><th>Stan</th><th>Wynik ms</th><th>Feedback ms</th><th>Nieobserwowane warstwy</th><th>Dowody</th></tr></thead><tbody>"
              + ''.join(ux_rows) + '</tbody></table></div>') if ux_rows else ''
    doc=f'''<!doctype html><html lang="pl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self' data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'">
<title>Testwins · {e(d['project'])}</title><style>
:root{{color-scheme:light dark}}body{{font:16px/1.55 system-ui,sans-serif;max-width:1180px;margin:40px auto;padding:0 24px;background:#101622;color:#e1e7ef}}a{{color:#83c7ff}}h1{{font-size:42px;letter-spacing:-1px;margin:8px 0}}.eyebrow{{letter-spacing:3px;font-size:12px;color:#99abc4}}.lead{{max-width:900px;color:#bac6d6}}.metrics{{display:flex;gap:16px;flex-wrap:wrap;margin:28px 0}}.metric{{border:1px solid #35455c;border-radius:12px;padding:20px 28px;min-width:160px}}.metric b{{display:block;font-size:34px}}table{{width:100%;border-collapse:collapse;overflow:auto}}th,td{{padding:13px 10px;text-align:left;border-bottom:1px solid #344155}}small{{display:block;color:#9dadbf;font-size:12px}}.failed,.confirmed{{color:#ff8c9d}}.candidate,.incomplete{{color:#f4c379}}.observed,.suppressed{{color:#99d9c0}}.finding{{margin:14px 0;border:1px solid #35455c;border-radius:10px;padding:18px}}summary{{cursor:pointer;font-weight:600}}.badge{{font-size:11px;text-transform:uppercase;letter-spacing:1px;margin-right:10px}}pre{{white-space:pre-wrap;overflow-wrap:anywhere;background:#1c2636;padding:14px}}img{{max-width:100%;max-height:700px;object-fit:contain;object-position:left top}}input{{box-sizing:border-box;width:100%;padding:14px;font:inherit;border:1px solid #536680;border-radius:8px;background:#182234;color:inherit}}footer{{margin:40px 0;color:#a6b7ca;font-size:13px}}.scroll{{overflow-x:auto}}@media(max-width:600px){{h1{{font-size:30px}}body{{padding:0 14px}}.metric{{flex:1;min-width:100px;padding:12px}}}}
</style><div class="eyebrow">TESTWINS / EVIDENCE FIRST</div><h1>{e(d['project'])}</h1><p class="lead">Powtarzalne naruszenia reguł, kandydaci do oceny i jawne luki pokrycia. Brak znalezionych błędów nie oznacza pełnej poprawności aplikacji.</p><small>{e(d['run_id'])}</small>
<div class="metrics"><div class="metric"><b>{d['summary']['confirmed']}</b>powtarzalnych naruszeń</div><div class="metric"><b>{d['summary']['candidate']}</b>kandydatów do oceny</div><div class="metric"><b>{d['coverage']['incomplete_cells']} / {d['coverage']['expected_cells']}</b>niepełnych komórek</div></div>
{"<p class='incomplete'><strong>Uwaga:</strong> <code>capture.repeats &lt; 2</code> — potwierdzenie powtarzalności znalezisk wizualnych było niemożliwe (<code>confirmation_possible: false</code>).</p>" if d['gate'].get('confirmation_possible') is False else ""}
<p><a href="REPORT.md">Raport Markdown</a> · <a href="report.json">JSON</a> · <a href="matrix.csv">Macierz CSV</a> · <a href="proposals.json">Propozycje Planfile</a> · <a href="manifest.json">Manifest dowodów</a></p>
<h2>Macierz wykonania</h2><div class="scroll"><table><thead><tr><th>Browser / version</th><th>Device</th><th>Transport</th><th>Status</th><th>Confirmed</th><th>Candidates</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>
<p>{e(stability_text(d))}</p><p>{e(overlay_text(d))}</p><p>{e(sticky_text(d))}</p>
<h2>Bramka wykonania: {e(d['gate']['status'])}</h2><p>Kod: {d['gate']['exit_code']} · wymagane: {d['gate']['expected_checks']} · zaliczone: {d['gate']['passed_checks']} · nieudane: {d['gate']['failed_checks']} · niewykonane/zablokowane: {d['gate']['blocked_checks']}</p><div class="scroll"><table><thead><tr><th>Komórka</th><th>Scenariusz / krok</th><th>Powtórzenie</th><th>Stan</th></tr></thead><tbody>{contracts}</tbody></table></div>
{ux_table}
<h2>Obserwacje</h2><input id="filter" aria-label="Filtruj obserwacje" placeholder="Filtruj: overlap, mobile, selektor…">{''.join(cards) or '<p>Brak obserwacji spełniających reguły. Sprawdź pokrycie powyżej.</p>'}
<footer><strong>Authority: none.</strong><p>{'<br>'.join(e(x) for x in d['limitations'])}</p></footer>
<script>document.getElementById('filter').addEventListener('input',e=>{{let q=e.target.value.toLowerCase();document.querySelectorAll('.finding').forEach(x=>x.hidden=!x.textContent.toLowerCase().includes(q))}})</script></html>'''
    (root/"index.html").write_text(doc,"utf-8")
