#!/usr/bin/env python3
"""Georeference a situation drawing: pixel positions on the drawing -> S-JTSK (EPSG:5514) footprint of the works.

The footprint decides every distance in the assessment, and the client usually delivers it only as a picture (PNG/PDF page
of the situation on the cadastral map). The biologist (or Claude, who looks at the picture) reads a few pixel positions off
the drawing; this tool turns them into a GeoJSON footprint that `eko.py proximity` measures from.

  georef.py <case_dir> --vertices
      list the corner points (v0, v1, ...) of the parcels in inputs/geodata/zamer_parcely.geojson (S-JTSK, metres)

  georef.py <case_dir> --image <situation.png> --anchors "px,py=v3; px,py=v7; px,py=-703210.5,-1068540.2" \\
            --polygon "px,py px,py px,py ..." [--polygon ...] [--line "px,py px,py ..." --buffer 1.5] [--out file.geojson]
      anchors  : pixel position on the drawing = a parcel corner (vN from --vertices) or S-JTSK coordinates "E,N".
                 2 anchors give a similarity transform (rotation + scale), 3 or more a least-squares affine fit.
      polygon  : closed outline of a structure (pixel positions, any number of points); repeatable
      line     : a pipe or road route; it is buffered by --buffer metres (default 1.0) into a polygon; repeatable
      Writes the footprint (default inputs/geodata/zamer_obrys.geojson) and work/georef-check.png: the drawing with the
      parcel outlines projected back onto it. If the outlines do not lie on the parcel lines of the drawing, the anchors
      are wrong: fix them before measuring.

Pixel positions: x to the right, y downwards, from the top-left corner of the image as the Read tool shows it.
"""
import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np
from shapely.geometry import LineString, Polygon, mapping, shape
from shapely.ops import unary_union


def parcel_vertices(case: Path):
    gj = json.loads((case / "inputs" / "geodata" / "zamer_parcely.geojson").read_text(encoding="utf-8"))
    feats = gj["features"] if gj.get("type") == "FeatureCollection" else [gj]
    rings, verts = [], []
    for f in feats:
        g = shape(f.get("geometry", f))
        for poly in (g.geoms if hasattr(g, "geoms") else [g]):
            rings.append(list(poly.exterior.coords))
            verts += list(poly.exterior.coords)[:-1]
    return rings, verts


def pairs(txt: str):
    """"x,y x,y ..." -> [(x, y), ...]"""
    return [tuple(float(v) for v in t.split(",")) for t in txt.split()]


