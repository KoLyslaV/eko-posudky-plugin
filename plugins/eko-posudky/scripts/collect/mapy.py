# -*- coding: utf-8 -*-
"""Own overview maps of the site surroundings, drawn from open data (no screenshots of other tools).

Usage:
  python3 mapy.py --parcely "Název k. ú.: 123/4, st. 56" --okruh 2000 --out vystup/ [--sady situace,zchu,biotopy,uses,pozemky,kultura]

Writes one PNG per map (situace, zchu, biotopy, uses, pozemky, kultura) and mapy.json.
Layers: AOPK ČR (biotopy, ZCHÚ, Natura 2000, ÚSES), ČÚZK (RÚIAN parcels, ZABAGED roads, forest, water, buildings and
cultural or technical points). Vector maps without a base photo; the source line is printed under every map.
Coordinates are S-JTSK (EPSG:5514) as the services return them: x grows to the east, y to the north.
"""
import argparse
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch, Circle  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geodata as G  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import viewpoints  # noqa: E402

ZB = f"{G.CUZK}/ZABAGED_POLOHOPIS/MapServer"
BIOTOP_BARVY = {"T": "#b7d98b", "L": "#2f7d4a", "K": "#a8a24a", "M": "#6fb7c9", "V": "#3b8ed0", "R": "#c9b28a",
                "S": "#cfcfcf", "A": "#d9a066", "N": "#e0c0c0", "X": "#dddddd"}
DRUH_BARVY = {"orná půda": "#e8d9a0", "trvalý travní porost": "#b7d98b", "lesní pozemek": "#2f7d4a", "zahrada": "#d6e6a8",
              "ovocný sad": "#c4d96b", "vodní plocha": "#6fb7c9", "zastavěná plocha a nádvoří": "#c0504d",
              "ostatní plocha": "#d9d9d9", "chmelnice": "#9fcf6a", "vinice": "#b58fd0"}


def _draw(ax, geom, **kw):
    """Draw a (multi)polygon, (multi)line or point geometry."""
    if geom is None or geom.is_empty:
        return
    t = geom.geom_type
    if t in ("Polygon", "MultiPolygon"):
        for p in (geom.geoms if t == "MultiPolygon" else [geom]):
            ax.fill(*p.exterior.xy, **kw)
    elif t in ("LineString", "MultiLineString", "LinearRing"):
        for ln in (geom.geoms if t == "MultiLineString" else [geom]):
            ax.plot(*ln.xy, color=kw.get("edgecolor", "k"), lw=kw.get("lw", 1), zorder=kw.get("zorder", 2))
    elif t in ("Point", "MultiPoint"):
        for p in (geom.geoms if t == "MultiPoint" else [geom]):
            ax.plot(p.x, p.y, marker=kw.get("marker", "o"), ms=kw.get("ms", 4), color=kw.get("color", "k"), zorder=3)
    elif hasattr(geom, "geoms"):
        for g in geom.geoms:
            _draw(ax, g, **kw)


def _frame(uzemi, okruh, title, zdroj, kruhy=(1000,)):
    fig, ax = plt.subplots(figsize=(8.4, 8.4), dpi=130)
    c = uzemi.centroid
    r = okruh + 150
    ax.set_xlim(c.x - r, c.x + r)
    ax.set_ylim(c.y - r, c.y + r)
    ax.set_aspect("equal")
    ax.set_xticks([])
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_color("#888")
    ax.set_facecolor("#f7f5ef")
    if okruh >= 1500:
        for k in kruhy + (okruh,):
            ax.add_patch(Circle((c.x, c.y), k, fill=False, ls="--", lw=0.8, ec="#555", zorder=6))
            ax.text(c.x + k * 0.707, c.y + k * 0.707, f"{k / 1000:g} km", fontsize=7, color="#444", zorder=7,
                    bbox=dict(fc="white", ec="none", alpha=0.7, pad=1))
    ax.set_title(title, fontsize=10, loc="left")
    fig.text(0.01, 0.005, zdroj, fontsize=6.5, color="#444")
    ax.annotate("sever", xy=(0.95, 0.95), xytext=(0.95, 0.88), xycoords="axes fraction", textcoords="axes fraction",
                ha="center", fontsize=9, arrowprops=dict(arrowstyle="-|>", color="#333"))
    return fig, ax


def _site(ax, uzemi):
    _draw(ax, uzemi, facecolor="#e63946", edgecolor="#7a0010", lw=1.2, zorder=8)
    c = uzemi.centroid
    ax.plot(c.x, c.y, marker="o", ms=11, mfc="none", mec="#7a0010", mew=1.4, zorder=8)


def _base(ax, uzemi, okruh):
    """Forest, water and roads from ZABAGED as quiet context."""
    for lid, kw in ((142, dict(facecolor="#dbe8d2", edgecolor="none", zorder=1)),
                    (132, dict(facecolor="#bfdcec", edgecolor="none", zorder=1)),
                    (93, dict(edgecolor="#8bbbd9", lw=0.6, zorder=1)),
                    (79, dict(edgecolor="#777", lw=0.9, zorder=2))):
        try:
            for f in G.vrstva(f"{ZB}/{lid}", uzemi, okruh, max_offset=3):
                _draw(ax, f["geom"], **kw)
        except Exception:
            pass


