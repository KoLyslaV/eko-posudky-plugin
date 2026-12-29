#!/usr/bin/env python3
"""Distances from the actual works footprint to the protected interests.

The parcel-based geodata run (collect/posudek_data.py) measures from the whole
parcel. The footprint of the structure is much smaller (for example
45 x 35 m in one corner of a 1.35 ha parcel), so distances from the parcel
overstate the risk to neighbouring meadows. This step re-measures from a
footprint polygon (GeoJSON in S-JTSK, EPSG:5514) with the same live services.

Usage: proximity.py <footprint.geojson> <out.json> [radius_m]
Needs network access to gis.nature.cz and ags.cuzk.gov.cz. The result is cached
in <out.json>; analyze.py reads the cache, so offline reruns still work.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "collect"))
import geodata as G  # noqa: E402  (owner's v5.4 data module, vendored)
from shapely.geometry import shape  # noqa: E402


def run(footprint: Path, out: Path, radius: int = 300) -> dict:
    gj = json.loads(footprint.read_text(encoding="utf-8"))
    from shapely.ops import unary_union
    feats = gj["features"] if gj.get("type") == "FeatureCollection" else [gj]
    uzemi = unary_union([shape(f.get("geometry", f)) for f in feats])   # all features: several buildings are one footprint
    res = {"footprint_area_m2": round(uzemi.area), "radius_m": radius, "layers": {}}
    for key in ("biotopy", "toky", "vod_plochy", "mokrady", "les"):
        url = G.L[key][0]
        rows = []
        for f in G.vrstva(url, uzemi, radius):
            a = f["attrs"]
            rows.append({
                "dist_m": f["vzdalenost"], "dir": f["smer"],
                "name": a.get("jmeno") or a.get("BIOTOP_NAZEV"),
                "code": a.get("BIOTOP_LABEL"), "segment": a.get("SEGMENT_ID"),
                "kind": a.get("typ_vp_p") or a.get("typtoku_p"),
                "regime": a.get("vydattok_p"), "chp": a.get("chp"),
            })
        res["layers"][key] = rows
        print(f"{key}: {len(rows)}; nearest {rows[0]['dist_m'] if rows else '-'} m")
    out.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return res


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 300)
