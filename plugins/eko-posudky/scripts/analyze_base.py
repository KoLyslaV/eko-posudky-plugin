#!/usr/bin/env python3
"""Analysis step (generic, config-driven): case inputs -> facts, tables, figures, gaps.

Nothing here writes prose. The output is what the synthesis step (the agent writing the chapters) may rely on:

  work/facts.json       measured / looked-up values, each with its source      -> {{f.path}} in chapter files
  work/snippets.json    deterministic Markdown tables (tab_*)                   -> {{s.tab_name}}
  work/figures.json     figure key -> file, caption, source                     -> "Obrázek: key"
  work/gaps.md          contradictions between sources, empty Fusion chapters, missing inputs
  work/kr_candidates.md candidate landscape-character features with distance, direction and visibility (if data exist)

Every block is optional: it runs when its input exists and says so in gaps.md when it does not.
A case may add its own tables in `<case>/analyze_extra.py` with a function
`extend(case, cfg, facts, snippets, figures, gaps)`; use it for anything this generic step does not cover.

Inputs (case dir):
  case.yaml                         hand-entered facts (see references/case-yaml.md)
  kr-ratings.yaml                   landscape-feature ratings (optional)
  inputs/geodata/{data.json, zamer_parcely.geojson, relief.json, krajina_prvky.json, mapa_*.png}
  inputs/kultura/{viditelnost.json, viditelnost_dmr.tif, viditelnost_dmp.tif, viditelnost.png}
  inputs/occurrence/*.csv           NDOP export or GBIF records (columns in references/case-yaml.md)
  inputs/fusion/*.docx              ATI Fusion exports (optional; case.yaml: fusion: {doc_id: file})
  inputs/photos/*, inputs/pd/*.pdf  photographs and project drawings (figures listed in case.yaml)
  work/proximity.json               from proximity.py (distances from the real footprint)

Usage: analyze_base.py <case_dir>
"""
import csv
import json
import math
import re
import shutil
import subprocess
import sys
from collections import Counter, OrderedDict
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent))
import contradictions  # noqa: E402
import viewpoints  # noqa: E402

DIRS = {"S": "sever", "SV": "severovýchod", "V": "východ", "JV": "jihovýchod", "J": "jih", "JZ": "jihozápad",
        "Z": "západ", "SZ": "severozápad", "–": "na ploše", "-": "na ploše", None: "na ploše"}
BEARING = {"S": 0, "SV": 45, "V": 90, "JV": 135, "J": 180, "JZ": 225, "Z": 270, "SZ": 315}
NAMES_USES = {"NBK": "nadregionální biokoridor", "RBC": "regionální biocentrum", "RBK": "regionální biokoridor",
              "LBC": "lokální biocentrum", "LBK": "lokální biokoridor", "IP": "interakční prvek", "NBC": "nadregionální biocentrum"}
NATURAL_BIOTOPE = re.compile(r"[TLRMKS]\d")  # AOPK habitat codes of natural biotopes (not X = anthropogenic)


