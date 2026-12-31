# -*- coding: utf-8 -*-
"""Podklady pro kapitoly přírodních poměrů a chráněných zájmů + mapy.

Použití:
  python3 posudek_data.py --parcely "Název k. ú.: 123/4, st. 56" --out vystup/
  python3 posudek_data.py --parcely "Název k. ú.: 123/4" --parcely "Jiné k. ú.: 2, 7/1" --out vystup/
  python3 posudek_data.py --soubor uzemi.geojson --okruh 2000 --out vystup/

Výstup do --out:
  podklady.md          hotové odstavce pro C.1/C.2 (H67) nebo kap. 4–5 (BP-KR) s citací zdrojů a datem
  chranene_zajmy.md    tabulka „Chráněný zájem / Výskyt“ a seznam prvků s vzdáleností a směrem
  data.json            surová data (pro kontrolu a další zpracování)
  mapa_lokalizace.png, mapa_ortofoto.png, mapa_chranena_uzemi.png
Závislosti: pip install shapely pyproj matplotlib numpy pillow (pyshp pro .shp)
"""
import argparse
import datetime as dt
import io
import json
import os
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geodata as G  # noqa: E402

DNES = dt.date.today().strftime("%-d. %-m. %Y")


def nazev(a):
    for k in ("POPISEK", "NAZEV", "nazev", "NAZ_KOLM", "Název", "NAZEV_BVS"):
        v = a.get(k)
        if v and str(v).strip():
            return str(v).strip()
    return "bez názvu"


def cis(x, des=0):
    """Číslo v české typografii: mezera jako oddělovač tisíců, desetinná čárka."""
    return f"{x:,.{des}f}".replace(",", "\u00a0").replace(".", ",")


def km(m):
    return f"{m} m" if m < 1000 else f"{m / 1000:.1f} km".replace(".", ",")


def uniq(items, key):
    seen, out = set(), []
    for i in items:
        k = key(i)
        if k not in seen:
            seen.add(k)
            out.append(i)
    return out