def _legend(ax, items):
    ax.legend(handles=items, loc="lower left", fontsize=7, framealpha=0.9)


FRAMES = {}      # map name -> where its axes lie in the PNG (for stamping viewpoints later, see viewpoints.py)


def _save(fig, out):
    FRAMES[os.path.splitext(os.path.basename(out))[0]] = viewpoints.pixel_box(fig, fig.axes[0])
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)


SITE_ITEM = Patch(fc="#e63946", ec="#7a0010", label="zájmové území")


def mapa_biotopy(uzemi, okruh, out, zdroj):
    fig, ax = _frame(uzemi, okruh, "Mapování biotopů AOPK ČR v okolí záměru", zdroj)
    _base(ax, uzemi, okruh)
    seen = set()
    for f in G.vrstva(f"{G.AOPK}/Biotopy/BiotopyProhlizecka/MapServer/1", uzemi, okruh, max_offset=3):
        g = str(f["attrs"].get("BIOTOP") or "X")[0].upper()
        seen.add(g)
        _draw(ax, f["geom"], facecolor=BIOTOP_BARVY.get(g, "#ddd"), edgecolor="#777", lw=0.2, alpha=0.9, zorder=2)
    _site(ax, uzemi)
    nm = {"T": "T – trávníky a louky", "L": "L – lesy", "K": "K – křoviny", "M": "M – mokřady", "V": "V – vodní toky a nádrže",
          "R": "R – prameniště a rašeliniště", "S": "S – skály a sutě", "A": "A – alpínská vegetace", "N": "N – sekundární trávníky",
          "X": "X – antropogenní a ruderální biotopy"}
    _legend(ax, [Patch(fc=BIOTOP_BARVY[k], ec="#777", label=nm[k]) for k in BIOTOP_BARVY if k in seen] + [SITE_ITEM])
    _save(fig, out)


def mapa_zchu(uzemi, okruh, out, zdroj, res):
    fig, ax = _frame(uzemi, okruh, "Zvláště chráněná území a Natura 2000", zdroj)
    _base(ax, uzemi, okruh)
    items = []
    spec = (("vzchu", "#6baed6", "velkoplošné ZCHÚ"), ("mzchu", "#d7301f", "maloplošné ZCHÚ"), ("op_mzchu", "#fd8d3c", "ochranné pásmo"),
            ("evl", "#6a51a3", "EVL"), ("po", "#9e9ac8", "ptačí oblast"), ("pp", "#74c476", "přírodní park"))
    for k, col, lab in spec:
        fs = res.get(k) or []
        fs = [f for f in fs if f["vzdalenost"] <= okruh + 150]
        for f in fs:
            _draw(ax, f["geom"], facecolor=col, edgecolor=col, alpha=0.3, zorder=3)
            _draw(ax, f["geom"].boundary, edgecolor=col, lw=1, zorder=4)
        if fs:
            items.append(Patch(fc=col, alpha=0.5, label=lab))
    _site(ax, uzemi)
    _legend(ax, items + [SITE_ITEM])
    _save(fig, out)


def mapa_uses(uzemi, okruh, out, zdroj, res):
    fig, ax = _frame(uzemi, okruh, "Územní systém ekologické stability (data AOPK ČR)", zdroj)
    _base(ax, uzemi, okruh)
    barvy = {"NBC": "#08519c", "NBK": "#3182bd", "RBC": "#006d2c", "RBK": "#41ab5d", "LBC": "#e6550d", "LBK": "#fd8d3c", "IP": "#8c6bb1"}
    items = []
    for k, col in barvy.items():
        fs = [f for f in ((res.get("uses") or {}).get(k) or []) if f["vzdalenost"] <= okruh + 150]
        for f in fs:
            _draw(ax, f["geom"], facecolor=col, edgecolor=col, alpha=0.4, zorder=3)
            _draw(ax, f["geom"].boundary, edgecolor=col, lw=1.2, zorder=4)
        if fs:
            items.append(Patch(fc=col, alpha=0.6, label=k))
    _site(ax, uzemi)
    if not items:
        ax.text(0.5, 0.06, "V okruhu nejsou ve vrstvě AOPK ČR vymezeny prvky ÚSES", transform=ax.transAxes, ha="center", fontsize=8,
                bbox=dict(fc="white", alpha=0.85))
    _legend(ax, items + [SITE_ITEM])
    _save(fig, out)


def mapa_pozemky(uzemi, okruh, out, zdroj):
    fig, ax = _frame(uzemi, okruh, "Druhy pozemků podle katastru nemovitostí", zdroj)
    seen = set()
    for f in G.vrstva(f"{G.CUZK}/RUIAN/MapServer/5", uzemi, okruh, max_offset=1):
        d = G.DRUH_POZEMKU.get(f["attrs"].get("druhpozemkukod"), "jiný")
        seen.add(d)
        _draw(ax, f["geom"], facecolor=DRUH_BARVY.get(d, "#eee"), edgecolor="#888", lw=0.3, zorder=2)
    _site(ax, uzemi)
    _legend(ax, [Patch(fc=DRUH_BARVY.get(d, "#eee"), ec="#888", label=d) for d in sorted(seen)] + [SITE_ITEM])
    _save(fig, out)


