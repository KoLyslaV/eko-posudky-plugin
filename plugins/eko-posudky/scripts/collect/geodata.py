# -*- coding: utf-8 -*-
"""Veřejná geodata pro biologické posudky (AOPK, ČÚZK, ČHMÚ, ČGS).

Vše v S-JTSK (EPSG:5514), vzdálenosti v metrech. Zdroje se volají přímo přes
ArcGIS REST / otevřená data – žádné API klíče. Potřebné domény viz SKILL.md
(sekce 25).
"""
import json
import math
import os
import re
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

from shapely.geometry import LineString, MultiPolygon, Point, Polygon, shape
from shapely.ops import nearest_points, unary_union

UA = {"User-Agent": "eko-bio-posudky/1.0"}
CUZK = "https://ags.cuzk.gov.cz/arcgis/rest/services"
CUZK1 = "https://ags.cuzk.gov.cz/arcgis1/rest/services"
AOPK = "https://gis.nature.cz/arcgis/rest/services"
CGS = "https://mapy.geology.cz/arcgis/rest/services"
CHMI = "https://opendata.chmi.cz/meteorology/products/grids_CZ/climate_normals/period_1991_2020"

DRUH_POZEMKU = {2: "orná půda", 3: "chmelnice", 4: "vinice", 5: "zahrada", 6: "ovocný sad",
                7: "trvalý travní porost", 10: "lesní pozemek", 11: "vodní plocha",
                13: "zastavěná plocha a nádvoří", 14: "ostatní plocha"}
ZPUSOB_VYUZITI = {27: "neplodná půda", 14: "ostatní komunikace", 15: "silnice", 18: "zeleň",
                  19: "sportoviště a rekreační plocha", 24: "jiná plocha", 26: "manipulační plocha"}


# ---------------------------------------------------------------- HTTP
def _req(url, data=None, timeout=180, pokusy=3):
    body = urllib.parse.urlencode(data).encode() if data else None
    for i in range(pokusy):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=body, headers=UA), timeout=timeout) as r:
                return r.read()
        except (urllib.error.URLError, ConnectionError, TimeoutError):
            if i == pokusy - 1:
                raise
            time.sleep(3 * (i + 1))


def rest(url, **params):
    params.setdefault("f", "json")
    out = json.loads(_req(url, params))
    if isinstance(out, dict) and out.get("error"):
        raise RuntimeError(f"{url}: {out['error']}")
    return out


def esri_to_shape(g):
    if not g:
        return None
    if "rings" in g:
        polys = [Polygon(r).buffer(0) for r in g["rings"] if len(r) >= 4]
        return unary_union(polys) if polys else None
    if "paths" in g:
        return unary_union([LineString(p) for p in g["paths"] if len(p) >= 2])
    if "x" in g:
        return Point(g["x"], g["y"])
    return None


def shape_to_esri(geom):
    geom = geom if not isinstance(geom, Polygon) else MultiPolygon([geom])
    rings = []
    for p in geom.geoms:
        rings.append([list(c) for c in p.exterior.coords])
        rings += [[list(c) for c in i.coords] for i in p.interiors]
    return json.dumps({"rings": rings, "spatialReference": {"wkid": 5514}})


# ---------------------------------------------------------------- zájmové území
def ku_kod(nazev):
    """Kód katastrálního území podle názvu (RÚIAN)."""
    r = rest(f"{CUZK}/RUIAN/MapServer/7/query", where=f"nazev='{nazev}'",
             outFields="kod,nazev", returnGeometry="false")
    feats = r.get("features", [])
    if not feats:
        raise ValueError(f"Katastrální území '{nazev}' nenalezeno v RÚIAN")
    if len(feats) > 1:
        raise ValueError(f"Název k. ú. '{nazev}' není jednoznačný: {[f['attributes'] for f in feats]}")
    return feats[0]["attributes"]["kod"]


def _parcela_where(kod, cislo):
    cislo = cislo.strip()
    st = bool(re.match(r"^st\.?\s*", cislo, re.I))
    c = re.sub(r"^st\.?\s*", "", cislo, flags=re.I)
    kmen, _, pod = c.partition("/")
    w = f"katastralniuzemi={kod} AND kmenovecislo={int(kmen)} AND druhcislovanikod={1 if st else 2}"
    w += f" AND poddelenicisla={int(pod)}" if pod else " AND poddelenicisla IS NULL"
    return w


