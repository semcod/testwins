from __future__ import annotations
from collections import defaultdict
from statistics import median
from .model import Finding


def intersection(a: dict, b: dict) -> dict:
    x, y = max(a["x"], b["x"]), max(a["y"], b["y"])
    return {"x":x,"y":y,"width":max(0,min(a["x"]+a["width"],b["x"]+b["width"])-x),
            "height":max(0,min(a["y"]+a["height"],b["y"]+b["height"])-y)}


def area(r: dict) -> float: return max(0,r["width"])*max(0,r["height"])


def edge(r: dict, key: str) -> float:
    return {"left":r["x"],"right":r["x"]+r["width"],"top":r["y"],
            "bottom":r["y"]+r["height"],"center_x":r["x"]+r["width"]/2,
            "center_y":r["y"]+r["height"]/2}[key]


def detect(snapshot: dict, cfg: dict, device: dict) -> list[dict]:
    findings: dict[tuple, Finding] = {}
    rules = cfg["rules"]
    def emit(f: Finding) -> None:
        key = (f.rule, tuple(sorted(set(f.selectors))))
        if key not in findings: findings[key] = f
    from .overlays import assess_overlays
    overlay_findings, intentional_coverage = assess_overlays(snapshot, cfg)
    from .sticky import assess_sticky_coverage
    sticky_res = assess_sticky_coverage(snapshot, cfg)
    sticky_findings = sticky_res["findings"]
    hidden_text = sticky_res["hidden_text"]
    partial_text_headers = sticky_res["partial_text_headers"]
    for sel, items in sticky_res["control_coverage"].items():
        intentional_coverage.setdefault(sel, []).extend(items)
    vp = snapshot["viewport"]
    if snapshot["document"]["width"] > vp["width"]+rules["clip_px"]:
        offenders = [n for n in snapshot["nodes"] if n["tag"] not in ("html","body")
                     and n["rect"]["x"]+n["rect"]["width"] > vp["width"]+2
                     and n["rect"]["y"] < vp["height"] and n["rect"]["y"]+n["rect"]["height"]>0]
        offenders.sort(key=lambda n:n["rect"]["width"])
        emit(Finding("TW-VIEWPORT-OVERFLOW","Poziome przepełnienie strony",
             f"Dokument ma {snapshot['document']['width']} CSS px przy widoku {vp['width']} CSS px.",
             ["html"], [n["rect"] for n in offenders[:5]], "high", .96,
             details={"overflow_css_px":snapshot["document"]["width"]-vp["width"],
                      "offenders":[n["selector"] for n in offenders[:10]]}))
    if device["mobile"] and snapshot.get('scope',{}).get('kind') != 'frame' and not snapshot["hasViewportMeta"]:
        emit(Finding("TW-VIEWPORT-META","Brak deklaracji mobilnego viewportu",
             "Mobilna symulacja nie znalazła meta viewport; sprawdź skalowanie tekstu i szerokość układu.",
             ["head"],[],"normal",.7,True))
    # Spatial bucketing, then actual text-range intersection. Never compare generic container boxes.
    grid: dict[tuple,list[int]] = defaultdict(list)
    seen_pairs=set(); budget=150000; comparisons=0
    texts = snapshot["texts"]
    for i,t in enumerate(texts):
        r=t["visibleRect"]
        if (t.get("localClipX") or t.get("localClipY")) and not t.get("intentional"):
            emit(Finding("TW-TEXT-CLIPPED","Tekst obcięty przez CSS overflow",
                 "Widoczny fragment tekstu wychodzi poza obszar przycinania, bez jawnego ellipsis/line-clamp.",
                 [t["selector"]],[t["rect"]],"high",.91,
                 details={"horizontal":t.get("localClipX",False),"vertical":t.get("localClipY",False)}))
        if i in hidden_text: continue
        buckets=[(x,y) for x in range(int(r["x"]//128),int((r["x"]+r["width"])//128)+1)
                 for y in range(int(r["y"]//128),int((r["y"]+r["height"])//128)+1)]
        for b in buckets:
            for j in grid[b]:
                pair=(j,i)
                if pair in seen_pairs: continue
                seen_pairs.add(pair); comparisons+=1
                if comparisons>budget: break
                u=texts[j]
                if t["selector"]==u["selector"]: continue
                if t["selector"] in u.get("ancestors",[]) or u["selector"] in t.get("ancestors",[]): continue
                if bool(t.get("inert") or t.get("ariaHidden")) != bool(u.get("inert") or u.get("ariaHidden")):
                    continue
                t_ov = next((o for o in snapshot.get("overlays", []) if o.get("state") == "active" and (t["selector"] == o.get("overlay") or o.get("overlay") in t.get("ancestors", []))), None)
                if t_ov and any(c["selector"] == u["selector"] or c["selector"] in u.get("ancestors", []) for c in t_ov.get("coverage", [])):
                    continue
                u_ov = next((o for o in snapshot.get("overlays", []) if o.get("state") == "active" and (u["selector"] == o.get("overlay") or o.get("overlay") in u.get("ancestors", []))), None)
                if u_ov and any(c["selector"] == t["selector"] or c["selector"] in t.get("ancestors", []) for c in u_ov.get("coverage", [])):
                    continue
                if i in partial_text_headers and any(u["selector"] == hdr or hdr in u.get("ancestors", []) for hdr in partial_text_headers[i]):
                    continue
                if j in partial_text_headers and any(t["selector"] == hdr or hdr in t.get("ancestors", []) for hdr in partial_text_headers[j]):
                    continue
                overlap=intersection(r,u["visibleRect"])
                fraction=area(overlap)/max(1,min(area(r),area(u["visibleRect"])))
                if overlap["width"]>rules["overlap_px"] and overlap["height"]>rules["overlap_px"] and fraction>rules["overlap_fraction"]:
                    transformed=t.get("transformed") or u.get("transformed")
                    emit(Finding("TW-TEXT-OVERLAP","Nakładające się fragmenty tekstu",
                         "Niezależne zakresy tekstowe mają wspólny obszar. Intencjonalne kompozycje wymagają jawnego wykluczenia.",
                         [t["selector"],u["selector"]],[r,u["visibleRect"]],"high",.68 if transformed else .92,
                         bool(transformed),{"intersection":overlap,"fraction":round(fraction,4)}))
            if comparisons>budget: break
            grid[b].append(i)
        if comparisons>budget:
            snapshot["gaps"].append({"kind":"detector_limit","reason":"Text-pair comparison budget exceeded."});break
    for n in snapshot["nodes"]:
        if n.get("fullyClipped"): continue
        vr=n["visibleRect"]
        if not area(vr): continue
        if n.get("brokenImage"):
            emit(Finding("TW-IMAGE-BROKEN","Obraz nie został wyświetlony",
                         "Element img zakończył ładowanie, ale naturalWidth wynosi zero.",
                         [n["selector"]],[vr],"normal",.97))
        if not n.get("interactive") or n.get("disabled") or n.get("inert"): continue
        hit_samples = n.get("hitSamples", 0)
        if hit_samples and n.get("occluded", 0) / hit_samples >= .6 and not any(
                c["covering"] == n.get("covering", []) and c["occluded"] == n.get("occluded", 0)
                for c in intentional_coverage.get(n["selector"], [])):
            emit(Finding("TW-CONTROL-OCCLUDED","Kontrolka zasłonięta dla kliknięcia",
                         f"Test trafienia wskazał obcy element w {n['occluded']}/{n['hitSamples']} próbek.",
                         [n["selector"]],[vr],"high",.94,details={"covering":n["covering"]}))
        target_size=n.get("targetSize") or vr
        if device["touch"] and (target_size["width"]<rules["target_px"] or target_size["height"]<rules["target_px"]):
            if n["tag"]=="a" and n["display"]=="inline": continue
            emit(Finding("TW-TARGET-SMALL","Mały cel dotykowy — do oceny",
                         "Cel jest mniejszy niż skonfigurowany próg. Reguła nie rozstrzyga wyjątków odstępu ani równoważnych kontrolek.",
                         [n["selector"]],[vr],"low",.60,True,
                         details={"target_size":{"width":target_size["width"],"height":target_size["height"]},
                                  "visible_size":{"width":vr["width"],"height":vr["height"]},
                                  "measurement":"scroll-aware" if n.get("targetSize") else "visible-fragment"}))
    for a in snapshot.get("alignments",[]):
        nodes=a["nodes"]
        if len(nodes)<2:
            snapshot["gaps"].append({"kind":"alignment_contract","reason":f"Alignment group {a['id']} matched fewer than two visible nodes."})
            continue
        values=[edge(n["rect"],a["edge"]) for n in nodes]
        if max(values)-min(values)>a["tolerance"]:
            emit(Finding("TW-ALIGNMENT","Naruszenie kontraktu wyrównania",
                         f"Grupa {a['id']}: rozrzut {max(values)-min(values):.2f} px na krawędzi {a['edge']}.",
                         [n["selector"] for n in nodes],[n["rect"] for n in nodes],"normal",.99,
                         details={"group":a["id"],"edge":a["edge"],"spread":max(values)-min(values),"tolerance":a["tolerance"]}))
    if rules["heuristic_alignment"]:
        groups=defaultdict(list)
        for n in snapshot["nodes"]:
            if not n.get("fullyClipped") and n["tag"] not in ("html","body","span","br") and area(n["visibleRect"]): groups[n["parent"]].append(n)
        for group in groups.values():
            if not 3<=len(group)<=20: continue
            xs=[n["rect"]["x"] for n in group]; widths=[n["rect"]["width"] for n in group]
            if median(widths)<30 or max(widths)-min(widths)>median(widths)*.3: continue
            m=median(xs); outliers=[n for n in group if 4<abs(n["rect"]["x"]-m)<24]
            aligned=[n for n in group if abs(n["rect"]["x"]-m)<=2]
            if len(aligned)>=2 and len(outliers)==1:
                n=outliers[0]
                emit(Finding("TW-ALIGNMENT-CANDIDATE","Możliwe odchylenie od wyrównania rodzeństwa",
                             "Podobne elementy mają wspólną lewą krawędź z jednym odstępstwem; intencja układu nie jest znana.",
                             [n["selector"]],[n["rect"]],"low",.61,True))
    if rules.get("auth_form_standards"):
        for n in snapshot.get("nodes", []):
            if n.get("tag") == "input" and n.get("inputType") == "password":
                vr = n.get("visibleRect") or n.get("rect") or {"x": 0, "y": 0, "width": 0, "height": 0}
                fd = n.get("formDetails")
                if not fd or not fd.get("hasForm"):
                    emit(Finding("TW-AUTH-FORM-NO-PARENT", "Pole hasła poza elementem <form>",
                                 "Pole hasła (input[type=password]) znajduje się poza elementem <form>, co uniemożliwia menedżerom haseł powiązanie formularza logowania.",
                                 [n["selector"]], [vr], "high", 0.95))
                else:
                    form_sel = fd.get("selector") or n["selector"]
                    if fd.get("method") != "post":
                        emit(Finding("TW-AUTH-FORM-METHOD", "Brak atrybutu method='post' w formularzu uwierzytelniania",
                                     f"Formularz logowania ma metodę '{fd.get('method') or 'get'}'; menedżery haseł wymagają method='post' do automatycznego zapisu poświadczeń.",
                                     [form_sel, n["selector"]], [vr], "high", 0.93,
                                     details={"current_method": fd.get("method"), "form": form_sel}))
                    if not fd.get("action"):
                        emit(Finding("TW-AUTH-FORM-ACTION", "Brak atrybutu action w formularzu uwierzytelniania",
                                     "Formularz logowania nie posiada atrybutu action; przeglądarki i menedżery haseł potrzebują ścieżki akcji do skojarzenia poświadczeń z usługą.",
                                     [form_sel, n["selector"]], [vr], "normal", 0.88,
                                     details={"form": form_sel}))
                ac = (n.get("autocomplete") or "").lower()
                if not ac or ac in ("off", "false"):
                    emit(Finding("TW-AUTH-FORM-AUTOCOMPLETE", "Brak atrybutu autocomplete na polu hasła",
                                 "Pole hasła powinno posiadać atrybut autocomplete ('current-password' lub 'new-password'), aby ułatwić zarządzanie poświadczeniami przez przeglądarkę.",
                                 [n["selector"]], [vr], "normal", 0.85, candidate=True))
    if rules.get("duplicate_text", True):
        min_chars = rules.get("duplicate_text_min_chars", 18)
        label_min_chars = rules.get("duplicate_label_min_chars", 14)
        label_min_count = rules.get("duplicate_label_min_count", 3)
        by_text: dict[str, list[dict]] = defaultdict(list)
        for b in snapshot.get("content_blocks", []):
            raw_text = (b.get("text") or "").strip()
            norm = " ".join(raw_text.split()).lower()
            if len(norm) < min(min_chars, label_min_chars):
                continue
            by_text[norm].append(b)
        for norm, items in by_text.items():
            unique_by_sel: dict[str, dict] = {}
            for item in items:
                sel = item.get("selector")
                if sel and sel not in unique_by_sel:
                    unique_by_sel[sel] = item
            distinct = [
                item for sel, item in unique_by_sel.items()
                if not any(other_sel != sel and other_sel in item.get("ancestors", []) for other_sel in unique_by_sel)
            ]
            threshold = 2 if len(norm) >= min_chars else label_min_count
            if len(distinct) >= threshold:
                sample = " ".join((distinct[0].get("text") or "").split())[:120]
                rects = [
                    x["visibleRect"] if area(x.get("visibleRect", {"width": 0, "height": 0})) else x.get("rect", {"x": 0, "y": 0, "width": 0, "height": 0})
                    for x in distinct[:10]
                ]
                emit(Finding(
                    "TW-TEXT-DUPLICATE",
                    "Zduplikowana treść w widoku",
                    f"Fragment treści ({sample!r}) powtarza się {len(distinct)} razy w obrębie widoku.",
                    [x["selector"] for x in distinct[:10]],
                    rects,
                    "normal",
                    0.88,
                    candidate=True,
                    details={"text": sample, "count": len(distinct), "length": len(norm)},
                ))
    if rules.get("duplicate_graphics", True):
        max_graphics = rules.get("duplicate_graphics_max", 1)
        by_sig: dict[str, list[dict]] = defaultdict(list)
        for g in snapshot.get("graphics", []):
            sig = (g.get("signature") or "").strip()
            if sig:
                by_sig[sig].append(g)
        for sig, items in by_sig.items():
            unique_by_sel = {}
            for item in items:
                sel = item.get("selector")
                if sel and sel not in unique_by_sel:
                    unique_by_sel[sel] = item
            distinct = [
                item for sel, item in unique_by_sel.items()
                if not any(other_sel != sel and other_sel in item.get("ancestors", []) for other_sel in unique_by_sel)
            ]
            if len(distinct) > max_graphics:
                kind = distinct[0].get("kind", "graphic")
                rects = [
                    x["visibleRect"] if area(x.get("visibleRect", {"width": 0, "height": 0})) else x.get("rect", {"x": 0, "y": 0, "width": 0, "height": 0})
                    for x in distinct[:10]
                ]
                emit(Finding(
                    "TW-GRAPHIC-DUPLICATE",
                    "Zduplikowana forma graficzna",
                    f"Identyczna forma graficzna ({kind}) powtarza się {len(distinct)} razy w obrębie widoku.",
                    [x["selector"] for x in distinct[:10]],
                    rects,
                    "normal",
                    0.89,
                    candidate=True,
                    details={"kind": kind, "count": len(distinct), "signature": sig[:120]},
                ))
    return overlay_findings + sticky_findings + [f.to_dict() for f in findings.values()]


def from_axe(result: dict) -> list[dict]:
    """Convert axe-core violations into Finding dicts with contrast measurements and bounding rects."""
    out=[]
    for violation in result.get("violations",[]):
        vid = violation["id"]
        for n in violation.get("nodes",[]):
            data = n.get("data") if isinstance(n.get("data"), dict) else {}
            rect = n.get("rect")
            rects = [rect] if isinstance(rect, dict) else []
            if vid == "color-contrast" and "contrastRatio" in data:
                msg = (
                    f"Kontrast {data['contrastRatio']}:1 (wymagane {data.get('expectedContrastRatio', '4.5:1')}) "
                    f"· fg={data.get('fgColor')} bg={data.get('bgColor')}"
                )
            elif n.get("failureSummary"):
                msg = str(n["failureSummary"]).splitlines()[0][:200]
            else:
                msg = "Automatyczna reguła dostępności: " + vid
            details = {"axe_id": vid, "impact": violation.get("impact"), "helpUrl": violation.get("helpUrl", "")}
            if data:
                details["data"] = {k: data[k] for k in ("fgColor", "bgColor", "contrastRatio", "expectedContrastRatio", "fontSize", "fontWeight") if k in data}
                if not details["data"]:
                    del details["data"]
            if n.get("failureSummary"):
                details["failureSummary"] = str(n["failureSummary"])[:400]
            out.append(Finding(
                "TW-AXE-" + vid.upper(),
                violation.get("help", vid),
                msg,
                [str(s) for s in n.get("target",[])],
                rects,
                "high" if violation.get("impact") in ("serious","critical") else "normal",
                .98,
                details=details,
            ).to_dict())
    return out
