#!/usr/bin/env python3
"""Candidate landscape-character features from ZABAGED around the site (for the KR document of cases without a Fusion export).

Per layer: number of features within the radius and the nearest few (distance and direction from the site boundary,
selected attributes). Nothing is interpreted here; the synthesis step classifies the features.

Usage: krajina_prvky.py <footprint.geojson> <out.json> [radius_m=3000]
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import geodata as G  # noqa: E402
from shapely.geometry import shape  # noqa: E402
from shapely.ops import nearest_points, unary_union  # noqa: E402

BASE = f"{G.CUZK}/ZABAGED_POLOHOPIS/MapServer"
# key: (layer id, label, attribute fields worth keeping)
LAYERS = {
    "silnice": (79, "Silnice", ["typsil_p", "silnice", "jmeno"]),
    "turisticke_trasy": (150, "Turistická trasa", ["jmeno", "znacka_p", "typtrasy_p"]),
    "elektricke_vedeni": (88, "Elektrické vedení", ["nazev", "napeti", "typ_k", "typ_p"]),
    "stozary": (87, "Stožár elektrického vedení", ["nazev"]),
    "krize": (24, "Kříž, sloup kulturního významu", ["jmeno"]),
    "pomniky": (25, "Mohyla, pomník, náhrobek", ["jmeno"]),
    "veze": (26, "Věž, věžovitá nástavba", ["jmeno", "typ_p"]),
    "zamky": (102, "Zámek", ["jmeno"]),
    "arealy": (114, "Areál účelové zástavby", ["typ_p", "jmeno"]),
    "sady": (135, "Ovocný sad, zahrada", ["typ_p"]),
    "budovy": (99, "Budova (plocha)", ["typ_p", "cislo_domovni"]),
    "linie_vegetace": (15, "Liniová vegetace", ["typ_p"]),
    "ostatni_sidla": (115, "Ostatní plocha v sídlech", ["typ_p"]),
    "casti_obce": ("RUIAN", 11, "Část obce (RÚIAN)", ["nazev"]),
    "domy": ("RUIAN", 3, "Budova s číslem popisným (RÚIAN)", ["cisladomovni", "castobce"], "typstavebnihoobjektukod=1"),
}


def main(footprint: Path, out: Path, radius: int = 3000):
    uz = unary_union([shape(f["geometry"]) for f in json.loads(footprint.read_text(encoding="utf-8"))["features"]])
    res = {}
    for key, spec in LAYERS.items():
        src, lid, label, fields, *where = spec if spec[0] == "RUIAN" else ("ZABAGED", *spec)
        url = f"{G.CUZK}/RUIAN/MapServer/{lid}" if src == "RUIAN" else f"{BASE}/{lid}"
        try:
            fs = G.vrstva(url, uz, radius, where=where[0] if where else "1=1")
        except Exception as e:  # network or service error: record it, do not hide it
            res[key] = {"label": label, "error": str(e)[:160]}
            continue
        keep = []
        for f in fs[:8]:
            a = {k: f["attrs"].get(k) for k in fields if f["attrs"].get(k) not in (None, "")}
            p_ = nearest_points(uz, f["geom"])[1]      # the point of the feature nearest to the site: where a viewpoint on it is drawn in the maps
            keep.append({"dist_m": f["vzdalenost"], "dir": f["smer"], "x": round(p_.x, 1), "y": round(p_.y, 1), **a})
        res[key] = {"label": label, "n": len(fs), "nearest": keep}
        print(f"{key}: {len(fs)} within {radius} m; nearest {keep[0] if keep else '-'}")
    res["radius_m"] = radius
    res["zdroj"] = "ČÚZK ZABAGED® (ags.cuzk.gov.cz), vlastní dotaz"
    out.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 3000)