# ---------------------------------------------------------------- texty
def texty(R, info, uzemi):
    T = []
    src = f"(AOPK ČR, ČÚZK, ČHMÚ, ČGS – veřejné mapové služby, staženo {DNES})"
    # Vymezení území
    if info:
        par = "; ".join(f"{p['parcela']} ({p['druh']}{', ' + p['vyuziti'] if p['vyuziti'] else ''}, {cis(p['vymera_m2'])} m²)"
                        for p in info)
        kus = ", ".join(sorted({f"{p['ku']} ({p['ku_kod']})" for p in info}))
        T.append(("Vymezení území", f"Zájmové území tvoří pozemky p. č. {par} v k. ú. {kus}, celkem "
                  f"{cis(uzemi.area / 10000, 2)} ha (RÚIAN, ČÚZK, {DNES})."))
    # Geomorfologie a geologie
    gm = R.get("geomorf") or []
    s = ""
    if gm:
        a = gm[0]["attrs"]
        s = (f"Geomorfologicky náleží území do soustavy {a['SOUSTAVA']}, podsoustavy {a['PODSOUSTAVA']}, celku {a['CELEK']}, "
             f"podcelku {a['PODCELEK']} a okrsku {a['OKRSEK']} ({a['KOD_GMJ']}; Demek & Mackovčin 2006).")
        if len(gm) > 1:
            s += " Území leží na rozhraní okrsků " + ", ".join(f"{g['attrs']['OKRSEK']} ({g['podil']} %)" for g in gm) + "."
    geo = R.get("geologie")
    if geo:
        s += (f" Horninové podloží tvoří {geo.get('Hornina')} ({geo.get('Horninový typ')}; {geo.get('Útvar', '').strip()}; "
              f"ČGS, GEOČR50).")
    hg = [h for h in R.get("hg_rajony") or [] if h.get("Číslo")]
    if hg:
        s += " Hydrogeologicky leží území v rajónu " + "; ".join(
            f"{h['Číslo']} {h['Název']} ({h['vrstva'].lower()})" for h in hg) + " (ČGS)."
    loz = R.get("loziska")
    if loz is not None:
        s += " V území nejsou evidována ložiska nerostných surovin." if not loz else \
            " V území jsou evidována ložiska: " + ", ".join(nazev(l["attrs"]) for l in loz) + "."
    T.append(("Geomorfologie a geologie", s or "[DOPLNIT – data nedostupná]"))
    # Klima
    kl = R.get("klima") or []
    n = R.get("normaly") or {}
    s = ""
    if kl:
        s = (f"Podle klasifikace Quitta (1971) náleží území do klimatické oblasti {kl[0]['attrs']['KOD_KLO']} "
             f"({kl[0]['attrs']['NAZEV_KLO'].lower()}).")
        if len(kl) > 1:
            s += " Území leží na rozhraní oblastí " + ", ".join(f"{k['attrs']['KOD_KLO']} ({k['podil']} %)" for k in kl) + "."
    if n.get("teplota_C") is not None:
        s += (f" Podle klimatických normálů ČHMÚ za období 1991–2020 (mřížka 1 km) činí průměrná roční teplota "
              f"{str(n['teplota_C']).replace('.', ',')} °C a roční úhrn srážek {n['srazky_mm']:.0f} mm.")
    T.append(("Klima", s + " [DOPLNIT: tabulka charakteristik oblasti podle Quitta (1971)]"))
    # Hydrologie
    tok = (R.get("toky") or [])
    if tok:
        t = tok[0]
        a = t["attrs"]
        chp = a.get("chp", "")
        povodi = "-".join(chp.split("-")[:4]) if chp else None
        s = (f"Nejbližší vodní tok ({nazev(a) if nazev(a) != 'bez názvu' else 'bezejmenný'}, {a.get('typcevt_p', '')}, "
             f"{a.get('vydattok_p', '')}, IDVT {a.get('idvt')}) teče {km(t['vzdalenost'])} {t['smer']} od území"
             + (f"; číslo hydrologického pořadí {chp}, povodí IV. řádu {povodi}" if chp else "") + " (ZABAGED, ČÚZK).")
    else:
        s = "Do vzdálenosti okruhu nebyl v ZABAGED nalezen vodní tok."
    T.append(("Hydrologie", s))
    # Biogeografie
    s = ""
    br = R.get("bioregion") or []
    if br:
        s = "Podle biogeografického členění (Culek et al. 2005, 2013) náleží území do bioregionu " + \
            ", ".join(f"{b['attrs']['BIOREG']} {b['attrs']['NAZEV']}" for b in br)
    bc = R.get("biochora") or []
    if bc:
        s += " a biochory " + ", ".join(f"{b['attrs']['BIOCHORA']} ({b['attrs']['NAZEV_BI'].lower()})" for b in bc)
    fy = R.get("fyto") or []
    if fy:
        s += f". Fytogeograficky leží v okrese {fy[0]['attrs']['FYT_OKR']} {fy[0]['attrs']['NAZEV_FOK']} (Skalický 1988)"
    pv = R.get("ppv") or []
    if pv:
        s += ". Potenciální přirozenou vegetací je " + ", ".join(p['attrs']['NAZEV_MJ'] for p in pv) + " (Neuhäuslová et al. 1998)"
    vse = R.get("biotopy") or []
    bt = uniq([b for b in vse if b["vzdalenost"] == 0], lambda b: b["attrs"].get("BIOTOP_LABEL"))
    if bt:
        s += ". Mapování biotopů AOPK ČR v území vymezuje: " + "; ".join(
            f"{b['attrs'].get('BIOTOP_LABEL')} – {b['attrs'].get('BIOTOP_NAZEV')} ({b['podil']} % území)" for b in bt)
    else:
        s += ". Mapování biotopů AOPK ČR v území žádné biotopy nevymezuje"
    ok = uniq([b for b in vse if b["vzdalenost"] > 0 and str(b["attrs"].get("BIOTOP_LABEL")) not in ("-1", "None")],
              lambda b: (b["attrs"].get("SEGMENT_ID"), b["attrs"].get("BIOTOP_LABEL")))
    if ok:
        s += ". V okolí do 200 m jsou mapovány segmenty: " + "; ".join(
            f"{b['attrs'].get('BIOTOP_LABEL')} {b['attrs'].get('BIOTOP_NAZEV')} (segment {b['attrs'].get('SEGMENT_ID')}, "
            f"{km(b['vzdalenost'])} {b['smer']}, mapováno {b['attrs'].get('DATUM_MAPOVANI')})" for b in ok)
    T.append(("Biogeografie a biotopy", s + "."))
    return T, src


