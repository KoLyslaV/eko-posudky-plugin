# -*- coding: utf-8 -*-
"""Viewpoints (P1, P2, ...) of a landscape-character document: where they are and how they are drawn into the maps.

The maps are drawn before the viewpoints are chosen (`collect` first, the author's `kr.viewpoints` later), so a map
records where its axes lie in the PNG (`pixel_box`) and the viewpoints are stamped onto a copy of the picture afterwards
(`overlay`). The originals in inputs/maps and inputs/kultura stay untouched; `analyze` makes the copy in out/figures.

A viewpoint has a position when it
  - names `x`, `y` (S-JTSK, EPSG:5514) or `lon`, `lat` (WGS 84) in case.yaml, or
  - refers (through kr-ratings.yaml) to a ZABAGED feature from `collect`: the point of that feature nearest to the site.
"""
import json
from pathlib import Path


def locate(vp: dict, rating_ref, cand_xy: dict):
    """(x, y) in S-JTSK of one viewpoint row of case.yaml, or None."""
    if vp.get("x") is not None and vp.get("y") is not None:
        return float(vp["x"]), float(vp["y"])
    if vp.get("lon") is not None and vp.get("lat") is not None:
        from pyproj import Transformer
        x, y = Transformer.from_crs(4326, 5514, always_xy=True).transform(float(vp["lon"]), float(vp["lat"]))
        return round(x, 1), round(y, 1)
    return cand_xy.get(rating_ref)


def pixel_box(fig, ax, dpi=None, pad=0.1):
    """Where the axes lie in the PNG written by `fig.savefig(..., dpi=dpi, bbox_inches="tight")`:
    {"xlim", "ylim", "px": [left, top, right, bottom]} in pixels. Call after the drawing is finished, before savefig."""
    fig.canvas.draw()
    rend = fig.canvas.get_renderer()
    tb = fig.get_tightbbox(rend)                       # inches, the box that savefig(bbox_inches="tight") keeps
    x0, y0, height = tb.x0 - pad, tb.y0 - pad, tb.height + 2 * pad
    bb = ax.get_window_extent(rend)
    k = (dpi or fig.dpi)
    left, right = (bb.x0 / fig.dpi - x0) * k, (bb.x1 / fig.dpi - x0) * k
    top, bottom = (height - (bb.y1 / fig.dpi - y0)) * k, (height - (bb.y0 / fig.dpi - y0)) * k
    return {"xlim": [float(v) for v in ax.get_xlim()], "ylim": [float(v) for v in ax.get_ylim()],
            "px": [round(float(v), 1) for v in (left, top, right, bottom)]}


def _font(size):
    from PIL import ImageFont
    try:
        import matplotlib
        return ImageFont.truetype(str(Path(matplotlib.get_data_path()) / "fonts" / "ttf" / "DejaVuSans-Bold.ttf"), size)
    except Exception:
        return ImageFont.load_default()


def overlay(png: Path, meta: dict, points: list) -> tuple:
    """Stamp the viewpoints onto the picture in place. Returns (drawn ids, ids outside the map)."""
    from PIL import Image, ImageDraw
    im = Image.open(png).convert("RGB")
    l, t, r, b = meta["px"]
    (x0, x1), (y0, y1) = meta["xlim"], meta["ylim"]
    d = ImageDraw.Draw(im)
    rad = max(11, round(im.width / 70))
    font = _font(round(rad * 1.05))
    drawn, outside = [], []
    for p in points:
        if not (x0 <= p["x"] <= x1 and y0 <= p["y"] <= y1):
            outside.append(p["id"])
            continue
        cx = l + (p["x"] - x0) / (x1 - x0) * (r - l)
        cy = b - (p["y"] - y0) / (y1 - y0) * (b - t)
        d.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), fill=(255, 255, 255), outline=(20, 20, 20), width=2)
        d.ellipse((cx - rad + 3, cy - rad + 3, cx + rad - 3, cy + rad - 3), fill=(25, 60, 140))
        d.text((cx, cy), str(p["id"]), fill=(255, 255, 255), font=font, anchor="mm")
        drawn.append(p["id"])
    im.save(png)
    return drawn, outside


def load_points(case: Path) -> list:
    f = case / "work" / "viewpoints.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else []
