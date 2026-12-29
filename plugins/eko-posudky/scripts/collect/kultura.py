# -*- coding: utf-8 -*-
"""Kulturní a historická charakteristika pro posouzení krajinného rázu (NPÚ, Památkový katalog).

Použití:
  python3 kultura.py --parcely "Název k. ú.: 123/4, st. 56" --okruh 2000 --out vystup/
  python3 kultura.py --soubor zamer.geojson --okruh 3000 --viditelnost vystup/ --out vystup/

Vrací (se vzdáleností a směrem od hranice území):
  - kulturní památky a jejich soubory (ÚSKP – INSPIRE Protected Sites, SITENAME, právní dokument),
  - památkově chráněná území (MPR, MPZ, KPZ, VPR, VPZ – designation „settlement“/„landscape“ ap.),
  - prvky Památkového katalogu (hlavní prvky soupisu – objekty, areály),
  - území s archeologickými nálezy ÚAN I a II.
S --viditelnost (složka s výstupem viditelnost.py) doplní, zda prvek leží v ploše viditelnosti záměru (DMR 5G).
Výstup: kultura.md (tabulky do kap. KR), kultura.json. Doména: geoportal.npu.cz.
"""
import argparse
import datetime as dt
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geodata as G  # noqa: E402

NPU = 'https://geoportal.npu.cz/arcgis/rest/services'
VRSTVY = {
    'op': (f'{NPU}/Tematicke/CP_UAP/MapServer/21', 'Ochranná pásma památek'),
    'chranena': (f'{NPU}/INSPIRE/ProtectedSites/MapServer/0', 'Kulturní památky a památkově chráněná území'),
    'katalog': (f'{NPU}/Tematicke/CP_PaKaSextc/MapServer/5', 'Památkový katalog – hlavní prvky (objekty)'),
    'uan1': (f'{NPU}/Tematicke/CP_UAN/MapServer/0', 'Území s archeologickými nálezy – kategorie I'),
    'uan2': (f'{NPU}/Tematicke/CP_UAN/MapServer/1', 'Území s archeologickými nálezy – kategorie II'),
}
ZB = 'https://ags.cuzk.gov.cz/arcgis/rest/services/ZABAGED_POLOHOPIS/MapServer'
# ZABAGED – dominanty a technické/kulturní prvky krajinné scény (bodové: výčet, liniové: délka v okruhu)
ZBODY = [(26, 'Věž, věžovitá nástavba (kostelní věž, rozhledna, vysílač)'), (100, 'Věžovitá stavba'),
         (101, 'Hrad'), (102, 'Zámek'), (103, 'Rozvalina, zřícenina'), (24, 'Kříž, sloup kulturního významu'),
         (25, 'Mohyla, pomník, náhrobek'), (27, 'Vodojem věžový'), (31, 'Tovární komín'), (109, 'Chladicí věž'),
         (32, 'Větrný mlýn'), (33, 'Větrný motor'), (30, 'Těžní věž'), (86, 'Elektrárna'), (127, 'Rozvodna, transformovna'),
         (118, 'Povrchová těžba, lom'), (117, 'Skládka'), (14, 'Významný nebo osamělý strom, lesík'),
         (10, 'Osamělý balvan, skála, skalní suk'), (130, 'Skalní útvary')]
ZLINIE = [(88, 'Elektrické vedení'), (150, 'Turistická trasa'), (72, 'Lanová dráha, lyžařský vlek'), (15, 'Liniová vegetace')]
DESIGNACE = {'monument': 'kulturní památka', 'nationalMonument': 'národní kulturní památka',
             'settlement': 'památková rezervace/zóna', 'landscape': 'krajinná památková zóna',
             'archaeological': 'archeologická památková rezervace', 'worldHeritageSite': 'světové dědictví UNESCO'}