def chranene(R):
    rows, det = [], []

    def add(zajem, vyskyt, polozky):
        rows.append((zajem, vyskyt if isinstance(vyskyt, str) else ("✓" if vyskyt else "X")))
        det.append((zajem, polozky))

    vz = [f"{v['attrs']['KAT']} {v['attrs']['NAZEV']} – {'v území' if v['vzdalenost'] == 0 else km(v['vzdalenost']) + ' ' + v['smer']}"
          for v in R.get("vzchu", [])]
    zo = [f"{z['attrs']['ZONA']}. zóna {z['attrs']['NAZEV']} ({z['podil']} %)" for z in R.get("zonace", [])]
    mz = [f"{m['attrs'].get('POPISEK') or nazev(m['attrs'])} – {km(m['vzdalenost'])} {m['smer']}" for m in R.get("mzchu", [])]
    op = [f"OP {nazev(o['attrs'])} – {'v území' if o['vzdalenost'] == 0 else km(o['vzdalenost']) + ' ' + o['smer']}" for o in R.get("op_mzchu", [])]
    zchu_v = any(v["vzdalenost"] == 0 for v in R.get("vzchu", [])) or any(m["vzdalenost"] <= 50 for m in R.get("mzchu", [])) \
        or any(o["vzdalenost"] == 0 for o in R.get("op_mzchu", []))
    add("Zvláště chráněná území", zchu_v, vz + zo + mz + op)
    n2 = [f"{x['attrs'].get('SITECODE', '')} {x['attrs']['KAT']} {x['attrs']['NAZEV']} – {km(x['vzdalenost'])} {x['smer']}"
          for x in (R.get("evl", []) + R.get("po", []))]
    add("Natura 2000 (pro úplnost)", any(x["vzdalenost"] == 0 for x in R.get("evl", []) + R.get("po", [])), n2[:6])
    vkp = []
    for k, lab in (("toky", "vodní tok"), ("vod_plochy", "vodní plocha"), ("mokrady", "bažina, močál"), ("les", "lesní porost (ZABAGED)")):
        it = R.get(k, [])
        if it:
            vkp.append(f"{lab}: nejblíže {('v území' if it[0]['vzdalenost'] == 0 else km(it[0]['vzdalenost']) + ' ' + it[0]['smer'])}")
    vkp += [f"registrovaný VKP {nazev(v['attrs'])} – {km(v['vzdalenost'])} {v['smer']}" for v in R.get("vkp_reg", [])]
    vkp_v = any(R.get(k) and R[k][0]["vzdalenost"] == 0 for k in ("toky", "vod_plochy", "mokrady", "les", "vkp_reg"))
    if not vkp_v:
        bl = [R[k][0]["vzdalenost"] for k in ("toky", "vod_plochy", "mokrady", "les", "vkp_reg") if R.get(k)]
        if bl and min(bl) <= 100:
            vkp_v = f"✓ v okolí ({km(min(bl))}) – ověř dotčení (výusť, kácení, zásah do OP)"
    add("Významné krajinné prvky", vkp_v, vkp)
    us = []
    for k, (_, lab) in G.USES.items():
        for u in R.get("uses", {}).get(k, [])[:3]:
            us.append(f"{lab} {nazev(u['attrs'])} – {'v území' if u['vzdalenost'] == 0 else km(u['vzdalenost']) + ' ' + u['smer']} (zdroj: {u['attrs'].get('ZDROJ', '–')})")
    add("Územní systém ekologické stability", any(u["vzdalenost"] == 0 for v in R.get("uses", {}).values() for u in v), us)
    mg = [f"biotop ZCHD velkých savců – {km(m['vzdalenost'])} {m['smer']}" for m in R.get("migrace", [])[:1]]
    mg += [f"kolizní úsek obojživelníků {o['attrs'].get('NAZ_KOLM')} ({o['attrs'].get('TAH')} tah, {o['attrs'].get('POC_JEDIN')} jedinců) – {km(o['vzdalenost'])} {o['smer']}"
           for o in R.get("obojz", [])]
    add("Migrace (velcí savci, obojživelníci)", any(m["vzdalenost"] == 0 for m in R.get("migrace", [])), mg)
    rows.append(("Dřeviny rostoucí mimo les", "[DOPLNIT z terénu]"))
    ps = [f"{nazev(p['attrs'])} ({p['attrs'].get('DRUH', '')}) – {km(p['vzdalenost'])} {p['smer']}" for p in R.get("pstrom", [])]
    add("Památné stromy", any(p["vzdalenost"] == 0 for p in R.get("op_pstrom", [])), ps)
    add("Přírodní park", any(p["vzdalenost"] == 0 for p in R.get("pp", [])),
        [f"{nazev(p['attrs'])} – {km(p['vzdalenost'])} {p['smer']}" for p in R.get("pp", [])])
    add("Jeskyně", any(j["vzdalenost"] == 0 for j in R.get("jeskyne", [])),
        [f"{nazev(j['attrs'])} – {km(j['vzdalenost'])} {j['smer']}" for j in R.get("jeskyne", [])])
    rows.append(("Zvláště chráněné nerosty", "X"))
    rows += [("Obecná ochrana rostlin a živočichů", "✓"), ("Ochrana volně žijících ptáků", "✓"),
             ("Zvláště chráněné druhy rostlin a živočichů", "[DOPLNIT z průzkumu a NDOP]")]
    return rows, det