MISSING = []        # parcels that RÚIAN does not know (merged or renumbered since the project documentation), filled by parcely()


def parcely(ku_parcely):
    """ku_parcely = {'Název k. ú.': ['123/4', 'st. 56'], ...} -> (polygon, seznam parcel).

    Stavební parcely zadávejte s předponou 'st.'. Vrací sjednocený polygon v S-JTSK.
    Parcela, kterou RÚIAN nezná (sloučená nebo přečíslovaná po vydání dokumentace), se vypíše a přeskočí (seznam je v MISSING);
    chyba nastane jen tehdy, když nenajdeme žádnou.
    """
    geoms, info = [], []
    MISSING.clear()
    for ku, cisla in ku_parcely.items():
        kod = ku_kod(ku)
        for c in cisla:
            r = rest(f"{CUZK}/RUIAN/MapServer/5/query", where=_parcela_where(kod, c),
                     outFields="cisloparcely,druhcislovanikod,druhpozemkukod,zpusobyvyuzitipozemku,vymeraparcely",
                     returnGeometry="true", outSR="5514")
            fs = r.get("features", [])
            if not fs:
                MISSING.append(f"{ku}: {c}")
                print(f"VAROVÁNÍ: parcela {c} v k. ú. {ku} není v RÚIAN (sloučená nebo přečíslovaná?); přeskakuji", flush=True)
                continue
            a = fs[0]["attributes"]
            geoms.append(esri_to_shape(fs[0]["geometry"]))
            info.append({"ku": ku, "ku_kod": kod,
                         "parcela": ("st. " if a["druhcislovanikod"] == 1 else "") + a["cisloparcely"],
                         "druh": DRUH_POZEMKU.get(a["druhpozemkukod"], str(a["druhpozemkukod"])),
                         "vyuziti": ZPUSOB_VYUZITI.get(a["zpusobyvyuzitipozemku"]) if a["zpusobyvyuzitipozemku"] else None,
                         "vymera_m2": a["vymeraparcely"]})
    if not geoms:
        raise ValueError("Žádná ze zadaných parcel nebyla v RÚIAN nalezena: " + "; ".join(MISSING))
    return unary_union(geoms), info


def uzemi_ze_souboru(path):
    """GeoJSON (S-JTSK nebo WGS84) nebo SHP (S-JTSK) -> polygon v S-JTSK."""
    if path.lower().endswith((".geojson", ".json")):
        gj = json.load(open(path, encoding="utf-8"))
        feats = gj["features"] if gj.get("type") == "FeatureCollection" else [gj]
        g = unary_union([shape(f.get("geometry", f)) for f in feats])
        x, y = g.representative_point().coords[0]
        if abs(x) <= 180 and abs(y) <= 90:  # WGS84 -> S-JTSK
            from pyproj import Transformer
            from shapely.ops import transform
            t = Transformer.from_crs(4326, 5514, always_xy=True)
            g = transform(t.transform, g)
        return g
    if path.lower().endswith(".shp"):
        import shapefile  # pip install pyshp
        sf = shapefile.Reader(path)
        return unary_union([shape(s.__geo_interface__) for s in sf.shapes()])
    raise ValueError("Podporováno: .geojson/.json, .shp")


