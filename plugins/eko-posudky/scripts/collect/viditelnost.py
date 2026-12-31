# -*- coding: utf-8 -*-
"""Analýza viditelnosti záměru (viewshed) z DMR 5G a DMP 1G ČÚZK.

Použití:
  python3 viditelnost.py --parcely "Název k. ú.: 123/4, st. 56" --vyska 8.4 --okruh 2000 --out vystup/
  python3 viditelnost.py --soubor zamer.geojson --vyska 30 --okruh 5000 --krok 10 --out vystup/

Princip: z několika bodů záměru (rohy a střed území, ve výšce objektu nad terénem) se paprsky
počítá, ze kterých buněk je vrchol záměru vidět pro pozorovatele ve výšce 1,7 m. Dvakrát:
  1) jen reliéf (DMR 5G) – trvalé bariéry; vymezuje dotčený krajinný prostor (DoKP),
  2) reliéf + vegetace a zástavba (DMP 1G) – stav k době pořízení dat.
Výstup: viditelnost.png (mapa), viditelnost.json (plochy po pásmech), viditelnost_dmr.tif (maska).
Omezení: model nezohledňuje zakřivení Země a refrakci (do 10 km zanedbatelné), DMP zachycuje
stav vegetace v době snímkování; výsledek je orientační podklad pro terénní ověření.
"""
import argparse
import io
import json
import os
import sys
import urllib.parse

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geodata as G  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import viewpoints  # noqa: E402

CUZK2 = 'https://ags.cuzk.gov.cz/arcgis2/rest/services'


def vyska_model(sluzba, bbox, krok):
    """Výškový rastr (m n. m.) z ImageServeru ČÚZK; po dlaždicích max. 2000 px."""
    w = int(round((bbox[2] - bbox[0]) / krok)); h = int(round((bbox[3] - bbox[1]) / krok))
    out = np.zeros((h, w), dtype='float32')
    T = 1500
    for r0 in range(0, h, T):
        for c0 in range(0, w, T):
            r1, c1 = min(h, r0 + T), min(w, c0 + T)
            bb = (bbox[0] + c0 * krok, bbox[3] - r1 * krok, bbox[0] + c1 * krok, bbox[3] - r0 * krok)
            url = f'{CUZK2}/{sluzba}/ImageServer/exportImage?' + urllib.parse.urlencode(dict(
                bbox=','.join(map(str, bb)), bboxSR=5514, imageSR=5514, size=f'{c1 - c0},{r1 - r0}',
                format='tiff', pixelType='F32', interpolation='RSP_BilinearInterpolation', f='image'))
            out[r0:r1, c0:c1] = np.array(Image.open(io.BytesIO(G._req(url, timeout=300))), dtype='float32')
    out[(out < -100) | (out > 2000)] = np.nan
    return out