def km(m):
    return f'{m} m' if m < 1000 else f'{m / 1000:.1f} km'.replace('.', ',')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--parcely', action='append')
    ap.add_argument('--soubor')
    ap.add_argument('--okruh', type=int, default=2000)
    ap.add_argument('--viditelnost', help='složka s viditelnost_dmr.tif a viditelnost.json')
    ap.add_argument('--out', default='vystup_kultura')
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
    vis = None
    if a.viditelnost:
        import numpy as np
        from PIL import Image
        m = np.array(Image.open(os.path.join(a.viditelnost, 'viditelnost_dmr.tif'))) > 0
        meta = json.load(open(os.path.join(a.viditelnost, 'viditelnost.json')))
        c = uzemi.centroid
        R, k = meta['okruh_m'], meta['krok_m']
        x0, y1 = c.x - R, c.y + R

        def vis(geom):
            p = geom.representative_point()
            r, cc = int((y1 - p.y) / k), int((p.x - x0) / k)
            if 0 <= r < m.shape[0] and 0 <= cc < m.shape[1]:
                # u plošných prvků stačí, je-li viditelná libovolná část
                if geom.geom_type.endswith('Polygon'):
                    from shapely.geometry import box
                    bx = geom.bounds
                    r0, r1 = max(0, int((y1 - bx[3]) / k)), min(m.shape[0], int((y1 - bx[1]) / k) + 1)
                    c0, c1 = max(0, int((bx[0] - x0) / k)), min(m.shape[1], int((bx[2] - x0) / k) + 1)
                    return bool(m[r0:r1, c0:c1].any())
                return bool(m[r, cc])
            return None
    R = {}
    chyby = {}
    for key, (url, _) in VRSTVY.items():
        try:
            R[key] = G.vrstva(url, uzemi, a.okruh)
        except Exception as e:
            chyby[key] = str(e)[:200]
            R[key] = []
    dnes = dt.date.today().strftime('%-d. %-m. %Y')
    V = (lambda g: '' if vis is None else (' ✓' if vis(g) else ' X' if vis(g) is False else ' –'))
    L = [f'# Kulturní a historická charakteristika – okruh {km(a.okruh)} (NPÚ, staženo {dnes})', '']
    hl = '| Prvek | Typ | Vzdálenost, směr |' + (' Viditelnost |' if vis else '') + '\n|-|-|-|' + ('-|' if vis else '')
    pam = [x for x in R['chranena'] if x['attrs'].get('SD_DESIGNATION') in ('monument', 'nationalMonument')]
    uz = [x for x in R['chranena'] if x['attrs'].get('SD_DESIGNATION') not in ('monument', 'nationalMonument')]
    L += ['## Památkově chráněná území (MPR, MPZ, KPZ, UNESCO)', '', hl]
    for x in uz:
        at = x['attrs']
        L.append(f"| {at.get('SITENAME')} | {DESIGNACE.get(at.get('SD_DESIGNATION'), at.get('SD_DESIGNATION'))} – {at.get('LEGALFOUNDATIONDOCUMENTNAME', '')[:90]} | "
                 f"{'v území' if x['vzdalenost'] == 0 else km(x['vzdalenost']) + ' ' + x['smer']} |" + (f"{V(x['geom'])} |" if vis else ''))
    if not uz:
        L.append('| v okruhu nenalezeno | | |' + (' |' if vis else ''))
    L += ['', '## Ochranná pásma památek, rezervací a zón', '', hl]
    for x in R.get('op', [])[:15]:
        at = x['attrs']
        L.append(f"| {at.get('PrStavNazev') or ''} | {at.get('typOchranyNazev') or 'ochranné pásmo'} {at.get('upresneniTypuOchrany') or ''} | "
                 f"{'záměr leží v OP' if x['vzdalenost'] == 0 else km(x['vzdalenost']) + ' ' + x['smer']} |" + (f"{V(x['geom'])} |" if vis else ''))
    if not R.get('op'):
        L.append('| v okruhu nenalezeno | | |' + (' |' if vis else ''))
    L += ['', '## Nemovité kulturní památky (ÚSKP)', '', hl]
    for x in pam:
        at = x['attrs']
        L.append(f"| {at.get('SITENAME')} | {at.get('LEGALFOUNDATIONDOCUMENTNAME', '')[:80]} | "
                 f"{'v území' if x['vzdalenost'] == 0 else km(x['vzdalenost']) + ' ' + x['smer']} |" + (f"{V(x['geom'])} |" if vis else ''))
    if not pam:
        L.append('| v okruhu nenalezeno | | |' + (' |' if vis else ''))
    L += ['', '## Území s archeologickými nálezy', '', hl]
    for key in ('uan1', 'uan2'):
        for x in R[key]:
            at = x['attrs']
            L.append(f"| {at.get('Nazev')} | {at.get('Kategorie')} | "
                     f"{'v území' if x['vzdalenost'] == 0 else km(x['vzdalenost']) + ' ' + x['smer']} |" + (f"{V(x['geom'])} |" if vis else ''))
    if not (R['uan1'] or R['uan2']):
        L.append('| v okruhu nenalezeno | | |' + (' |' if vis else ''))
    seen = set()
    kat = []
    for x in R['katalog']:
        at = x['attrs']
        kkey = (at.get('nazev'), x['vzdalenost'])
        if kkey in seen:
            continue
        seen.add(kkey)
        kat.append(x)
    L += ['', '## Památkový katalog – hlavní prvky soupisu (vč. nechráněných)', '', hl]
    for x in kat[:40]:
        at = x['attrs']
        L.append(f"| {at.get('nazev')} | {at.get('druhPrvkuNazev') or at.get('kategoriePrvkuNazev') or ''} | "
                 f"{'v území' if x['vzdalenost'] == 0 else km(x['vzdalenost']) + ' ' + x['smer']} |" + (f"{V(x['geom'])} |" if vis else ''))
    if len(kat) > 40:
        L.append(f'| … a dalších {len(kat) - 40} prvků | | |' + (' |' if vis else ''))
    # ZABAGED – dominanty a technické prvky
    from shapely.geometry import Point
    from shapely.ops import unary_union
    kruh = uzemi.buffer(a.okruh)
    L += ['', '## Dominanty, kulturní a technické prvky krajinné scény (ZABAGED)', '', hl]
    zb = {}
    for lid, nazev in ZBODY:
        try:
            it = G.vrstva(f'{ZB}/{lid}', uzemi, a.okruh)
        except Exception as e:
            chyby[f'ZABAGED {lid}'] = str(e)[:150]
            continue
        zb[nazev] = it
        for x in it[:5]:
            at = x['attrs']
            jm = at.get('jmeno') or at.get('JMENO') or ''
            pod = at.get('podtypob_p') or ''
            vy = f", {at.get('vyska_obj')} m" if at.get('vyska_obj') not in (None, 0, '') else ''
            L.append(f"| {nazev}{' – ' + jm if jm else ''} | {pod}{vy} | "
                     f"{'v území' if x['vzdalenost'] == 0 else km(x['vzdalenost']) + ' ' + x['smer']} |" + (f"{V(x['geom'])} |" if vis else ''))
        if len(it) > 5:
            L.append(f'| {nazev} – dalších {len(it) - 5} (celkem {len(it)}) | | |' + (' |' if vis else ''))
    L += ['', '| Liniový prvek | Délka v okruhu | Délka ve viditelné ploše (DoKP) | Nejblíže |', '|-|-|-|-|']

    for lid, nazev in ZLINIE:
        try:
            it = G.vrstva(f'{ZB}/{lid}', uzemi, a.okruh, max_offset=5)
        except Exception as e:
            chyby[f'ZABAGED {lid}'] = str(e)[:150]
            continue
        zb[nazev] = it
        if it:
            gg = unary_union([x['geom'] for x in it]).intersection(kruh)
            parts = list(gg.geoms) if hasattr(gg, 'geoms') else [gg]
            if vis is not None:
                tot = 0
                for p in parts:
                    n = int(p.length // 10) + 1
                    for i in range(n):
                        q = p.interpolate(i * 10)
                        r, cc = int((y1 - q.y) / k), int((q.x - x0) / k)
                        if 0 <= r < m.shape[0] and 0 <= cc < m.shape[1] and m[r, cc]:
                            tot += 10
                dv = km(tot)
            else:
                dv = '–'
            L.append(f"| {nazev} | {km(int(round(gg.length)))} | {dv} | {km(it[0]['vzdalenost'])} {it[0]['smer']} |")
        else:
            L.append(f'| {nazev} | – | – | v okruhu nenalezeno |')
    R['zabaged'] = [dict(x, _vrstva=k) for k, v in zb.items() for x in v]
    if vis:
        L += ['', 'Viditelnost: ✓ prvek leží v ploše viditelnosti záměru z reliéfu (DMR 5G, viditelnost.py), X mimo ni.']
    if chyby:
        L += ['', '## Nedostupné vrstvy – [OVĚŘIT]', ''] + [f'- {k}: {v}' for k, v in chyby.items()]
    L += ['', f'Zdroj: Národní památkový ústav, Geoportál NPÚ (geoportal.npu.cz) – Protected Sites (INSPIRE), Památkový katalog, Území s archeologickými nálezy; ČÚZK, ZABAGED®; staženo {dnes}.',
          'Krajinné dominanty a cenné stavby a místa z ÚAP obce s rozšířenou působností nejsou centrálně dostupné – převezmi z ÚAP ORP (karta jevů 13–15, 19) a uveď zdroj.']
    open(os.path.join(a.out, 'kultura.md'), 'w', encoding='utf-8').write('\n'.join(L) + '\n')
    ser = {k: [{**{kk: vv for kk, vv in x['attrs'].items() if not str(kk).lower().startswith('shape')},
                '_vzdalenost_m': x['vzdalenost'], '_smer': x['smer'], '_vrstva': x.get('_vrstva', k)} for x in v]
           for k, v in R.items()}
    json.dump(ser, open(os.path.join(a.out, 'kultura.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print('\n'.join(L))


if __name__ == '__main__':
    main()