# ---------------------------------------------------------------- mapy
def _podklad(service, bbox, px=1400):
    import numpy as np
    from PIL import Image
    w, h = bbox[2] - bbox[0], bbox[3] - bbox[1]
    size = f"{px},{int(px * h / w)}"
    url = f"{service}/export?" + urllib.parse.urlencode(dict(
        bbox=",".join(map(str, bbox)), bboxSR=5514, imageSR=5514, size=size, format="png", transparent="false", f="image"))
    return np.array(Image.open(io.BytesIO(G._req(url, timeout=300))).convert("RGB"))


def _ramec(ax, bbox, titul):
    import matplotlib.patches as mp
    w = bbox[2] - bbox[0]
    L = next(v for v in (50, 100, 200, 250, 500, 1000, 2000, 5000) if v >= w / 6)
    x0, y0 = bbox[0] + w * 0.04, bbox[1] + (bbox[3] - bbox[1]) * 0.04
    ax.add_patch(mp.Rectangle((x0, y0), L, w * 0.008, color="black"))
    ax.text(x0 + L / 2, y0 + w * 0.015, f"{L} m" if L < 1000 else f"{L // 1000} km", ha="center", fontsize=9,
            bbox=dict(facecolor="white", alpha=0.7, edgecolor="none", pad=1))
    xn, yn = bbox[2] - w * 0.05, bbox[3] - (bbox[3] - bbox[1]) * 0.12
    ax.annotate("sever", xy=(xn, yn + w * 0.06), xytext=(xn, yn - w * 0.012), ha="center", fontsize=9, fontweight="bold",     # "S" read as "south"
                arrowprops=dict(arrowstyle="-|>", color="black", lw=1.5))
    ax.set_xlim(bbox[0], bbox[2]); ax.set_ylim(bbox[1], bbox[3]); ax.set_xticks([]); ax.set_yticks([])
    ax.set_title(titul, fontsize=10)


def _zdroj(ax, text):
    ax.text(0.995, 0.005, text, transform=ax.transAxes, ha="right", va="bottom", fontsize=7,
            bbox=dict(facecolor="white", alpha=0.75, edgecolor="none", pad=1.5))


def _kresli(ax, geom, **kw):
    from shapely.geometry import LineString, MultiLineString, MultiPolygon, Point, Polygon
    gs = getattr(geom, "geoms", [geom])
    lab = kw.pop("label", None)
    for i, g in enumerate(gs):
        k = dict(kw, label=lab if i == 0 else None)
        if isinstance(g, Polygon):
            x, y = g.exterior.xy
            ax.fill(x, y, **{a: b for a, b in k.items() if a in ("alpha", "facecolor", "edgecolor", "lw", "label", "hatch")})
        elif isinstance(g, (LineString,)):
            x, y = g.xy
            ax.plot(x, y, color=k.get("edgecolor", "blue"), lw=k.get("lw", 1.5), label=k.get("label"))
        elif isinstance(g, Point):
            ax.plot(g.x, g.y, "o", color=k.get("edgecolor", "green"), ms=6, label=k.get("label"))