def fit(anchors):
    """anchors: [((px, py), (E, N)), ...] -> function pixel->world, function world->pixel, rms residual in metres."""
    P = np.array([a[0] for a in anchors], float)
    W = np.array([a[1] for a in anchors], float)
    if len(anchors) == 2:     # similarity with the y axis flipped (pixels run downwards, northings upwards)
        zp = P[:, 0] - 1j * P[:, 1]
        zw = W[:, 0] + 1j * W[:, 1]
        a = (zw[1] - zw[0]) / (zp[1] - zp[0])
        b = zw[0] - a * zp[0]
        fwd = lambda x, y: ((lambda z: (z.real, z.imag))(a * (x - 1j * y) + b))
        inv = lambda E, N: ((lambda z: (z.real, -z.imag))((E + 1j * N - b) / a))
        pred = np.array([fwd(*p) for p in P])
    else:                     # affine, least squares
        A = np.c_[P, np.ones(len(P))]
        cx, *_ = np.linalg.lstsq(A, W[:, 0], rcond=None)
        cy, *_ = np.linalg.lstsq(A, W[:, 1], rcond=None)
        fwd = lambda x, y: (cx[0] * x + cx[1] * y + cx[2], cy[0] * x + cy[1] * y + cy[2])
        M = np.array([[cx[0], cx[1]], [cy[0], cy[1]]])
        Mi, t = np.linalg.inv(M), np.array([cx[2], cy[2]])
        inv = lambda E, N: tuple(Mi @ (np.array([E, N]) - t))
        pred = np.array([fwd(*p) for p in P])
    rms = float(np.sqrt(((pred - W) ** 2).sum(axis=1).mean()))
    return fwd, inv, rms


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("case")
    ap.add_argument("--vertices", action="store_true")
    ap.add_argument("--image")
    ap.add_argument("--anchors")
    ap.add_argument("--polygon", action="append", default=[])
    ap.add_argument("--line", action="append", default=[])
    ap.add_argument("--buffer", type=float, default=1.0)
    ap.add_argument("--out")
    a = ap.parse_args()
    case = Path(a.case)
    rings, verts = parcel_vertices(case)
    if a.vertices:
        print("parcel corner points of inputs/geodata/zamer_parcely.geojson (S-JTSK EPSG:5514, metres):")
        for i, (x, y) in enumerate(verts):
            print(f"  v{i}: {x:.2f}, {y:.2f}")
        return 0
    if not (a.image and a.anchors and (a.polygon or a.line)):
        ap.error("--image, --anchors and at least one --polygon or --line are required (or use --vertices)")
    anchors = []
    for t in a.anchors.split(";"):
        left, right = t.split("=")
        px = tuple(float(v) for v in left.strip().split(","))
        right = right.strip()
        if re.fullmatch(r"v\d+", right):
            if int(right[1:]) >= len(verts):
                ap.error(f"anchor {right} does not exist: the polygon has vertices v0..v{len(verts) - 1}")
            w = verts[int(right[1:])]
        else:
            w = tuple(float(v) for v in right.split(","))
        anchors.append((px, w))
    if len(anchors) < 2:
        ap.error("at least 2 anchors are needed (4 or more spread over the drawing recommended: the residual shows whether they agree)")
    fwd, inv, rms = fit(anchors)
    pts = np.array([a[0] for a in anchors], float)
    if len(anchors) >= 3:      # three anchors fit exactly (RMS 0 proves nothing) and near-collinear ones stretch the drawing across the line
        c = pts - pts.mean(axis=0)
        sv = np.linalg.svd(c, compute_uv=False)
        if sv[1] < 0.15 * sv[0]:
            print("WARNING: the anchors lie almost on one line - the transform is unreliable across it (the footprint may be skewed). "
                  "Use at least 4 anchors spread over the drawing, not along one edge.")
        elif len(anchors) == 3:
            print("NOTE: three anchors fit exactly, so the RMS below says nothing about accuracy; with 4 or more spread anchors it does.")
    print(f"anchors: {len(anchors)}; residual RMS {rms:.2f} m" + ("  <- LARGE: re-check the anchor pixel positions" if rms > 3 else ""))
    geoms = []
    for s in a.polygon:
        pts = [fwd(*p) for p in pairs(s)]
        geoms.append(Polygon(pts))
    for s in a.line:
        pts = [fwd(*p) for p in pairs(s)]
        geoms.append(LineString(pts).buffer(a.buffer))
    fp = unary_union(geoms)
    out = Path(a.out) if a.out else case / "inputs" / "geodata" / "zamer_obrys.geojson"
    out.parent.mkdir(parents=True, exist_ok=True)
    gj = {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {"source": "georef from " + Path(a.image).name, "rms_m": round(rms, 2)},
                                                      "geometry": mapping(fp)}]}
    out.write_text(json.dumps(gj, ensure_ascii=False), encoding="utf-8")
    b = fp.bounds
    print(f"footprint: {fp.area:.0f} m2, extent {b[2] - b[0]:.0f} x {b[3] - b[1]:.0f} m -> {out}")
    # check image: parcel outlines (from RÚIAN) projected onto the drawing, anchors as red crosses, the footprint in blue
    from PIL import Image, ImageDraw
    im = Image.open(a.image).convert("RGB")
    d = ImageDraw.Draw(im)
    w = max(2, im.size[0] // 600)
    for ring in rings:
        d.line([inv(x, y) for x, y in ring], fill=(0, 160, 0), width=w)
    for g in (fp.geoms if hasattr(fp, "geoms") else [fp]):
        d.line([inv(x, y) for x, y in g.exterior.coords], fill=(0, 0, 255), width=w)
    for (px, _) in anchors:
        d.line([(px[0] - 12, px[1]), (px[0] + 12, px[1])], fill=(255, 0, 0), width=w)
        d.line([(px[0], px[1] - 12), (px[0], px[1] + 12)], fill=(255, 0, 0), width=w)
    chk = case / "work" / "georef-check.png"
    chk.parent.mkdir(exist_ok=True)
    im.save(chk)
    print(f"check image: {chk}  (green = parcel outlines from RÚIAN, blue = footprint, red = anchors): open it and confirm that green lies on the drawing's parcel lines")
    return 0


if __name__ == "__main__":
    sys.exit(main())