def mapa_situace(uzemi, okruh, out, zdroj):
    fig, ax = _frame(uzemi, okruh, "Poloha záměru a okolní zástavba", zdroj)
    _base(ax, uzemi, okruh)
    try:
        for f in G.vrstva(f"{ZB}/99", uzemi, okruh, max_offset=2):
            _draw(ax, f["geom"], facecolor="#b0413e", edgecolor="none", zorder=3)
    except Exception:
        pass
    try:
        for f in G.vrstva(f"{G.CUZK}/RUIAN/MapServer/11", uzemi, okruh):
            p = f["geom"].representative_point()
            ax.text(p.x, p.y, f["attrs"].get("nazev", ""), fontsize=8, ha="center", color="#222", zorder=9,
                    bbox=dict(fc="white", ec="none", alpha=0.7, pad=1))
    except Exception:
        pass
    _site(ax, uzemi)
    _legend(ax, [Patch(fc="#dbe8d2", label="les"), Patch(fc="#bfdcec", label="vodní plocha"), Patch(fc="#b0413e", label="budova"),
                 Line2D([0], [0], color="#777", label="silnice"), SITE_ITEM])
    _save(fig, out)


def mapa_kultura(uzemi, okruh, out, zdroj):
    fig, ax = _frame(uzemi, okruh, "Kulturní a technické prvky krajinné scény (ZABAGED)", zdroj)
    _base(ax, uzemi, okruh)
    spec = ((26, "věž, věžovitá nástavba", "#d62728", "^"), (24, "kříž, sloup kulturního významu", "#8c564b", "P"),
            (25, "mohyla, pomník", "#555555", "s"), (31, "tovární komín", "#1f77b4", "v"), (102, "zámek", "#9467bd", "D"),
            (101, "hrad", "#9467bd", "D"), (103, "zřícenina", "#9467bd", "D"))
    items = []
    for lid, lab, col, mk in spec:
        try:
            fs = G.vrstva(f"{ZB}/{lid}", uzemi, okruh, max_offset=2)
        except Exception:
            continue
        for f in fs:
            _draw(ax, f["geom"].centroid, color=col, marker=mk, ms=6)
        if fs:
            items.append(Line2D([0], [0], marker=mk, color="w", mfc=col, mec=col, label=f"{lab} ({len(fs)})"))
    try:
        trasy = G.vrstva(f"{ZB}/150", uzemi, okruh, max_offset=3)
        for f in trasy:
            _draw(ax, f["geom"], edgecolor="#e8a400", lw=1.4, zorder=3)
        if trasy:
            items.append(Line2D([0], [0], color="#e8a400", label="značená turistická trasa"))
    except Exception:
        pass
    _site(ax, uzemi)
    _legend(ax, items + [SITE_ITEM])
    _save(fig, out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--parcely", action="append", help='"k.ú.: 1/2, st. 3" (repeatable)')
    ap.add_argument("--soubor")
    ap.add_argument("--okruh", type=int, default=2000)
    ap.add_argument("--out", required=True)
    ap.add_argument("--sady", default="situace,zchu,biotopy,uses,pozemky,kultura")
    ap.add_argument("--datum", default="")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    if a.parcely:
        kp = {}
        for spec in a.parcely:
            ku, cisla = spec.split(":", 1)
            kp.setdefault(ku.strip(), []).extend(c.strip() for c in cisla.split(","))
        uzemi, _ = G.parcely(kp)
    else:
        uzemi = G.uzemi_ze_souboru(a.soubor)
    zd = "Zdroj: ČÚZK (RÚIAN, ZABAGED®) a AOPK ČR, otevřená data, vlastní dotaz" + (f" {a.datum}" if a.datum else "")
    sady = a.sady.split(",")
    res = G.analyza(uzemi, a.okruh, 10000, log=lambda *x: None) if {"zchu", "uses"} & set(sady) else {}

    def o(n):
        return os.path.join(a.out, n + ".png")

    if "situace" in sady:
        mapa_situace(uzemi, a.okruh, o("situace"), zd)
    if "zchu" in sady:
        mapa_zchu(uzemi, a.okruh, o("zchu"), zd, res)
    if "biotopy" in sady:
        mapa_biotopy(uzemi, a.okruh, o("biotopy"), zd)
    if "uses" in sady:
        mapa_uses(uzemi, a.okruh, o("uses"), zd, res)
    if "pozemky" in sady:
        mapa_pozemky(uzemi, min(a.okruh, 500), o("pozemky"), zd)
    if "kultura" in sady:
        mapa_kultura(uzemi, a.okruh, o("kultura"), zd)
    with open(os.path.join(a.out, "mapy.json"), "w", encoding="utf-8") as fh:
        json.dump({"sady": sady, "okruh": a.okruh, "zdroj": zd, "frames": FRAMES}, fh, ensure_ascii=False)
    print("maps written to", a.out)


if __name__ == "__main__":
    main()