def viewshed(z_prek, z_ter, krok, body, vyska_cile, vyska_pozorovatele=1.7):
    """Buňky, ze kterých je vidět alespoň jeden bod záměru (vrchol ve výšce vyska_cile nad terénem).

    z_prek – povrch tvořící překážky (DMR = jen reliéf, DMP = reliéf + vegetace a zástavba),
    z_ter  – terén, na kterém stojí záměr i pozorovatel (DMR).
    Reciprocita: paprsky z bodu záměru do všech okrajových buněk; buňka je viditelná, když úhel
    k očím pozorovatele není menší než maximum úhlů k překážkám mezi záměrem a buňkou.
    """
    h, w = z_ter.shape
    vis = np.zeros((h, w), dtype=bool)
    okraj = [(0, c) for c in range(w)] + [(h - 1, c) for c in range(w)] + \
            [(r, 0) for r in range(h)] + [(r, w - 1) for r in range(h)]
    zp = np.nan_to_num(z_prek, nan=-9999)
    zt = np.nan_to_num(z_ter, nan=-9999)
    for (r0, c0) in body:
        z0 = zt[r0, c0] + vyska_cile
        for (r1, c1) in okraj:
            n = int(max(abs(r1 - r0), abs(c1 - c0)))
            if n == 0:
                continue
            rr = np.round(np.linspace(r0, r1, n + 1)).astype(int)[1:]
            cc = np.round(np.linspace(c0, c1, n + 1)).astype(int)[1:]
            d = np.hypot(rr - r0, cc - c0) * krok
            ang_prek = (zp[rr, cc] - z0) / d
            ang_poz = (zt[rr, cc] + vyska_pozorovatele - z0) / d
            mx = np.maximum.accumulate(np.concatenate([[-np.inf], ang_prek[:-1]]))
            ok = ang_poz >= mx
            vis[rr[ok], cc[ok]] = True
    vis[np.isnan(z_ter)] = False
    return vis


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--parcely', action='append')
    ap.add_argument('--soubor')
    ap.add_argument('--vyska', type=float, required=True, help='výška záměru nad terénem [m]')
    ap.add_argument('--okruh', type=int, default=2000)
    ap.add_argument('--krok', type=float, default=5.0, help='velikost buňky [m]')
    ap.add_argument('--nazev', default='')
    ap.add_argument('--out', default='vystup_viditelnost')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    if a.parcely:
        kp = {}
        for s in a.parcely:
            ku, _, pc = s.partition(':')
            kp.setdefault(ku.strip(), []).extend(x.strip() for x in pc.split(',') if x.strip())
        uzemi, _ = G.parcely(kp)
    else:
        uzemi = G.uzemi_ze_souboru(a.soubor)
    c = uzemi.centroid
    R = a.okruh
    bbox = (c.x - R, c.y - R, c.x + R, c.y + R)
    print('Stahuji DMR 5G a DMP 1G…')
    dmr = vyska_model('dmr5g', bbox, a.krok)
    dmp = vyska_model('dmp1g', bbox, a.krok)
    h, w = dmr.shape

    def rc(x, y):
        return int((bbox[3] - y) / a.krok), int((x - bbox[0]) / a.krok)
    pts = [(c.x, c.y)] + list(uzemi.convex_hull.exterior.coords)[:-1] if uzemi.geom_type != 'Point' else [(c.x, c.y)]
    if len(pts) > 9:
        pts = pts[::max(1, len(pts) // 8)]
    body = [rc(x, y) for x, y in pts]
    print(f'Viewshed z {len(body)} bodů záměru ({h}×{w} buněk)…')
    vis_dmr = viewshed(dmr, dmr, a.krok, body, a.vyska)
    zs = np.where(np.isnan(dmp), dmr, np.maximum(dmp, dmr))
    # překážky = povrch; v ploše záměru (stávající porost/stavba se odstraní) jen terén
    for (r, cc_) in body:
        zs[max(0, r - 3):r + 4, max(0, cc_ - 3):cc_ + 4] = dmr[max(0, r - 3):r + 4, max(0, cc_ - 3):cc_ + 4]
    vis_dmp = viewshed(zs, dmr, a.krok, body, a.vyska)
    vis_dmp &= (zs - dmr) < 2.0   # pozorovatel jen na volném terénu (ne pod korunami a na střechách)
    yy, xx = np.mgrid[0:h, 0:w]
    dist = np.hypot((xx + .5) * a.krok + bbox[0] - c.x, bbox[3] - (yy + .5) * a.krok - c.y)
    kruh = dist <= R
    cell = a.krok ** 2 / 1e6

    def plochy(v):
        return {'celkem_km2': round(float((v & kruh).sum() * cell), 2),
                'podil_okruhu_pct': round(float((v & kruh).sum() / kruh.sum() * 100), 1),
                'do_1km_km2': round(float((v & (dist <= 1000)).sum() * cell), 2),
                'do_3km_km2': round(float((v & kruh & (dist <= 3000)).sum() * cell), 2)}
    res = {'vyska_zameru_m': a.vyska, 'okruh_m': R, 'krok_m': a.krok, 'bodu_zameru': len(body),
           'relief_DMR5G': plochy(vis_dmr), 'povrch_DMP1G': plochy(vis_dmp),
           'bbox': [round(v, 1) for v in bbox], 'stred': [round(c.x, 1), round(c.y, 1)],   # S-JTSK; mask rows run from the top edge
           'zdroj': 'ČÚZK DMR 5G a DMP 1G (ImageServer ags.cuzk.gov.cz/arcgis2), vlastní výpočet'}
    json.dump(res, open(os.path.join(a.out, 'viditelnost.json'), 'w'), ensure_ascii=False, indent=1)
    Image.fromarray((vis_dmr * 255).astype('uint8')).save(os.path.join(a.out, 'viditelnost_dmr.tif'))
    Image.fromarray((vis_dmp * 255).astype('uint8')).save(os.path.join(a.out, 'viditelnost_dmp.tif'))   # with vegetation and buildings
    # mapa
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import posudek_data as P
    ztm = P._podklad(f'{G.CUZK1}/ZTM/MapServer', bbox, px=1400)
    fig, ax = plt.subplots(figsize=(9, 9))
    ext = (bbox[0], bbox[2], bbox[1], bbox[3])
    ax.imshow(ztm, extent=ext, alpha=0.75)
    ov = np.zeros((h, w, 4))
    ov[vis_dmr & kruh] = (1.0, 0.85, 0.0, 0.45)
    ov[vis_dmp & kruh] = (0.85, 0.1, 0.1, 0.6)
    ax.imshow(ov, extent=ext, interpolation='nearest')
    t = np.linspace(0, 2 * np.pi, 200)
    for r in (1000, R):
        if r <= R:
            ax.plot(c.x + r * np.cos(t), c.y + r * np.sin(t), '--', color='grey', lw=0.8)
    P._kresli(ax, uzemi.buffer(10), facecolor='none', edgecolor='blue', lw=2.5, label='záměr')
    from matplotlib.patches import Patch
    hnd = [Patch(color=(1, .85, 0, .6), label=f'viditelné – reliéf DMR 5G ({res["relief_DMR5G"]["celkem_km2"]} km²)'),
           Patch(color=(.85, .1, .1, .7), label=f'viditelné i přes vegetaci a zástavbu ({res["povrch_DMP1G"]["celkem_km2"]} km²)')]
    ax.legend(handles=hnd + ax.get_legend_handles_labels()[0][:1], loc='upper left', fontsize=8, framealpha=.9)
    P._ramec(ax, bbox, f'Viditelnost záměru {a.nazev} (výška {a.vyska:g} m, okruh {R / 1000:g} km)'.replace('  ', ' '))
    P._zdroj(ax, 'Podklad ZTM, DMR 5G a DMP 1G ČÚZK; vlastní výpočet')
    res['frame'] = viewpoints.pixel_box(fig, ax, dpi=150)       # where the axes lie in the PNG (viewpoints are stamped on later)
    json.dump(res, open(os.path.join(a.out, 'viditelnost.json'), 'w'), ensure_ascii=False, indent=1)
    fig.savefig(os.path.join(a.out, 'viditelnost.png'), dpi=150, bbox_inches='tight')
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
