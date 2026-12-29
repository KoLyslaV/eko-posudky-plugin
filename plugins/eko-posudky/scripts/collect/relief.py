#!/usr/bin/env python3
"""Relief metrics around the site from the ČÚZK DMR 5G (landscape-character chapters).

Usage: relief.py --parcely "Název k. ú.: 123/4, 12/5" --okruh 1000 --out cases/x/inputs/geodata
Output: relief.json with elevation range, mean slope, share of slopes above 5 and 12 degrees, site elevation and
aspect, plus the same values for a 3 km circle. Source: DMR 5G (ImageServer ags.cuzk.gov.cz/arcgis2), own computation.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import geodata as G  # noqa: E402
from viditelnost import vyska_model  # noqa: E402

ASPECTS = ["S", "SV", "V", "JV", "J", "JZ", "Z", "SZ"]  # Czech compass: S = north, J = south


def metrics(z, krok, mask):
    gy, gx = np.gradient(z, krok)
    slope = np.degrees(np.arctan(np.hypot(gx, gy)))
    v = z[mask & ~np.isnan(z)]
    s = slope[mask & ~np.isnan(slope)]
    return {"z_min": round(float(v.min()), 1), "z_max": round(float(v.max()), 1), "z_mean": round(float(v.mean()), 1),
            "prevyseni": round(float(v.max() - v.min()), 1), "sklon_prumer": round(float(s.mean()), 1),
            "podil_nad_5": round(float((s > 5).mean() * 100)), "podil_nad_12": round(float((s > 12).mean() * 100))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--parcely", required=True)
    ap.add_argument("--okruh", type=int, default=1000)
    ap.add_argument("--krok", type=float, default=10.0)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    kp = {}
    for part in a.parcely.split(";"):
        ku, pc = part.split(":")
        kp.setdefault(ku.strip(), []).extend(x.strip() for x in pc.split(",") if x.strip())
    uzemi, _ = G.parcely(kp)
    c = uzemi.centroid
    R = 3000
    bbox = (c.x - R, c.y - R, c.x + R, c.y + R)
    z = vyska_model("dmr5g", bbox, a.krok)
    h, w = z.shape
    yy, xx = np.mgrid[0:h, 0:w]
    d = np.hypot((xx + .5) * a.krok + bbox[0] - c.x, bbox[3] - (yy + .5) * a.krok - c.y)
    out = {"okruh_%d" % a.okruh: metrics(z, a.krok, d <= a.okruh), "okruh_3000": metrics(z, a.krok, d <= R),
           "zdroj": "ČÚZK DMR 5G, vlastní výpočet (buňka %g m)" % a.krok}
    # site: elevation and aspect of the parcels' own cells
    gy, gx = np.gradient(z, a.krok)
    x0, y0, x1, y1 = uzemi.bounds
    r0, r1 = int((bbox[3] - y1) / a.krok), int((bbox[3] - y0) / a.krok) + 1
    c0, c1 = int((x0 - bbox[0]) / a.krok), int((x1 - bbox[0]) / a.krok) + 1
    sub = z[r0:r1, c0:c1]
    out["zamer_z_min"], out["zamer_z_max"] = round(float(np.nanmin(sub)), 1), round(float(np.nanmax(sub)), 1)
    # downslope direction (aspect): gradient points uphill; image rows grow southwards (y falls)
    mx, my = np.nanmean(gx[r0:r1, c0:c1]), -np.nanmean(gy[r0:r1, c0:c1])  # my > 0 = uphill to the north
    down = np.degrees(np.arctan2(-mx, -my)) % 360  # bearing of the downhill direction, clockwise from north
    out["expozice"] = ASPECTS[int((down + 22.5) // 45) % 8]
    out["sklon_zamer"] = round(float(np.degrees(np.arctan(np.hypot(mx, my)))), 1)
    Path(a.out).mkdir(parents=True, exist_ok=True)
    (Path(a.out) / "relief.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