# ------------------------------------------------------------------ small helpers (also imported by other steps)
def md_table(header, rows):
    esc = lambda x: str(x if x not in (None, "") else "–").replace("|", "/").replace("\n", " ")
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("-" for _ in header) + "|"]
    out += ["| " + " | ".join(esc(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def fmt_dist(m):
    return f"{m / 1000:.1f}".replace(".", ",") + " km" if m >= 1000 else f"{m} m"


def czn(v, d=1):
    return f"{v:.{d}f}".replace(".", ",")


def fd(m, d):
    """Distance and direction in words: '1,6 km sever'; 'na ploše' for 0."""
    return f"{fmt_dist(m)} {DIRS.get(d, d)}" if m else "na ploše"


def latin(l):
    return f"*{l}*" if " sp." not in l else f"*{l.split()[0]}* sp."


def load_yaml(p: Path):
    return yaml.safe_load(p.read_text(encoding="utf-8")) if p.exists() else None


def read_json(p: Path):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


# ------------------------------------------------------------------ visibility sampler (optional, needs numpy + PIL)
class Visibility:
    """Share of visible cells (observer cells from which the building is seen) in a sector / distance band."""

    def __init__(self, vis_json, dmr_tif, dmp_tif):
        import numpy as np
        from PIL import Image
        self.np = np
        self.v = vis_json
        self.dmr = np.array(Image.open(dmr_tif)) > 127
        self.dmp = np.array(Image.open(dmp_tif)) > 127
        self.step = vis_json["krok_m"]
        h, w = self.dmr.shape
        cx, cy = vis_json["stred"]
        x0, y1 = vis_json["bbox"][0], vis_json["bbox"][3]
        xs = x0 + (np.arange(w) + .5) * self.step - cx
        ys = y1 - (np.arange(h) + .5) * self.step - cy
        X, Y = np.meshgrid(xs, ys)
        self.R = np.hypot(X, Y)
        self.B = (np.degrees(np.arctan2(X, Y)) + 360) % 360

    def sector(self, direction, dist_from_boundary, half_width=30, margin=150, site_radius=100):
        np = self.np
        if direction in (None, "–", "-") or dist_from_boundary < 50:
            m = self.R <= max(site_radius, dist_from_boundary + site_radius)
        else:
            d = dist_from_boundary + site_radius
            diff = np.abs((self.B - BEARING[direction] + 180) % 360 - 180)
            m = (self.R >= d - margin) & (self.R <= d + margin) & (diff <= half_width)
        if not m.any():
            return None, None
        return float(self.dmr[m].mean() * 100), float(self.dmp[m].mean() * 100)

    def band(self, r0, r1):
        m = (self.R > r0) & (self.R <= r1)
        return float(self.dmr[m].mean() * 100), float(self.dmp[m].mean() * 100), float(m.sum() * self.step ** 2 / 1e6)


def vis_label(rel, veg, d=None):
    """Verbal class of a visibility share; the thresholds must be stated in the methodology chapter."""
    if rel is None:
        return "–"
    if d == 0:
        return "na ploše záměru"
    if veg >= 25:
        return "✓ viditelné"
    if veg >= 5 or rel >= 25:
        return "◐ částečně"
    return "X mimo plochu viditelnosti"


# ------------------------------------------------------------------ main
def main(case: Path):
    cfg = load_yaml(case / "case.yaml")
    inp, work = case / "inputs", case / "work"
    work.mkdir(exist_ok=True)
    geo = read_json(inp / "geodata" / "data.json")
    if geo is None:
        sys.exit("inputs/geodata/data.json missing: run `eko.py collect` first")
    prox = read_json(work / "proximity.json")
    rel = read_json(inp / "geodata" / "relief.json")
    kp = read_json(inp / "geodata" / "krajina_prvky.json")
    vj = read_json(inp / "kultura" / "viditelnost.json")
    facts, snip, figs, gaps = OrderedDict(), OrderedDict(), OrderedDict(), []
    vis = None
    if vj and (inp / "kultura" / "viditelnost_dmr.tif").exists() and (inp / "kultura" / "viditelnost_dmp.tif").exists() and "bbox" in vj:
        vis = Visibility(vj, inp / "kultura" / "viditelnost_dmr.tif", inp / "kultura" / "viditelnost_dmp.tif")
    elif vj:
        gaps.append("Visibility rasters or bbox missing: re-run `eko.py collect` (viditelnost.py writes the masks); band and sector tables skipped.")
    today = cfg.get("analysis_date", "")

    # ---- site and natural setting ------------------------------------------------------------
    pc = geo["parcely"]
    facts["site"] = {"ku": pc[0]["ku"], "parcely": [p["parcela"] for p in pc], "vymera_m2": int(sum(p["vymera_m2"] for p in pc)),
                     "druhy": [f'{p["parcela"]}: {p["druh"]}' + (f' – {p["vyuziti"]}' if p.get("vyuziti") else "") + f', {int(p["vymera_m2"])} m²' for p in pc],
                     "src": f"RÚIAN, ČÚZK (živý dotaz {today})".replace(" ()", "")}
    roles = cfg.get("parcely_role", {})
    snip["tab_parcely"] = md_table(["Parcela", "Druh pozemku (RÚIAN)", "Výměra [m²]", "Využití podle projektové dokumentace"],
                                   [[p["parcela"], p["druh"] + (f" – {p['vyuziti']}" if p.get("vyuziti") else ""), int(p["vymera_m2"]), roles.get(p["parcela"], "–")] for p in pc])
    if geo.get("klima"):
        k = geo["klima"][0]
        facts["klima"] = {"kod": k["KOD_KLO"], "nazev": k["NAZEV_KLO"], "teplota": geo["normaly"]["teplota_C"], "srazky": round(geo["normaly"]["srazky_mm"]),
                          "src": "AOPK (Quitt 1971); ČHMÚ normály 1991–2020, mřížka 1 km"}
    b, c = geo["bioregion"][0], geo["biochora"][0]
    ppv = geo["ppv"][0]["NAZEV_MJ"] if geo.get("ppv") else ""
    facts["bio"] = {"bioregion": f'{b["BIOREG"]} {b["NAZEV"]}', "biochora": f'{c["BIOCHORA"]} ({c["NAZEV_BI"].strip()})', "ppv": ppv,
                    "fyto": (f'{geo["fyto"][0]["FYT_OKR"]} {geo["fyto"][0]["NAZEV_FOK"]}' if geo.get("fyto") else ""),
                    "src": "AOPK ČR (Culek 2013, Skalický 1988, Neuhäuslová 1998)"}
    if geo.get("geomorf"):
        g = geo["geomorf"][0]
        facts["geomorf"] = {k_: g.get(k_) for k_ in ("SOUSTAVA", "PODSOUSTAVA", "CELEK", "PODCELEK", "OKRSEK", "KOD_GMJ")}
    if rel:
        facts["relief"] = rel
        snip["tab_relief"] = md_table(
            ["Okruh", "Nadmořská výška [m]", "Převýšení [m]", "Průměrný sklon", "Podíl ploch se sklonem > 5°", "Podíl ploch se sklonem > 12°"],
            [[f"{k_[6:]} m", f'{czn(rel[k_]["z_min"], 0)}–{czn(rel[k_]["z_max"], 0)}', czn(rel[k_]["prevyseni"], 0), f'{czn(rel[k_]["sklon_prumer"])}°',
              f'{rel[k_]["podil_nad_5"]} %', f'{rel[k_]["podil_nad_12"]} %'] for k_ in rel if k_.startswith("okruh_")]
            + ([["zájmové území", f'{czn(rel["zamer_z_min"], 0)}–{czn(rel["zamer_z_max"], 0)}', czn(rel["zamer_z_max"] - rel["zamer_z_min"], 0), f'{czn(rel["sklon_zamer"])}°', "–", "–"]]
               if "zamer_z_min" in rel else []))
    if vj:
        facts["vis"] = vj
    # ---- protected areas and interests (own AOPK queries, distances from the site boundary) -------------
    def lst(key):
        return sorted(geo.get(key) or [], key=lambda x: x.get("_vzdalenost_m", 0))
    facts["zonace"] = [{k_: z.get(k_) for k_ in ("ZONA", "NAZEV", "_podil_pct")} for z in lst("zonace")]
    facts["vzchu"] = [{"nazev": z.get("POPISEK") or z.get("NAZEV"), "dist_m": z["_vzdalenost_m"], "dir": z["_smer"], "podil": z.get("_podil_pct")} for z in lst("vzchu")]
    opz = {x.get("NAZEV"): x for x in geo.get("op_mzchu") or []}
    facts["mzchu"] = [{"nazev": z.get("POPISEK") or f'{z.get("KAT", "")} {z.get("NAZEV", "")}'.strip(), "kat": z.get("KAT"), "plocha_ha": round(z["ROZL"], 1) if z.get("ROZL") else None,
                       "dist_m": z["_vzdalenost_m"], "dir": z["_smer"], "op_dist_m": opz.get(z.get("NAZEV"), {}).get("_vzdalenost_m")} for z in lst("mzchu")]
    facts["evl"] = [{"kod": e["SITECODE"], "nazev": e["NAZEV"], "dist_m": e["_vzdalenost_m"], "dir": e["_smer"], "plocha_ha": round(e["ROZL"], 1) if e.get("ROZL") else None} for e in lst("evl")]
    facts["po"] = [{"kod": e["SITECODE"], "nazev": e["NAZEV"], "dist_m": e["_vzdalenost_m"], "dir": e["_smer"]} for e in lst("po")]
    facts["pstromy"] = [{"nazev": p["NAZEV"], "obvod_cm": p.get("OBVOD_V"), "dist_m": p["_vzdalenost_m"], "dir": p["_smer"]} for p in lst("pstrom")]
    facts["obojz"] = [{"nazev": p.get("NAZ_KOLM"), "stav": p.get("STAV"), "dist_m": p["_vzdalenost_m"], "dir": p["_smer"]} for p in lst("obojz")]
    facts["migrace"] = [{"nazev": p["NAZEV_BVS"], "typ": p["TYP_BVS"], "dist_m": p["_vzdalenost_m"], "dir": p["_smer"]} for p in lst("migrace")]
    facts["pp"] = [{"nazev": p["NAZEV"], "kod": p.get("KOD_PRP"), "dist_m": p["_vzdalenost_m"], "podil": p.get("_podil_pct")} for p in lst("pp")]
    facts["none_within"] = {k_: len(geo.get(k_) or []) == 0 for k_ in ("jeskyne", "vkp_reg", "pstrom", "op_pstrom", "obojz", "po", "pp", "migrace", "vzchu", "mzchu", "evl")}
    uses = sorted(((x["_vzdalenost_m"], NAMES_USES.get(k_, k_), x["NAZEV"], x["_smer"], x.get("ZDROJ", "")) for k_, v in (geo.get("uses") or {}).items() for x in v))
    facts["uses"] = [{"typ": t, "nazev": n, "dist_m": d, "dir": s} for d, t, n, s, _ in uses]
    snip["tab_uses"] = md_table(["Prvek ÚSES", "Označení", "Od hranice pozemků", "Zdroj vymezení"], [[t, n, fd(d, s), z] for d, t, n, s, z in uses[:10]])
    if prox:
        facts["prox"] = {"footprint_m2": prox["footprint_area_m2"], "radius_m": prox["radius_m"], "layers": prox["layers"]}
        prox["layers"]["biotopy_natural"] = [r for r in prox["layers"].get("biotopy", []) if NATURAL_BIOTOPE.search(r.get("code") or "")]
        facts["prox"]["layers"] = prox["layers"]
    else:
        gaps.append("work/proximity.json missing: distances in the text are measured from the parcel boundary, not from the real footprint of the works.")
    facts["case"] = {k_: cfg.get(k_) for k_ in ("zamer", "rizeni", "teren", "zpracovatel", "kr") if cfg.get(k_) is not None}

    # ---- automatic overview of protected interests -----------------------------------------------------
    def nearest(lst_, label):
        return f'{label} {fd(lst_[0]["dist_m"], lst_[0]["dir"])}' if lst_ else ""
    ov = [["Zvláště chráněná území (CHKO, NP, NPR, PR, NPP, PP)", "✓" if any(z["dist_m"] == 0 for z in facts["vzchu"] + facts["mzchu"]) else "X",
           "; ".join(x for x in (", ".join(f'{z["nazev"]} – {"záměr leží uvnitř" if z["dist_m"] == 0 else fd(z["dist_m"], z["dir"])}' for z in facts["vzchu"][:3]),
                                 ", ".join(f'{z["nazev"]} {fd(z["dist_m"], z["dir"])}' for z in facts["mzchu"][:3])) if x) or "v okruhu žádná"],
          ["Natura 2000 (EVL, ptačí oblast)", "✓" if any(e["dist_m"] == 0 for e in facts["evl"] + facts["po"]) else "X",
           "; ".join(x for x in (nearest(facts["evl"], "nejblíže EVL " + (facts["evl"][0]["nazev"] if facts["evl"] else "")),
                                 nearest(facts["po"], "ptačí oblast " + (facts["po"][0]["nazev"] if facts["po"] else ""))) if x) or "v okruhu žádná"],
          ["Územní systém ekologické stability", "✓" if any(u["dist_m"] == 0 for u in facts["uses"]) else "X",
           f'nejblíže {facts["uses"][0]["typ"]} {facts["uses"][0]["nazev"]} {fd(facts["uses"][0]["dist_m"], facts["uses"][0]["dir"])}' if facts["uses"] else "v okruhu žádný prvek v centrálních datech"],
          ["Památné stromy", "✓" if any(p["dist_m"] == 0 for p in facts["pstromy"]) else "X", nearest(facts["pstromy"], "nejblíže " + (facts["pstromy"][0]["nazev"] if facts["pstromy"] else "")) or "v okruhu žádný"],
          ["Přírodní park", "✓" if any(p["dist_m"] == 0 for p in facts["pp"]) else "X", f'{facts["pp"][0]["nazev"]} ({fd(facts["pp"][0]["dist_m"], "")}, {facts["pp"][0]["podil"]} %)' if facts["pp"] else "–"],
          ["Migračně významná území (vrstva AOPK; název a typ záznamu)", "✓" if any(m["dist_m"] == 0 for m in facts["migrace"]) else "X", (f'nejblíže „{facts["migrace"][0]["nazev"]}“ ({facts["migrace"][0]["typ"]}) {fd(facts["migrace"][0]["dist_m"], facts["migrace"][0]["dir"])}' if facts["migrace"] else "v okruhu žádné")],
          ["Jeskyně", "X" if facts["none_within"]["jeskyne"] else "✓", "v okruhu žádná" if facts["none_within"]["jeskyne"] else "viz geodata"],
          ["Registrované VKP", "X" if facts["none_within"]["vkp_reg"] else "✓", "v okruhu žádné" if facts["none_within"]["vkp_reg"] else "viz geodata"]]
    if prox and prox["layers"].get("les"):
        les = prox["layers"]["les"][0]
        ov.insert(2, ["Významné krajinné prvky ze zákona (les, vodní tok, vodní plocha, mokřad)", "✓" if les["dist_m"] == 0 else "X",
                      f'les {fd(les["dist_m"], les["dir"])}' + "".join(f'; {lbl} {fd(prox["layers"][k_][0]["dist_m"], prox["layers"][k_][0]["dir"])}'
                                                                      for k_, lbl in (("toky", "vodní tok"), ("vod_plochy", "vodní plocha"), ("mokrady", "mokřad")) if prox["layers"].get(k_))])
    ref_zajmy = ("vlastní měření; les, vodní tok, vodní plocha a mokřad od obrysu záměru, ostatní od hranice pozemků" if prox
                 else "vlastní měření od hranice pozemků")
    snip["tab_zajmy"] = md_table(["Chráněný zájem", "Přímo na ploše záměru (✓ ano, X ne)", f"Poznámka ({ref_zajmy})"], ov)
    gaps.append("tab_zajmy is generated from the geodata only: add the rows that need the biologist's judgement (woody plants outside forest, general protection §5/§5a, "
                "protected species, landscape character) in the chapter text or via analyze_extra.py.")

    # ---- biotopes (AOPK habitat mapping) -----------------------------------------------------------------------
    rows, seen, bio_site, natural = [], set(), [], []
    seg_row = {}
    biotopy = [dict(b_) for b_ in (geo.get("biotopy") or [])]
    if prox:        # distances in the table are measured from the real footprint (same reference as proximity.json)
        near_fp = {}
        for r_ in prox["layers"].get("biotopy", []):
            if r_["segment"] not in near_fp or r_["dist_m"] < near_fp[r_["segment"]]["dist_m"]:
                near_fp[r_["segment"]] = r_
        for b_ in biotopy:
            r_ = near_fp.get(b_["SEGMENT_ID"])
            if r_:
                b_["_vzdalenost_m"], b_["_smer"] = r_["dist_m"], r_["dir"]
                b_["_podil_pct"] = b_.get("_podil_pct") if r_["dist_m"] == 0 else None
        biotopy = [b_ for b_ in biotopy if b_["SEGMENT_ID"] in near_fp]
    for s in sorted(biotopy, key=lambda s: s["_vzdalenost_m"]):
        key = (s["SEGMENT_ID"], s["BIOTOP_SEZ"], s["BIOTOP_NAZEV"])
        natural_ = bool(NATURAL_BIOTOPE.search(s["BIOTOP_SEZ"]))
        if key in seen or s["_vzdalenost_m"] > cfg.get("biotopes_max_dist_m", 150) or (not natural_ and s["_vzdalenost_m"] > 0):
            continue    # table: natural biotopes within the limit + whatever lies on the plot (anthropogenic X-codes elsewhere omitted)
        seen.add(key)
        degr = (s.get("DEGRADACE") or "–").replace("; ", ", ").rstrip(", ")
        row = seg_row.get((s["SEGMENT_ID"], s["BIOTOP_SEZ"]))
        if row:      # AOPK gives a segment of two biotopes as two records with the same code string (e.g. "X12B (50), T3.4D (50)") and the share of the
            #          plot is that of the whole segment: one row, both names, so the share is not read twice (as 2 x 46 %)
            if s["BIOTOP_NAZEV"] not in row[1].split("; "):
                row[1] += "; " + s["BIOTOP_NAZEV"]
            if degr != "–" and degr not in row[5].split("; "):
                row[5] = degr if row[5] == "–" else row[5] + "; " + degr
        else:
            row = [s["BIOTOP_SEZ"], s["BIOTOP_NAZEV"], s["SEGMENT_ID"], s.get("HABIT_SEZ") or "–",
                   fd(s["_vzdalenost_m"], s["_smer"]) + (f' ({s["_podil_pct"]} % plochy)' if s.get("_podil_pct") else ""), degr, s.get("DATUM_MAPOVANI")]
            seg_row[(s["SEGMENT_ID"], s["BIOTOP_SEZ"])] = row
            rows.append(row)
        if s["_vzdalenost_m"] == 0:
            bio_site.append({"segment": s["SEGMENT_ID"], "code": s["BIOTOP_SEZ"], "name": s["BIOTOP_NAZEV"], "podil": s.get("_podil_pct")})
        if NATURAL_BIOTOPE.match(s["BIOTOP_SEZ"]):
            natural.append({"code": s["BIOTOP_SEZ"], "name": s["BIOTOP_NAZEV"], "segment": s["SEGMENT_ID"], "dist_m": s["_vzdalenost_m"], "dir": s["_smer"], "habitat": s.get("HABIT_SEZ")})
    snip["tab_biotopy"] = md_table(["Biotop (podíl %)", "Název", "Segment", "Stanoviště Natura 2000 (%)", "Od obrysu záměru" if prox else "Od hranice pozemků", "Degradace", "Mapováno"], rows)
    facts["biotopy_site"], facts["biotopy_natural"] = bio_site, natural

    # ---- species lists from case.yaml ---------------------------------------------------------------------------
    for key, header, tabname in (("flora", ["Český název", "Latinský název", "Status", "Poznámka"], "tab_flora"),
                                 ("fauna", ["Druh", "Latinský název", "Status", "Poznámka"], "tab_fauna")):
        items = cfg.get(key) or []
        if items:
            snip[tabname] = md_table(header, [[a, latin(b), (c_ or "–"), (d or "–")] for a, b, c_, d in (i + [None] * (4 - len(i)) for i in items)])
            facts[key] = {"n": len(items), "invazni": [i[0] for i in items if len(i) > 2 and i[2] == "invazní"],
                          "nejiste": [i[0] for i in items if "?" in i[0]]}
    dr = cfg.get("dreviny") or {}
    if dr.get("druhy"):
        snip["tab_dreviny"] = md_table(["Český název", "Latinský název", "Poznámka"], [[a, latin(b), n or "–"] for a, b, n in (i + [None] * (3 - len(i)) for i in dr["druhy"])])
    if dr.get("stromy"):
        snip["tab_stromy"] = md_table(["Č.", "Druh", "Průměr kmene [cm]", "Obvod ve 130 cm [cm]", "Poznámka"],
                                      [[t["c"], t["druh"], t.get("prumer", "–"), (f'cca {t["obvod"]}' if str(t["obvod"]).replace(",", "").replace(".", "").isdigit() else str(t["obvod"])) if t.get("obvod") else "–", t.get("pozn", "")] for t in dr["stromy"]])
        facts["stromy"] = {"n": len(dr["stromy"])}
    ob = cfg.get("zamer", {}).get("objekty")
    if ob:
        snip["tab_objekty"] = md_table(["Objekt", "Rozměry", "Výška", "Zastavěná plocha [m²]", "Obestavěný prostor [m³]", "Konstrukce a poznámky"], ob)
    if cfg.get("vyzva_pozadavky"):
        snip["tab_vyzva"] = md_table(["Požadavek výzvy orgánu ochrany přírody", "Kde je řešen"], [[r["txt"], r["kap"]] for r in cfg["vyzva_pozadavky"]])
        for d_ in {r["doc"] for r in cfg["vyzva_pozadavky"] if r.get("doc")}:      # optional per-document view: entries with `doc: kr`
            snip[f"tab_vyzva_{d_}"] = md_table(["Požadavek výzvy orgánu ochrany přírody", "Kde je řešen"], [[r["txt"], r["kap"]] for r in cfg["vyzva_pozadavky"] if r.get("doc") in (None, d_)])

    # ---- occurrence data (NDOP export or GBIF) ---------------------------------------------------------------------
    occ = cfg.get("occurrence")
    if occ:
        occurrence_block(case, cfg, occ, geo, facts, snip, gaps)

    # ---- visibility and relief ----------------------------------------------------------------------------------------
    if vis:
        rows, bands = [], []
        for r0, r1 in ((0, 250), (250, 500), (500, 1000), (1000, 2000), (2000, 3000)):
            if r1 > vj.get("okruh_m", 3000) + 1:
                continue
            a, b_, area = vis.band(r0, r1)
            bands.append({"od": r0, "do": r1, "relief_pct": round(a), "vegetace_pct": round(b_), "plocha_km2": round(area, 2)})
            rows.append([f"{r0}–{r1} m", czn(area, 2), f"{round(a)} %", f"{round(b_)} %"])
        facts["vis_pasma"] = bands
        facts["vis_okruhy"] = {}
        for rad in (1000, 2000, 3000):
            if rad <= vj.get("okruh_m", 3000) + 1:
                a_, b_, ar_ = vis.band(0, rad)
                facts["vis_okruhy"][str(rad)] = {"relief_km2": round(a_ / 100 * ar_, 2), "vegetace_km2": round(b_ / 100 * ar_, 2), "plocha_okruhu_km2": round(ar_, 2),
                                                 "relief_pct": round(a_, 1), "vegetace_pct": round(b_, 1)}
        snip["tab_vis_pasma"] = md_table(["Pásmo od záměru", "Plocha pásma [km²]", "Viditelnost z reliéfu (DMR 5G)", "Viditelnost se zástavbou a porosty (DMP 1G)"], rows)

    # ---- landscape-character features: candidates + ratings -----------------------------------------------------------
    kr_features(case, cfg, geo, kp, vis, prox, facts, snip, gaps)

    # ---- reference exports of other tools (optional): used for the chapter list only; their text, figures and numbers are never copied
    fusion_empty = {}
    for doc_id, rel_path in (cfg.get("fusion") or {}).items():
        import parse_fusion
        d = work / f"fusion_{doc_id}"
        d.mkdir(exist_ok=True)
        fus = parse_fusion.parse(case / rel_path, d)
        fusion_empty[doc_id] = fus["empty_headings"]
    facts["fusion_empty"] = fusion_empty

    # ---- figures: generated maps, visibility map, photographs, project drawings ---------------------------------------------
    figdir = work / "figures"
    figdir.mkdir(exist_ok=True)

    def fig(key, src, caption, source):
        src = Path(src)
        if not src.exists():
            gaps.append(f"figure {key}: file {src} not found")
            return
        dst = figdir / (key + src.suffix)
        shutil.copy(src, dst)
        figs[key] = {"file": str(dst.relative_to(case)), "caption": caption, "source": source}
        stamp_viewpoints(key, dst, figs[key])
    G_, K_, P_ = inp / "geodata", inp / "kultura", inp / "photos"
    vpoints = viewpoints.load_points(case)

    def stamp_viewpoints(key, dst, entry):
        """P1, P2, ... of the landscape-character document go onto the maps that record their frame (kultura, viditelnost); a copy, not the original."""
        if not vpoints or key not in ("kultura", "viditelnost"):
            return
        meta = (read_json(inp / "maps" / "mapy.json") or {}).get("frames", {}).get(key) if key == "kultura" else (read_json(K_ / "viditelnost.json") or {}).get("frame")
        if not meta:
            gaps.append(f"viewpoints are not drawn in the map '{key}': the map was made by an older version without its frame (run `eko.py collect` again)")
            return
        drawn, outside = viewpoints.overlay(dst, meta, vpoints)
        if drawn:
            entry["caption"] += f" {', '.join(drawn)} označují pohledová stanoviště."
        if outside:
            gaps.append(f"viewpoints {', '.join(outside)} lie outside the map '{key}' (the map shows a smaller area): they are not drawn there")
    nm = cfg.get("zamer", {}).get("nazev", "zájmové území")
    fig("lokalizace", G_ / "mapa_lokalizace.png", f"Lokalizace zájmového území ({nm})", f"podklad ČÚZK, vlastní zpracování {today}")
    fig("ortofoto", G_ / "mapa_ortofoto.png", "Zájmové území na ortofotomapě", "ortofoto ČÚZK")
    M_ = inp / "maps"
    zd = f"podklad ČÚZK (ZABAGED®, RÚIAN) a AOPK ČR, vlastní zpracování {today}"
    fig("biotopy", M_ / "biotopy.png", "Přírodní biotopy podle mapování AOPK ČR v okolí záměru", zd)
    fig("uses", M_ / "uses.png", "Územní systém ekologické stability v okolí záměru", zd)
    fig("pozemky", M_ / "pozemky.png", "Druhy pozemků v okolí záměru podle katastru nemovitostí", zd)
    fig("kultura", M_ / "kultura.png", "Značené turistické trasy a kulturní a technické prvky krajinné scény v okolí záměru", zd)
    fig("chranena_uzemi", G_ / "mapa_chranena_uzemi.png", "Chráněná území a Natura 2000 v okolí zájmového území", f"podklad ČÚZK, data AOPK ČR, {today}")
    if vj:
        h = (cfg.get("kr") or {}).get("height_m") or vj.get("vyska_zameru_m") or vj.get("vyska_m", "")
        fig("viditelnost", K_ / "viditelnost.png", f"Viditelnost záměru (výška {str(h).replace('.', ',')} m) – z reliéfu a se započtením porostů a zástavby",
            f"DMR 5G a DMP 1G, ČÚZK; vlastní výpočet {today}")
    for key, p in ((cfg.get("teren") or {}).get("photos") or {}).items():
        fig(key, P_ / p["file"], p["caption"], p.get("source", "foto zpracovatel"))
    for key, spec in (cfg.get("drawings") or {}).items():       # project drawings: PDF page -> PNG
        src = inp / "pd" / spec["file"]
        if src.exists():
            dst = figdir / key
            if not shutil.which("pdftoppm"):
                gaps.append(f"drawing {spec['file']}: poppler (pdftoppm) is not installed; export the page as PNG into inputs/ and list it under figures")
                continue
            subprocess.run(["pdftoppm", "-r", str(spec.get("dpi", 120)), "-f", str(spec.get("page", 1)), "-l", str(spec.get("page", 1)), "-png", "-singlefile", str(src), str(dst)], check=True)
            figs[key] = {"file": str((figdir / (key + ".png")).relative_to(case)), "caption": spec["caption"], "source": spec.get("source", "projektová dokumentace")}
        else:
            gaps.append(f"drawing {spec['file']} not found in inputs/pd")
    for key, spec in (cfg.get("figures") or {}).items():          # any other file under inputs/
        fig(key, inp / spec["file"], spec["caption"], spec.get("source", ""))

    # ---- case-specific extension -----------------------------------------------------------------------------------------
    if (case / "analyze_extra.py").exists():
        import importlib.util
        sp = importlib.util.spec_from_file_location("analyze_extra", case / "analyze_extra.py")
        mod = importlib.util.module_from_spec(sp)
        sp.loader.exec_module(mod)
        mod.extend(case, cfg, facts, snip, figs, gaps)

    # ---- gaps and contradictions ---------------------------------------------------------------------------------------------
    gaps += cfg.get("known_gaps") or []
    lines = ["# Analysis gaps and contradictions\n",
             "Chapters that a reference export fills (geodata) are NOT copied: write them from our own data (`facts.json`); a number that only the export has "
             "is either re-measured from the primary source or left out / marked `[OVĚŘIT]`; each disagreement goes to `case.yaml → contradictions`.\n"]
    if fusion_empty:
        lines += ["## Chapters ATI Fusion left empty (expert content the synthesis must supply)\n"]
        for d_, hs in fusion_empty.items():
            lines += [f"### {d_}\n"] + [f"- {h}" for h in hs] + [""]
    lines += ["## Contradictions between sources (flag for the biologist, do not resolve)\n"] + [f"- **{c['title']}** – {c['sources']}" + (f" Text uses: {c['used']}." if c.get("used") else "") for c in contradictions.entries(cfg)]
    lines += ["", "## Missing inputs and analysis notes (cannot be derived; owner or biologist must supply)\n"] + [f"- {g}" for g in gaps]
    (work / "gaps.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (work / "facts.json").write_text(json.dumps(facts, ensure_ascii=False, indent=1), encoding="utf-8")
    (work / "snippets.json").write_text(json.dumps(snip, ensure_ascii=False, indent=1), encoding="utf-8")
    (work / "figures.json").write_text(json.dumps(figs, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"facts: {len(facts)}; snippets: {len(snip)} ({', '.join(snip)}); figures: {len(figs)}; gaps: {len(gaps)}; contradictions: {len(cfg.get('contradictions') or [])}")


# ------------------------------------------------------------------ occurrence records
# Protection categories of specially protected species: I/II/III (decree 320/2026 Sb., from 1. 1. 2027) and the repealed KO/SO/O
# (decree 395/1992 Sb., annex III; still found in exports and documents from before 2027). The two systems are NOT convertible 1:1.
CAT_NEW = ("I", "II", "III")
CAT_OLD = ("KO", "SO", "O")


def load_ndop(files, gaps):
    """Read every NDOP csv of inputs/occurrence and return (species rows, number of raw records).

    Two layouts are understood and may be mixed:
      summary  : latin, cesky, kategorie, pocet, posledni      (one row per species, as the plugin's own import writes it)
      records  : id, latin, cesky, lokalizace, od, do, autor, kategorie   (one row per finding, as the portal export)
    Record files are aggregated per species (count, last date, union of categories). A species that has a summary row keeps
    the summary values. Taxa that carry only invasive-species list codes (BL, GL, WL) or no category are not 'significant'."""
    def dt(x):
        m = re.match(r"\s*(\d{1,2})\.\s*(\d{1,2})\.\s*(\d{4})\b", x or "")   # portal dates may carry a time ("20.5.2026 11:02")
        return (int(m.group(3)), int(m.group(2)), int(m.group(1))) if m else None
    summary, agg, n_records = {}, {}, 0
    for f in files:
        rows = list(csv.DictReader(open(f, encoding="utf-8-sig")))
        if not rows or "latin" not in rows[0]:
            gaps.append(f"occurrence: {f.name} has no 'latin' column and was skipped")
            continue
        if "pocet" in rows[0]:
            for r in rows:
                if r.get("latin"):
                    summary[r["latin"]] = r
            continue
        n_records += len(rows)
        for r in rows:
            a = agg.setdefault(r["latin"], {"latin": r["latin"], "cesky": r.get("cesky", ""), "cats": set(), "n": 0, "last": None, "lasts": ""})
            a["n"] += 1
            a["cats"].update(c.strip() for c in (r.get("kategorie") or "").split(",") if c.strip())
            d = dt(r.get("od") or r.get("do"))   # the portal dates a finding by the start of its interval ("od"); interval ends would shift 11 of 52 species in a real NDOP export
            if d and (a["last"] is None or d > a["last"]):
                a["last"], a["lasts"] = d, f"{d[2]}. {d[1]}. {d[0]}"
    out = dict(summary)
    for latin_, a in agg.items():          # a summary row keeps its categories and count, but the last date is recomputed from the records
        if latin_ in out and a["lasts"]:
            out[latin_] = {**out[latin_], "posledni": a["lasts"]}
    for latin_, a in agg.items():
        if latin_ in out:
            continue
        cats = sorted(a["cats"])
        if not [c for c in cats if c not in ("BL", "GL", "WL")]:
            continue                      # no protection / Red List category: not a significant species
        out[latin_] = {"latin": latin_, "cesky": a["cesky"], "kategorie": ",".join(cats), "pocet": str(a["n"]), "posledni": a["lasts"]}
    if agg and not summary:
        gaps.append(f"occurrence: only record-level NDOP files found; species were aggregated from {n_records} records "
                    f"(counts and last date computed here; categories as exported). Check the protected-species list against the NDOP portal.")
    return list(out.values()), n_records


def occurrence_block(case, cfg, occ, geo, facts, snip, gaps):
    """NDOP export or GBIF records + the biologist's relation of each species to the site (case.yaml: occurrence.relation).

    CSV columns (UTF-8, header row):  latin, cesky, kategorie (I/II/III, or KO/SO/O in exports from before 2027, plus Red List codes, comma separated, NDOP) , pocet, posledni  -> source: ndop
                                      sci, species, lon, lat, year, date, dataset, basis, recordedBy, cls, kingdom   -> source: gbif
    """
    files = sorted((case / "inputs" / "occurrence").glob(occ.get("glob", "*.csv")))
    if not files:
        gaps.append("occurrence: no csv in inputs/occurrence")
        return
    rel_ = {k_: {**v, "fit": {True: "yes", False: "no"}.get(v["fit"], v["fit"])} for k_, v in (occ.get("relation") or {}).items()}  # YAML reads bare yes/no as booleans
    fit = {"yes": "ano", "possible": "možný", "no": "ne", "?": "?"}
    if occ.get("source") not in ("ndop", "gbif"):      # no default: a missing source used to read as NDOP and the built document then claimed an NDOP export that was never there
        sys.exit("case.yaml: occurrence.source must be 'ndop' (an NDOP export) or 'gbif' (GBIF records); it is missing or unknown")
    if occ["source"] == "ndop":
        rows_csv, n_records = load_ndop(files, gaps)
        if n_records and "records_total" not in occ:
            occ = {**occ, "records_total": n_records}
        sign = [r for r in rows_csv if r.get("latin")]
        protected = [r for r in sign if any(x in CAT_NEW + CAT_OLD for x in r.get("kategorie", "").split(","))]
        cats_seen = {x for r in sign for x in r.get("kategorie", "").split(",")}
        if cats_seen & set(CAT_OLD) and cats_seen & set(CAT_NEW):
            gaps.append("occurrence: the export mixes the old categories KO/SO/O (decree 395/1992 Sb., repealed 1. 1. 2027) and the new I/II/III "
                        "(decree 320/2026 Sb.); they do not convert one to one. Take every category from one source and say in the text which one")
        elif cats_seen & set(CAT_OLD):
            gaps.append("occurrence: the export carries the old categories KO/SO/O (decree 395/1992 Sb., annexes II and III repealed from 1. 1. 2027). "
                        "For a document dated 1. 1. 2027 or later take the category I/II/III of each species from the NDOP filter or from decree 320/2026 Sb. "
                        "(do not convert KO/SO/O by hand); mark it [OVĚŘIT] until read")
        facts["occurrence"] = {"source": "ndop", "records": occ.get("records_total", len(rows_csv)), "significant_species": len(sign), "protected_species": len(protected),
                               "area": occ.get("area"), "query_date": occ.get("query_date"), "src": occ.get("src", "NDOP, AOPK ČR")}
        out, no_rel = [], []
        for r in sorted(protected, key=lambda r: ({"yes": 0, "possible": 1, "no": 2}.get(rel_.get(r["latin"], {}).get("fit", "no"), 3), -int(r.get("pocet") or 0))):
            rr = rel_.get(r["latin"])
            if rr is None:
                no_rel.append(r["latin"])
                rr = {"fit": "?", "relation": "–"}
            out.append([f'{r["cesky"]} ({latin(r["latin"])})', r["kategorie"].replace(",", ", "), f'{r.get("pocet", "")}; {r.get("posledni", "")}', fit[rr["fit"]], rr["relation"]])
        if no_rel:
            gaps.append(f"occurrence.relation (case.yaml) lacks {len(no_rel)} protected species; add fit (yes/possible/no) and one sentence for those "
                        f"the text discusses (at least every species of protection category I/II/III, or KO/SO/O in an older export, with records within the cadastral areas): {', '.join(no_rel)}")
        snip["tab_occurrence"] = md_table(["Druh", "Kategorie", "Nálezů; poslední nález", "Biotop na ploše", "Vztah k záměru"], out)
        snip["tab_occurrence_other"] = md_table(["Druh", "Kategorie", "Nálezů", "Poslední nález"],
                                                [[f'{r["cesky"]} ({latin(r["latin"])})', r["kategorie"].replace(",", ", "), r.get("pocet"), r.get("posledni")] for r in sign if r not in protected])
        facts["occurrence"]["fit"] = {k_: [r["latin"] for r in protected if rel_.get(r["latin"], {}).get("fit") == k_] for k_ in ("yes", "possible", "no")}
        return
    # GBIF: distances from the site polygon
    rows_csv = list(csv.DictReader(open(files[0], encoding="utf-8")))
    from pyproj import Transformer
    from shapely.geometry import Point, shape
    from shapely.ops import unary_union
    site = unary_union([shape(f["geometry"]) for f in read_json(case / "inputs" / "geodata" / "zamer_parcely.geojson")["features"]])
    tr = Transformer.from_crs(4326, 5514, always_xy=True)
    cen = site.centroid
    for r in rows_csv:
        x, y = tr.transform(float(r["lon"]), float(r["lat"]))
        r["_d"] = round(site.distance(Point(x, y)))
        r["_dir"] = ["S", "SV", "V", "JV", "J", "JZ", "Z", "SZ"][int(((math.degrees(math.atan2(x - cen.x, y - cen.y)) + 360) % 360 + 22.5) // 45) % 8]
    radius = occ.get("radius_m", 1500)
    inside = [r for r in rows_csv if r["_d"] <= radius]
    grp = Counter(r.get("cls") for r in inside)
    # key names say what is counted: RECORDS (rows of the download) or SPECIES (distinct names); a text that writes "records" for species (or 690 downloaded for "within 1.5 km") is wrong
    sp = lambda cls: len({r["sci"] for r in inside if r.get("cls") == cls})
    facts["occurrence"] = {"source": "gbif", "records_downloaded": len(rows_csv), f"records_within_{radius}": len(inside), f"species_within_{radius}": len({r["sci"] for r in inside}),
                           "records_by_kingdom": dict(Counter(r.get("kingdom") for r in inside)), "birds_records": grp.get("Aves", 0), "birds_species": sp("Aves"),
                           "insects_records": grp.get("Insecta", 0), "insects_species": sp("Insecta"),
                           "records_within_500": sum(1 for r in inside if r["_d"] <= 500), "src": occ.get("src", "GBIF.org"), "query_date": occ.get("query_date")}
    stat = lambda l: next((v for k_, v in (occ.get("status") or {}).items() if l.startswith(k_)), "–")
    csn = lambda l, sp: next((v for k_, v in (occ.get("cs") or {}).items() if l.startswith(k_)), sp)
    out = []
    for l, rr in rel_.items():
        hits = [r for r in inside if r["sci"].startswith(l)]
        if not hits:
            gaps.append(f"occurrence: no record of {l} within {radius} m (relation entry in case.yaml is stale).")
            continue
        near = min(hits, key=lambda r: r["_d"])
        years = sorted({r["year"] for r in hits if r["year"]})
        out.append([csn(l, near["species"]), latin(l), stat(l), f'{len(hits)}; {years[-1] if years else "–"}', f'{fd(near["_d"], near["_dir"])} ({near["year"] or "bez data"})', fit[rr["fit"]], rr["relation"]])
    out.sort(key=lambda r: ({"ano": 0, "možný": 1, "ne": 2, "?": 3}[r[5]], 0 if r[2].startswith("ZCHD") else 1))
    snip["tab_occurrence"] = md_table(["Druh", "Latinský název", "Ochrana / Červený seznam", "Záznamů; poslední rok", "Nejbližší nález", "Biotop na ploše", "Vztah k záměru"], out)
    close = sorted((r for r in inside if r["_d"] <= 100), key=lambda r: r["_d"])
    snip["tab_occurrence_close"] = md_table(["Druh (latinsky)", "Český název", "Sběr / pozorování", "Vzdálenost od hranice záměru", "Dataset, ochrana"],
                                            [[f'*{r["species"]}*', csn(r["sci"], "–"), (r.get("date") or "")[:10] or r.get("year") or "bez data", fd(r["_d"], r["_dir"]),
                                              (r.get("dataset") or "")[:8] + (f'; {stat(r["sci"])}' if stat(r["sci"]) != "–" else "")] for r in close])
    facts["occurrence"]["records_within_100"] = len(close)
    facts["occurrence"]["nearest"] = [{"species": r["species"], "d": r["_d"]} for r in sorted(inside, key=lambda r: r["_d"])[:5]]


# ------------------------------------------------------------------ landscape-character features
def kr_features(case, cfg, geo, kp, vis, prox, facts, snip, gaps):
    """Resolve kr-ratings.yaml entries to distance/direction/visibility and write the feature table.

    kr-ratings.yaml:  <id>: {label: "...", ref: "mzchu:0" | "evl:0" | "uses:0" | "pp:0" | "kp:<layer>[:i]" | "site",
                             dist_m: n, dir: "SZ"   # instead of ref
                             rating: [význam, cennost, projev, míra vlivu 1-6]}
    Also writes work/kr_candidates.md: every candidate the data offers, so the author can pick and rate.
    """
    work = case / "work"
    cands, cand_xy = [], {}   # cands: (ref, label, dist, dir); cand_xy: ref -> S-JTSK point of the nearest feature (only ZABAGED features have one)
    for i, z in enumerate(facts.get("vzchu", [])):
        cands.append((f"vzchu:{i}", z["nazev"], z["dist_m"], z["dir"]))
    for i, z in enumerate(facts.get("mzchu", [])[:8]):
        cands.append((f"mzchu:{i}", z["nazev"], z["dist_m"], z["dir"]))
    for i, z in enumerate(facts.get("evl", [])[:4]):
        cands.append((f"evl:{i}", f'EVL {z["nazev"]} ({z["kod"]})', z["dist_m"], z["dir"]))
    for i, z in enumerate(facts.get("uses", [])[:6]):
        cands.append((f"uses:{i}", f'{z["typ"]} {z["nazev"]}', z["dist_m"], z["dir"]))
    for i, z in enumerate(facts.get("pstromy", [])[:3]):
        cands.append((f"pstrom:{i}", f'Památný strom {z["nazev"]}', z["dist_m"], z["dir"]))
    for i, z in enumerate(facts.get("pp", [])):
        cands.append((f"pp:{i}", f'Přírodní park {z["nazev"]}', z["dist_m"], "–"))
    for i, z in enumerate(facts.get("migrace", [])[:3]):
        cands.append((f"migrace:{i}", f'Migračně významné území {z["nazev"]}', z["dist_m"], z["dir"]))
    for i, z in enumerate(facts.get("biotopy_natural", [])[:8]):
        cands.append((f"biotop:{i}", f'Biotop {z["code"]} {z["name"]} (segment {z["segment"]})', z["dist_m"], z["dir"]))
    for key, v in (kp or {}).items():
        if isinstance(v, dict) and v.get("nearest"):
            seen_c = set()
            for i, n in enumerate(v["nearest"][:8]):
                sig = (n.get("jmeno") or n.get("silnice") or n.get("nazev") or "", n["dist_m"])
                if sig in seen_c:
                    continue
                seen_c.add(sig)
                extra = ", ".join(str(n[k_]) for k_ in n if k_ not in ("dist_m", "dir", "x", "y"))
                if n.get("x") is not None:
                    cand_xy[f"kp:{key}:{i}"] = (n["x"], n["y"])
                cands.append((f"kp:{key}:{i}", f'{v["label"]}' + (f" ({extra})" if extra else "") + f" – celkem {v.get('n')} do {kp.get('radius_m')} m", n["dist_m"], n["dir"]))
    lines = ["# Candidate landscape-character features (data offer; the author selects and classifies)\n",
             "| ref | label | distance | direction | visibility relief / vegetation |", "|-|-|-|-|-|"]
    for ref, label, d, dr in cands:
        v = vis.sector(dr, d) if vis else (None, None)
        lines.append(f'| {ref} | {label} | {fmt_dist(d) if d else "na ploše"} | {dr} | {"–" if v[0] is None else f"{round(v[0])} % / {round(v[1])} %"} |')
    (work / "kr_candidates.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    ratings = load_yaml(case / "kr-ratings.yaml")
    if not ratings:
        if cands and (cfg.get("kr") or "kr" in (cfg.get("documents") or {})):
            gaps.append("kr-ratings.yaml missing: choose features from work/kr_candidates.md and rate them (Význam, Cennost, Projev, Míra vlivu 1–6).")
        return
    lookup = {}
    for ref, label, d, dr in cands:
        lookup[ref] = (label, d, dr)
    out, calc = [], {}
    for fid, spec in ratings.items():
        if spec.get("ref") == "site":
            label, d, dr = spec.get("label", "Zájmové území"), 0, "–"
        elif spec.get("ref"):
            if spec["ref"] not in lookup:
                gaps.append(f"landscape feature {fid}: ref {spec['ref']} not found in the data")
                continue
            label, d, dr = lookup[spec["ref"]]
            label = spec.get("label", label)
        else:
            label, d, dr = spec["label"], spec["dist_m"], spec.get("dir", "–")
        rr, vv = vis.sector(dr, d) if vis else (None, None)
        calc[fid] = {"label": label, "dist_m": d, "dir": dr, "rel": None if rr is None else round(rr), "veg": None if vv is None else round(vv)}
        # classify the ROUNDED values: the same numbers are printed in every table, so every table gives the same class
        vtxt = "–" if rr is None else (f"{vis_label(calc[fid]['rel'], calc[fid]['veg'], d)}" + ("" if d == 0 else f" ({calc[fid]['rel']} / {calc[fid]['veg']} %)"))
        extra = [spec.get("base_existing", "–")] if any("base_existing" in s for s in ratings.values()) else []
        extra += [spec.get("with_measures", "–")] if any("with_measures" in s for s in ratings.values()) else []
        out.append([fid, label, fd(d, dr), vtxt, *spec["rating"], *extra])
        calc[fid].update({k_: spec[k_] for k_ in ("base_existing", "with_measures") if k_ in spec})
    head = ["Č.", "Znak krajinného rázu", "Vzdálenost od záměru", "Viditelnost (reliéf / s porosty)", "Význam", "Cennost", "Projev", "Míra vlivu (1–6)"]
    if any("base_existing" in s for s in ratings.values()):
        head[-1] = "Míra vlivu vs. prázdná plocha, bez opatření (1–6)"
        head.append("Míra vlivu vs. stávající stavba (1–6)")
    if any("with_measures" in s for s in ratings.values()):
        head.append("Míra vlivu s opatřeními (1–6)")
    snip["tab_znaky"] = md_table(head, out)
    by = Counter(str(spec["rating"][3]) for spec in ratings.values() if spec.get("ref") or spec.get("label"))
    facts["kr_znaky"] = {"n": len(out), "by_rating": {k_: by.get(k_, 0) for k_ in "123456"}, "calc": calc,
                         "max_rating": max((int(spec["rating"][3]) for spec in ratings.values() if str(spec["rating"][3]).isdigit()), default=0),
                         "by_rating_with_measures": dict(Counter(str(spec["with_measures"]) for spec in ratings.values() if "with_measures" in spec))}
    views = (cfg.get("kr") or {}).get("viewpoints")   # [{id, label, ref: <feature id>, type, x, y | lon, lat}]
    if views:
        pts = []
        for vp in views:
            xy = viewpoints.locate(vp, ratings.get(vp["ref"], {}).get("ref"), cand_xy)
            if xy:
                pts.append({"id": vp["id"], "label": vp["label"], "x": xy[0], "y": xy[1]})
            else:
                gaps.append(f"viewpoint {vp['id']} is not drawn in the maps: its feature has no point coordinates (only ZABAGED features from `collect` have them; "
                            "add `x`, `y` in S-JTSK or `lon`, `lat` to the viewpoint in case.yaml)")
        (work / "viewpoints.json").write_text(json.dumps(pts, ensure_ascii=False, indent=1), encoding="utf-8")
    if views and vis:
        rows = []
        for vp in views:
            c_ = calc.get(vp["ref"])
            if c_ is None:
                gaps.append(f"viewpoint {vp['id']}: feature {vp['ref']} is not in kr-ratings.yaml")
                continue
            rows.append([vp["id"], vp["label"], fd(c_["dist_m"], c_["dir"]), vp.get("type", ""), f'{c_["rel"]} % / {c_["veg"]} %', vis_label(c_["rel"], c_["veg"])])
        snip["tab_pohledy"] = md_table(["Č.", "Pohledové stanoviště (veřejně přístupné místo)", "Vzdálenost a směr", "Typ pohledu", "Viditelné buňky: reliéf / s porosty", "Závěr z modelu"], rows)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