def mapy(R, uzemi, out, okruh, nazev_zameru=""):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    c = uzemi.centroid
    zdroj = f"podklad: ČÚZK; data: AOPK ČR ({DNES})"
    soubory = []
    # 1 lokalizace
    r = 1800
    bb = (c.x - r, c.y - r * 0.7, c.x + r, c.y + r * 0.7)
    fig, ax = plt.subplots(figsize=(10, 7))
    ax.imshow(_podklad(f"{G.CUZK1}/ZTM/MapServer", bb), extent=(bb[0], bb[2], bb[1], bb[3]))
    _kresli(ax, uzemi.buffer(25), facecolor="none", edgecolor="red", lw=2.5, label="zájmové území")
    _ramec(ax, bb, f"Lokalizace zájmového území {nazev_zameru}".strip())
    ax.legend(loc="upper left", fontsize=8); _zdroj(ax, "Zdroj: " + zdroj)
    p = os.path.join(out, "mapa_lokalizace.png"); fig.savefig(p, dpi=150, bbox_inches="tight"); plt.close(fig); soubory.append(p)
    # 2 ortofoto
    x0, y0, x1, y1 = uzemi.bounds
    m = max(x1 - x0, y1 - y0) * 0.6 + 60
    bb = (c.x - m * 1.3, c.y - m, c.x + m * 1.3, c.y + m)
    fig, ax = plt.subplots(figsize=(10, 7.7))
    ax.imshow(_podklad(f"{G.CUZK1}/ORTOFOTO/MapServer", bb), extent=(bb[0], bb[2], bb[1], bb[3]))
    _kresli(ax, uzemi, facecolor="none", edgecolor="yellow", lw=2.5, label="zájmové území")
    _ramec(ax, bb, "Zájmové území na ortofotomapě")
    ax.legend(loc="upper left", fontsize=8); _zdroj(ax, "Zdroj: ortofoto ČÚZK")
    p = os.path.join(out, "mapa_ortofoto.png"); fig.savefig(p, dpi=150, bbox_inches="tight"); plt.close(fig); soubory.append(p)
    # 3 chráněná území a ÚSES
    r = okruh * 1.05
    bb = (c.x - r * 1.3, c.y - r, c.x + r * 1.3, c.y + r)
    fig, ax = plt.subplots(figsize=(10, 7.7))
    ax.imshow(_podklad(f"{G.CUZK1}/ZTM/MapServer", bb), extent=(bb[0], bb[2], bb[1], bb[3]), alpha=0.6)
    styl = [("vzchu", dict(facecolor="none", edgecolor="darkgreen", lw=2, label="CHKO / NP")),
            ("mzchu", dict(facecolor="limegreen", edgecolor="darkgreen", alpha=0.45, lw=1, label="MZCHÚ")),
            ("op_mzchu", dict(facecolor="none", edgecolor="green", lw=1.2, label="ochranné pásmo MZCHÚ")),
            ("evl", dict(facecolor="orange", edgecolor="darkorange", alpha=0.35, lw=1, label="EVL")),
            ("po", dict(facecolor="none", edgecolor="purple", lw=1.5, label="PO"))]
    for k, st in styl:
        for i, f in enumerate(R.get(k, [])):
            s = dict(st); s["label"] = st["label"] if i == 0 else None
            _kresli(ax, f["geom"], **s)
    for k, col in (("NBC", "darkred"), ("NBK", "darkred"), ("RBC", "red"), ("RBK", "red"), ("LBC", "magenta"), ("LBK", "magenta")):
        for i, f in enumerate(R.get("uses", {}).get(k, [])):
            _kresli(ax, f["geom"], facecolor=col, edgecolor=col, alpha=0.25, lw=1,
                    label=(G.USES[k][1] if i == 0 else None))
    _kresli(ax, uzemi.buffer(15), facecolor="none", edgecolor="blue", lw=2.5, label="zájmové území")
    _ramec(ax, bb, "Chráněná území a ÚSES v okolí zájmového území")
    ax.legend(loc="upper left", fontsize=7, framealpha=0.85); _zdroj(ax, "Zdroj: " + zdroj)
    p = os.path.join(out, "mapa_chranena_uzemi.png"); fig.savefig(p, dpi=150, bbox_inches="tight"); plt.close(fig); soubory.append(p)
    return soubory


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--parcely", action="append", help='"Název k. ú.: 926/2, st. 1346" (lze opakovat)')
    ap.add_argument("--soubor", help="GeoJSON/SHP se zájmovým územím")
    ap.add_argument("--okruh", type=int, default=2000, help="okruh pro chráněné zájmy [m]")
    ap.add_argument("--okruh-natura", type=int, default=10000)
    ap.add_argument("--nazev", default="", help="název záměru do map")
    ap.add_argument("--out", default="vystup_geodata")
    ap.add_argument("--bez-map", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    info = []
    if a.parcely:
        kp = {}
        for s in a.parcely:
            ku, _, pc = s.partition(":")
            kp.setdefault(ku.strip(), []).extend(x.strip() for x in pc.split(",") if x.strip())
        uzemi, info = G.parcely(kp)
    elif a.soubor:
        uzemi = G.uzemi_ze_souboru(a.soubor)
    else:
        ap.error("zadejte --parcely nebo --soubor")
    print(f"Zájmové území: {uzemi.area:.0f} m²; dotazy na služby…")
    R = G.analyza(uzemi, a.okruh, a.okruh_natura)
    T, src = texty(R, info, uzemi)
    rows, det = chranene(R)
    with open(os.path.join(a.out, "podklady.md"), "w", encoding="utf-8") as f:
        f.write(f"# Podklady z veřejných geodat ({DNES})\n\nZdroj: {src}\n\n")
        for h, t in T:
            f.write(f"## {h}\n\n{t}\n\n")
        if G.MISSING:
            f.write("## Parcely nenalezené v RÚIAN – [OVĚŘIT]\n\nTyto parcely z podkladů RÚIAN nezná (po vydání dokumentace mohly být sloučeny nebo přečíslovány); "
                    "analýza je z ostatních parcel a z obrysu záměru. Ověřit v katastru nemovitostí: " + "; ".join(G.MISSING) + ".\n\n")
        if R["chyby"]:
            f.write("## Nedostupné vrstvy – [OVĚŘIT]\n\n" + "\n".join(f"- {k}: {v}" for k, v in R["chyby"].items()) + "\n")
    with open(os.path.join(a.out, "chranene_zajmy.md"), "w", encoding="utf-8") as f:
        f.write(f"# Chráněné zájmy – okruh {a.okruh} m (Natura {a.okruh_natura} m), {DNES}\n\n| Chráněný zájem | Výskyt |\n|-|-|\n")
        f.write("\n".join(f"| {z} | {v} |" for z, v in rows) + "\n\n")
        for z, pol in det:
            f.write(f"## {z}\n\n" + ("\n".join(f"- {p}" for p in pol) if pol else "- v okruhu nenalezeno") + "\n\n")
    ser = {k: ([{**{kk: vv for kk, vv in x["attrs"].items() if not str(kk).lower().startswith(("shape", "st_"))},
                 "_vzdalenost_m": x["vzdalenost"], "_smer": x["smer"], "_podil_pct": x["podil"]} for x in v]
               if isinstance(v, list) and v and isinstance(v[0], dict) and "geom" in v[0] else v)
           for k, v in R.items() if k != "uses"}
    ser["uses"] = {k: [{**x["attrs"], "_vzdalenost_m": x["vzdalenost"], "_smer": x["smer"]} for x in v] for k, v in R["uses"].items()}
    ser["parcely"] = info
    ser["nenalezene_parcely"] = list(G.MISSING)
    json.dump(ser, open(os.path.join(a.out, "data.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
    # the site itself (S-JTSK), reused by proximity.py, relief.py, krajina_prvky.py and the analysis step
    from shapely.geometry import mapping
    json.dump({"type": "FeatureCollection", "crs": {"type": "name", "properties": {"name": "EPSG:5514"}},
               "features": [{"type": "Feature", "properties": {"zdroj": "RÚIAN parcely"}, "geometry": mapping(uzemi)}]},
              open(os.path.join(a.out, "zamer_parcely.geojson"), "w", encoding="utf-8"), ensure_ascii=False)
    if not a.bez_map:
        for p in mapy(R, uzemi, a.out, a.okruh, a.nazev):
            print("mapa:", p)
    print("Hotovo:", a.out)


if __name__ == "__main__":
    main()