# ---------------------------------------------------------------- dotazy na vrstvy
def smer(a, b):
    ang = (math.degrees(math.atan2(b.x - a.x, b.y - a.y)) + 360) % 360
    return ["S", "SV", "V", "JV", "J", "JZ", "Z", "SZ"][int((ang + 22.5) // 45) % 8]


def vrstva(url, uzemi, okruh=0, pole="*", where="1=1", max_offset=2):
    """Prvky vrstvy do vzdálenosti `okruh` m od území, seřazené podle vzdálenosti.

    Každý prvek: attrs, geom, vzdalenost (0 = protíná), smer (od středu území), podil (% plochy území).
    """
    # distance=0 vrací u AOPK chybu 400 → pro průnik se vzdálenost neposílá
    vzd = dict(distance=str(okruh), units="esriSRUnit_Meter") if okruh > 0 else {}
    r = rest(f"{url}/query", geometry=shape_to_esri(uzemi.buffer(0)), geometryType="esriGeometryPolygon",
             inSR="5514", outSR="5514", spatialRel="esriSpatialRelIntersects", where=where, outFields=pole,
             returnGeometry="true", maxAllowableOffset=str(max_offset), **vzd)
    out = []
    c = uzemi.centroid
    for f in r.get("features", []):
        g = esri_to_shape(f.get("geometry"))
        if g is None or g.is_empty:
            continue
        d = uzemi.distance(g)
        p = nearest_points(uzemi, g)[1]
        podil = (uzemi.intersection(g).area / uzemi.area * 100) if d == 0 and g.area > 0 else 0
        out.append({"attrs": f["attributes"], "geom": g, "vzdalenost": round(d),
                    "smer": "–" if d == 0 else smer(c, p), "podil": round(podil)})
    return sorted(out, key=lambda x: x["vzdalenost"])


def identify(service, x, y, layers="all"):
    r = rest(f"{service}/identify", geometry=json.dumps({"x": x, "y": y, "spatialReference": {"wkid": 5514}}),
             geometryType="esriGeometryPoint", sr="5514", layers=layers, tolerance="1",
             mapExtent=f"{x-1000},{y-1000},{x+1000},{y+1000}", imageDisplay="400,400,96", returnGeometry="false")
    return r.get("results", [])


# ---------------------------------------------------------------- klima (ČHMÚ normály 1991–2020, mřížka 1 km)
_CACHE = os.path.join(tempfile.gettempdir(), "eko_bio_chmi")


def _grid(var, name):
    os.makedirs(_CACHE, exist_ok=True)
    base = f"{CHMI}/{var}/13_Annual_1991_2020/{name}"
    for ext in (".tif", ".tfw"):
        p = os.path.join(_CACHE, name + ext)
        if not os.path.exists(p):
            open(p, "wb").write(_req(base + ext, timeout=300))
    return os.path.join(_CACHE, name)


def normaly(x, y):
    """Roční průměrná teplota [°C] a úhrn srážek [mm] z gridů ČHMÚ (UTM 33N, 1 km)."""
    import numpy as np
    from PIL import Image
    from pyproj import Transformer
    ux, uy = Transformer.from_crs(5514, 32633, always_xy=True).transform(x, y)
    out = {}
    for key, var, name in (("teplota_C", "air_temperature_mean", "T_AVG_annual"),
                           ("srazky_mm", "precipitation", "SRA_annual")):
        p = _grid(var, name)
        a, _, _, e, c, f = [float(v) for v in open(p + ".tfw").read().split()]
        arr = np.array(Image.open(p + ".tif"))
        row, col = int((uy - f) / e), int((ux - c) / a)
        v = float(arr[row, col]) if 0 <= row < arr.shape[0] and 0 <= col < arr.shape[1] else None
        out[key] = round(v, 1) if v is not None and v > -1000 else None
    return out


# ---------------------------------------------------------------- souhrnná analýza
L = {  # klíč: (url, pole s názvem, okruh)
    "klima": (f"{AOPK}/PrirodniPomery/Klima/MapServer/0", 0),
    "geomorf": (f"{AOPK}/PrirodniPomery/Geomorfologie/MapServer/4", 0),
    "bioregion": (f"{AOPK}/PrirodniPomery/Biogeografie/MapServer/2", 0),
    "biochora": (f"{AOPK}/PrirodniPomery/Biogeografie/MapServer/1", 0),
    "fyto": (f"{AOPK}/PrirodniPomery/Biogeografie/MapServer/5", 0),
    "ppv": (f"{AOPK}/PrirodniPomery/PotencialVegetace/MapServer/1", 0),
    "biotopy": (f"{AOPK}/Biotopy/BiotopyProhlizecka/MapServer/1", 200),  # území + okolí 200 m
    "vzchu": (f"{AOPK}/UzemniOchrana/ChranUzemi/MapServer/3", "R"),
    "zonace": (f"{AOPK}/UzemniOchrana/ChranUzemi/MapServer/2", 0),
    "mzchu": (f"{AOPK}/UzemniOchrana/ChranUzemi/MapServer/0", "R"),
    "op_mzchu": (f"{AOPK}/UzemniOchrana/ChranUzemi/MapServer/1", "R"),
    "evl": (f"{AOPK}/UzemniOchrana/Natura2000/MapServer/1", "R2"),
    "po": (f"{AOPK}/UzemniOchrana/Natura2000/MapServer/0", "R2"),
    "pp": (f"{AOPK}/ObecnaOchrana/PrirodniPark/MapServer/0", "R"),
    "vkp_reg": (f"{AOPK}/Aplikace/VKP/MapServer/0", "R"),
    "pstrom": (f"{AOPK}/PamatneStromy/PamatneStromy/MapServer/1", "R"),
    "op_pstrom": (f"{AOPK}/PamatneStromy/PamatneStromy/MapServer/5", "R"),
    "jeskyne": (f"{AOPK}/JESO/Jeso/MapServer/1", "R"),
    "migrace": (f"{AOPK}/AplikovanaOchrana/MigraceSavci/MapServer/0", "R"),
    "obojz": (f"{AOPK}/AplikovanaOchrana/DopravaObojzivelnici/MapServer/1", "R"),
    "toky": (f"{CUZK}/ZABAGED_POLOHOPIS/MapServer/93", "R"),
    "vod_plochy": (f"{CUZK}/ZABAGED_POLOHOPIS/MapServer/132", "R"),
    "mokrady": (f"{CUZK}/ZABAGED_POLOHOPIS/MapServer/131", "R"),
    "les": (f"{CUZK}/ZABAGED_POLOHOPIS/MapServer/142", "R"),
}
USES = {"NBC": (f"{AOPK}/ObecnaOchrana/USES/MapServer/0", "nadregionální biocentrum"),
        "NBK": (f"{AOPK}/ObecnaOchrana/USES/MapServer/1", "nadregionální biokoridor"),
        "RBC": (f"{AOPK}/ObecnaOchrana/USES/MapServer/2", "regionální biocentrum"),
        "RBK": (f"{AOPK}/ObecnaOchrana/USES/MapServer/3", "regionální biokoridor"),
        "LBC": (f"{AOPK}/ObecnaOchrana/USES/MapServer/4", "lokální biocentrum"),
        "LBK": (f"{AOPK}/ObecnaOchrana/USES/MapServer/5", "lokální biokoridor"),
        "IP": (f"{AOPK}/ObecnaOchrana/USES/MapServer/6", "interakční prvek")}


def analyza(uzemi, okruh=2000, okruh_natura=10000, log=print):
    """Spustí všechny dotazy. Vrací dict výsledků; chybu jednotlivé vrstvy zapíše a pokračuje."""
    res, chyby = {}, {}
    for k, (url, ok) in L.items():
        r = {0: 0, "R": okruh, "R2": okruh_natura}.get(ok, ok)
        try:
            res[k] = vrstva(url, uzemi, r)
            log(f"  {k}: {len(res[k])}")
        except Exception as e:  # síť / změna služby
            chyby[k] = str(e)
            log(f"  {k}: CHYBA {e}")
    res["uses"] = {}
    for k, (url, _) in USES.items():
        try:
            res["uses"][k] = vrstva(url, uzemi, okruh)
        except Exception as e:
            chyby["uses_" + k] = str(e)
    c = uzemi.centroid
    try:
        res["normaly"] = normaly(c.x, c.y)
    except Exception as e:
        chyby["normaly"] = str(e)
    try:
        geo = identify(f"{CGS}/Geologie/GEOCR50_mobil/MapServer", c.x, c.y, "all:2")
        res["geologie"] = geo[0]["attributes"] if geo else None
    except Exception as e:
        chyby["geologie"] = str(e)
    try:
        hg = identify(f"{CGS}/HydroGeologie/HG_rajony/MapServer", c.x, c.y)
        res["hg_rajony"] = [{"vrstva": h["layerName"], **h["attributes"]} for h in hg]
    except Exception as e:
        chyby["hg_rajony"] = str(e)
    try:
        loz = vrstva(f"{CGS}/Suroviny/loziska_zdroje/MapServer/0", uzemi, 0)
        res["loziska"] = loz
    except Exception as e:
        chyby["loziska"] = str(e)
    res["chyby"] = chyby
    return res
