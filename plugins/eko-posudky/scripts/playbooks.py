#!/usr/bin/env python3
"""Procedures for public sources that are not plain "fetch a page": each command finds, downloads and records one kind
of information, so that the text can cite it and `check` can prove it was read (see skills/dohledani-zdroju).

Commands (via eko.py):
  archiv <case> [--pad 500] [--width 1000]     archive orthophotos of the site (ČÚZK WMS, 1998-2023, every year that has imagery)
  sppk [list | <code> --case <case> [--en] | refresh]   AOPK care standards (SPPK): catalogue, fetch one by code (e.g. A01002), rebuild the catalogue
  usop <case>                                  decrees of the protected areas and nature parks near the site (regional gazette sbirkapp.gov.cz)
  zup <case> [--no-download]                   zoning plan of the municipality: which plan is in force (NGÚP register), then its documents
Every file is stored under inputs/ and listed in inputs/sources/manifest.json with address, time and SHA-256.
"""
import argparse
import json
import re
import sys
import time
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import sources as S  # noqa: E402

ARCHIV_WMS = "https://geoportal.cuzk.cz/WMS_ORTOFOTO_ARCHIV/WMService.aspx"
# older imagery and maps: CENIA (Národní geoportál INSPIRE), open data CC BY 4.0, WMS in EPSG:5514
CENIA = "https://gis.cenia.cz/mapcache/{}/wms"
CENIA_EXTRA = [("1950s", "ortofotomapa_historicka", "orto", "CENIA historická ortofotomapa 50. let (snímky 1952-1954, místy 1937-1970)"),
               ("mapa-2vm", "II_vojenske_mapovani", "II_vojenske_mapovani", "II. vojenské mapování (františkovo, 1836-1852), CENIA"),
               ("mapa-3vm", "III_vojenske_mapovani", "III_vojenske_mapovani", "speciální mapy III. vojenského mapování (1877-1880), CENIA")]


def photo_year(cx: float, cy: float) -> str:
    """Year(s) of the 1950s photographs at the point, from the CENIA WFS of survey years ('' when unavailable)."""
    q = urllib.parse.urlencode({"service": "WFS", "version": "2.0.0", "request": "GetFeature", "typeNames": "ortofotomapa_historicka_roky:ortofotomapa_historicka_roky",
                                "outputFormat": "application/json", "srsName": "EPSG:5514", "cql_filter": f"INTERSECTS(geom,POINT({cx:.1f} {cy:.1f}))"})
    try:
        feats = json.loads(S.http_get("https://gis.cenia.cz/geoserver/ortofotomapa_historicka_roky/wfs?" + q, timeout=60)[0]).get("features", [])
        return ", ".join(sorted({str(f["properties"].get("rok")) for f in feats if f["properties"].get("rok")}))
    except Exception:
        return ""
CACHE = Path.home() / ".eko-posudky" / "cache"


def footprint_bbox(case: Path) -> tuple:
    for name in ("zamer_obrys.geojson", "zamer_parcely.geojson"):
        p = case / "inputs" / "geodata" / name
        if p.exists():
            break
    else:
        sys.exit("archiv: no inputs/geodata/zamer_parcely.geojson - run eko.py collect first")
    xs, ys = [], []

    def walk(c):
        if isinstance(c[0], (int, float)):
            xs.append(c[0]); ys.append(c[1])
        else:
            for i in c:
                walk(i)
    for f in json.loads(p.read_text(encoding="utf-8"))["features"]:
        walk(f["geometry"]["coordinates"])
    return min(xs), min(ys), max(xs), max(ys)


def archive_layers() -> list:
    """[(year, (minx, miny, maxx, maxy) in EPSG:5514)] from the GetCapabilities of the ČÚZK archive orthophoto WMS (cached 3 days)."""
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / "archiv-ortofoto-capabilities.xml"
    if not f.exists() or time.time() - f.stat().st_mtime > 3 * 86400:
        body, _ = S.http_get(ARCHIV_WMS + "?service=WMS&request=GetCapabilities", timeout=90)
        f.write_bytes(body)
    s = f.read_text(encoding="utf-8", errors="replace")
    out = []
    for m in re.finditer(r"<Layer[^>]*>\s*<Name>(\d{4})</Name>(.*?)</Layer>", s, re.S):
        b = re.search(r'CRS="EPSG:5514" minx="([-\d.]+)" miny="([-\d.]+)" maxx="([-\d.]+)" maxy="([-\d.]+)"', m.group(2))
        if b:
            out.append((int(m.group(1)), tuple(float(v) for v in b.groups())))
    return out


def is_blank(data: bytes) -> bool:
    """A layer whose box covers the site may still hold no imagery there: the service returns a near-white tile."""
    from io import BytesIO
    from PIL import Image, ImageStat
    im = Image.open(BytesIO(data)).convert("L")
    st = ImageStat.Stat(im)
    return st.stddev[0] < 6 or st.mean[0] > 250


def cmd_archiv(case: Path, pad: float, width: int) -> int:
    from PIL import Image, ImageDraw
    x0, y0, x1, y1 = footprint_bbox(case)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    half = max(x1 - x0, y1 - y0) / 2 + pad
    bbox = (cx - half * 1.6, cy - half, cx + half * 1.6, cy + half)      # 16:10 frame around the site
    height = int(width / 1.6)
    out = case / "inputs" / "archiv"
    out.mkdir(parents=True, exist_ok=True)
    got, old = [], []
    for year, (a, b, c, d) in sorted(archive_layers()):
        if not (a <= cx <= c and b <= cy <= d):
            continue
        url = (f"{ARCHIV_WMS}?service=WMS&version=1.1.1&request=GetMap&layers={year}&styles=&srs=EPSG:5514&bbox="
               + ",".join(f"{v:.1f}" for v in bbox) + f"&width={width}&height={height}&format=image/jpeg")
        try:
            data, _ = S.http_get(url, timeout=120)
        except S.FetchError as ex:
            print(f"[archiv] {year}: {ex}")
            continue
        if is_blank(data):
            print(f"[archiv] {year}: layer covers the area but holds no imagery of the site - skipped")
            continue
        f = out / f"ortofoto-{year}.jpg"
        f.write_bytes(data)
        S.save_entry(case, {"id": f"archiv-ortofoto-{year}", "kind": "image", "title": f"ČÚZK archivní ortofoto {year}, okolí záměru",
                            "url": url, "retrieved_at": S.now_iso(), "file": f"../archiv/{f.name}", "text_file": None,
                            "sha256": S.sha256(f), "bytes": len(data), "content_type": "image/jpeg",
                            "origin": "ČÚZK WMS archivní ortofoto, EPSG:5514"})
        got.append((year, f))
        print(f"[archiv] {year}: {len(data)//1024} kB -> {f}")
    for key, svc, layer, title in CENIA_EXTRA:
        base = CENIA.format(svc)
        url = (f"{base}?service=WMS&version=1.1.1&request=GetMap&layers={layer}&styles=&srs=EPSG:5514&bbox="
               + ",".join(f"{v:.1f}" for v in bbox) + f"&width={width}&height={height}&format=image/jpeg")
        try:
            data, _ = S.http_get(url, timeout=120)
            if data[:2] != b"\xff\xd8" or is_blank(data):
                raise S.FetchError("[archiv] " + key + ": no imagery of the site in this layer")
        except S.FetchError as ex:
            print(ex)
            continue
        f = out / f"{key}.jpg"
        f.write_bytes(data)
        yr = photo_year(cx, cy) if key == "1950s" else ""
        S.save_entry(case, {"id": f"archiv-{key}", "kind": "image", "title": title + (f"; rok snímkování v místě záměru: {yr}" if yr else "") + ", okolí záměru",
                            "url": url, "retrieved_at": S.now_iso(), "file": f"../archiv/{f.name}", "text_file": None, "sha256": S.sha256(f),
                            "bytes": len(data), "content_type": "image/jpeg", "origin": "CENIA WMS (gis.cenia.cz/mapcache), EPSG:5514"})
        old.append((key + (f" ({yr})" if yr else ""), f))
        print(f"[archiv] {key}{' (photo year ' + yr + ')' if yr else ''}: {len(data)//1024} kB -> {f}")
    if not (got or old):
        print("[archiv] no archive orthophoto found for the site")
        return 1
    # overview sheet: earliest, middle and latest year side by side, with the year written on it
    pick = old[:1] + ([got[0], got[len(got) // 2], got[-1]] if len(got) > 2 else got)     # oldest imagery of the site first
    thumbs = []
    for year, f in pick:
        im = Image.open(f).convert("RGB")
        im.thumbnail((620, 400))
        ImageDraw.Draw(im).rectangle((0, 0, 70, 22), fill=(255, 255, 255))
        ImageDraw.Draw(im).text((6, 5), str(year), fill=(0, 0, 0))
        thumbs.append(im)
    sheet = Image.new("RGB", (sum(t.width for t in thumbs) + 8 * (len(thumbs) - 1), max(t.height for t in thumbs)), "white")
    x = 0
    for t in thumbs:
        sheet.paste(t, (x, 0)); x += t.width + 8
    sheet.save(out / "prehled.jpg", quality=88)
    (out / "archiv.json").write_text(json.dumps({"bbox_s_jtsk": bbox, "years": [y for y, _ in got], "older": [k for k, _ in old], "source": [ARCHIV_WMS, CENIA]}, indent=1), encoding="utf-8")
    print(f"[archiv] {len(got)} orthophoto years" + (f" ({got[0][0]}-{got[-1][0]})" if got else "") + f" + {len(old)} older layer(s): {', '.join(k for k, _ in old) or 'none'}; overview {out / 'prehled.jpg'}. "
          "View the images, then describe only what you see (fields, tree cover, tracks, buildings, ponds); the 1950s frame and the 1998-2003 frames are black-and-white. "
          "Stabilní katastr (1820s-1840s) has no open map service: the scans are ordered from ÚAZK (https://uazk.cuzk.gov.cz/badatelna/) - note it as 'not viewed'.")
    return 0


# ------------------------------------------------------------------ zoning plan (NGÚP)
NGUP = "https://uzemniplanovani.gov.cz/dokumenty-obci"
NS = "_ngup_tpd_v2_INSTANCE_vwhg_"


def obec_of_case(case: Path) -> tuple:
    """(obec code, obec name, [k. ú. names]) of the cadastral areas of the case parcels, from RÚIAN (ČÚZK)."""
    data = json.loads((case / "inputs" / "geodata" / "data.json").read_text(encoding="utf-8"))
    kus = sorted({p["ku_kod"] for p in data.get("parcely", []) if p.get("ku_kod")})
    if not kus:
        sys.exit("zup: no parcels in inputs/geodata/data.json - run eko.py collect first")
    base = "https://ags.cuzk.gov.cz/arcgis/rest/services/RUIAN/MapServer"

    def query(layer, where):
        q = urllib.parse.urlencode({"where": where, "outFields": "*", "returnGeometry": "false", "f": "json"})
        return [f["attributes"] for f in json.loads(S.http_get(f"{base}/{layer}/query?{q}")[0]).get("features", [])]
    rows = query(7, "kod IN (" + ",".join(str(k) for k in kus) + ")")
    obce = {r["obec"] for r in rows}
    obec = query(12, f"kod={sorted(obce)[0]}")[0]
    return obec["kod"], obec["nazev"], [r["nazev"] for r in rows], len(obce)


def ngup_list(code: int) -> list:
    """[{title, date, id}] of the territorial planning documents the NGÚP register holds for the municipality."""
    q = {NS + "formDate": str(int(time.time() * 1000)), "p_p_id": "ngup_tpd_v2_INSTANCE_vwhg", "p_p_lifecycle": "0", "p_p_state": "normal",
         "p_p_mode": "view", NS + "territoryCode": str(code), NS + "territoryParamName": "codeMunicipality", NS + "searchTerms": "x"}
    page = S.http_get(NGUP + "?" + urllib.parse.urlencode(q))[0].decode("utf-8", "replace")
    if "<tr" not in page:                      # the register sometimes answers an empty page once (seen live): ask again
        time.sleep(3)
        page = S.http_get(NGUP + "?" + urllib.parse.urlencode({**q, NS + "formDate": str(int(time.time() * 1000))}))[0].decode("utf-8", "replace")
    out = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", page, re.S):
        ids = re.findall(r"_id=([0-9a-f-]{36})", tr)
        cells = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c)).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
        if ids and cells:
            out.append({"title": cells[0], "date": next((c for c in cells[1:] if re.match(r"\d\d\.\d\d\.\d{4}", c)), ""), "id": ids[0]})
    return out


def ngup_detail(doc_id: str) -> dict:
    url = (NGUP + "?p_p_id=ngup_tpd_v2_INSTANCE_vwhg&p_p_lifecycle=0&p_p_state=normal&p_p_mode=view&" + NS + "mvcPath=%2Fdetail.jsp&" + NS + "id=" + doc_id)
    page = S.http_get(url)[0].decode("utf-8", "replace")
    text = S.html_to_text(page)
    ext = re.search(r'id="textContentEXTERNAL_URL"[^>]*>\s*<a[^>]*href="([^"]+)"', page)
    body = text.split("Dokumenty obcí")[-1].split("Uzel:")[0]
    kus = re.findall(r"k\.ú\.\s+(.+?)\s+Obec\s+(.+)", body)
    return {"url": url, "external_url": ext.group(1) if ext else None, "text": body.strip(), "kus": [k for k, _ in kus]}


def page_text(raw: bytes) -> str:
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("cp1250", "replace")          # many small municipal sites are still Windows-1250


def municipal_site_docs(case: Path, name: str, start: str | None = None) -> int:
    """Fallback when the documentation address in the register is unusable: the municipality's own site (www.<name>.cz or a given page).
    Finds the 'územní plán' page (home page, or one level below 'obecní úřad' / 'dokumenty'), stores the text documents (výrok/textová část/
    odůvodnění/úplné znění) as sources. Honest limit: only sites that serve plain links; one that refuses robots is not worked around."""
    slug = re.sub(r"[^a-z0-9]", "", S.fold(name))
    homes = [start] if start else [f"https://www.{slug}.cz/", f"https://{slug}.cz/"]
    home = page = None
    for h in homes:
        try:
            page = page_text(S.http_get(h, timeout=40)[0])
        except (S.FetchError, OSError):
            continue
        if S.fold(name) in S.fold(page) or start:
            home = h
            break
    if not home:
        print(f"[zup] no municipal site found at {', '.join(homes)} (pass one with: eko.py zup <case> --web <url of the municipality's page>)")
        return 0
    host = urllib.parse.urlparse(home).netloc
    seen, plan_pages = {home}, []
    todo = [(home, page, 0)]
    while todo and len(plan_pages) < 3:
        url, html_, depth = todo.pop(0)
        links = [(t, u) for t, u in S.link_list(html_, url) if urllib.parse.urlparse(u).netloc == host and u not in seen]
        hit = [(t, u) for t, u in links if re.search(r"územní plán|uzemni.plan|\búp\b", S.fold(t) + " " + u, re.I) or re.search(r"územní plán", t, re.I)]
        plan_pages += [u for _, u in hit if u not in plan_pages]
        if not plan_pages and depth < 2:
            for t, u in links:
                if re.search(r"obecní úřad|úřední deska|dokumenty|samospráva|obecni.urad|uredni.deska", t + " " + u, re.I):
                    seen.add(u)
                    try:
                        todo.append((u, page_text(S.http_get(u, timeout=40)[0]), depth + 1))
                    except (S.FetchError, OSError):
                        pass
    if not plan_pages:
        print(f"[zup] {host}: no page about the zoning plan found (home page and one level below it)")
        return 0
    got, other = 0, []
    for pp in plan_pages:
        print(f"[zup] municipal page: {pp}")
        for t, u in S.link_list(page_text(S.http_get(pp, timeout=40)[0]), pp):
            if not u.lower().split("?")[0].endswith(".pdf"):
                continue
            if re.search(r"textov|odůvodn|oduvodn|výrok|vyrok|závazn|zavazn|znění|zneni|oop|_uz|up-", S.fold(t) + " " + u.lower(), re.I) and not re.search(r"výkres|vykres", t, re.I):
                sid = "zup-" + re.sub(r"[^a-z0-9]+", "-", S.fold(t + " " + u.rsplit("/", 1)[-1]))[:48].strip("-")
                try:
                    got += S.cmd_fetch(case, u, sid, f"Územní plán {name}: {t} ({host})") == 0
                except S.FetchError as ex:
                    print(ex)
            else:
                other.append(f"{t or u.rsplit('/', 1)[-1]} ({u})")
    if other:
        print("[zup] not stored (drawings and annexes; open them from the page when the zone of a plot is needed): " + "; ".join(other[:12]))
    return got


def cmd_zup(case: Path, download: bool, web: str | None = None) -> int:
    code, name, kus, n_obce = obec_of_case(case)
    docs = ngup_list(code)
    if not docs:
        print(f"[zup] the NGÚP register lists no document for {name} (code {code}): the plan may be published only on the municipality site - search it (eko.py links on the municipality's page)")
        return 1
    out = case / "inputs" / "zup"
    out.mkdir(parents=True, exist_ok=True)
    plans = [d for d in docs if re.match(r"(Územní plán|Změna č|Regulační plán)", d["title"], re.I)]
    lines = [f"Územní plán a jeho změny – obec {name} (kód RÚIAN {code}); katastrální území případu: {', '.join(kus)}",
             f"Zdroj: Národní geoportál územního plánování, {NGUP}, dotaz {S.now_iso()[:10]}", ""]
    ext_urls = []
    for d in plans or docs:
        det = ngup_detail(d["id"])
        d["detail"] = det
        covers = [k for k in kus if k in det["kus"]]
        lines += [f"## {d['title']} – nabytí účinnosti {d['date'] or 'neuvedeno'}", det["text"], f"Pokrývá k. ú. případu: {', '.join(covers) or ('NE' if det['kus'] else 'register neuvádí seznam k. ú.; plán obce platí pro její k. ú.')}", ""]
        if det["external_url"]:
            ext_urls.append((d["title"], det["external_url"]))
    if n_obce > 1:
        lines.append(f"POZOR: k. ú. případu patří do {n_obce} obcí; zde je jen první (kód {code}). Spusťte příkaz znovu pro další obec ručně.")
    txt = out / "zup-ngup.txt"
    txt.write_text("\n".join(lines), encoding="utf-8")
    S.save_entry(case, {"id": f"zup-ngup-{code}", "kind": "web", "title": f"NGÚP – dokumenty územního plánování obce {name}", "url": NGUP,
                        "retrieved_at": S.now_iso(), "file": f"../zup/{txt.name}", "text_file": f"../zup/{txt.name}", "sha256": S.sha256(txt),
                        "bytes": txt.stat().st_size, "content_type": "text/plain", "origin": "register NGÚP: list and detail pages reduced to text"})
    print(f"[zup] {name}: {len(plans)} plan document(s) in the register -> {txt}")
    for d in plans or docs:
        print(f"   - {d['title']} ({d['date'] or 'no date'}) k.ú. {', '.join(d['detail']['kus']) or '?'}")
    if not (plans and download):
        return 0
    got = 0
    for title, url in ext_urls[:3]:
        print(f"[zup] documentation of '{title}': {url}")
        try:
            page = S.http_get(url, timeout=90)[0].decode("utf-8", "replace")
        except S.FetchError as ex:
            print(ex)
            print("[zup] the documentation lives on the municipality's own site, which this computer cannot reach: on a normal computer the command works as it is; "
                  "otherwise ask the user to open the address above and save the 'textová část' PDF into inputs/sources/")
            continue
        if len(page) < 2000 and "automatizovan" in page:      # some hosting sites (Vismo CMS) refuse robots with a "click here" page; do not work around it
            print(f"[zup] {urllib.parse.urlparse(url).netloc} refuses automated access to its documents (it answers with a notice about protection against automated requests). "
                  f"Open {url} in a browser, save the 'textová část' / 'výrok' and 'odůvodnění' PDFs and store each with: eko.py fetch <case> file:///path/to/file.pdf --id zup-<name> --title \"<title> (obec ...)\"")
            continue
        links = S.link_list(page, url) if hasattr(S, "link_list") else []
        pdfs = [(t, u) for t, u in links if re.search(r"\.pdf|download|soubor|file", u, re.I) and re.search(r"výrok|odůvodn|textov|text|návrh|územní plán|změn", t + u, re.I)]
        print(f"[zup]   {len(links)} links on the page, {len(pdfs)} look like plan documents")
        for t, u in pdfs[:4]:
            sid = "zup-" + re.sub(r"[^a-z0-9]+", "-", S.fold(t))[:40].strip("-")
            try:
                if S.cmd_fetch(case, u, sid, f"{title}: {t}") == 0:
                    got += 1
            except S.FetchError as ex:
                print(ex)
    if not got:        # the register's address is unusable or protected: look for the same documents on the municipality's own site
        print("[zup] trying the municipality's own site ...")
        got = municipal_site_docs(case, name, web)
    print(f"[zup] {got} document(s) stored; read them with eko.py find <case> <id> \"<phrase>\" (ÚSES, biocentrum, biokoridor, VKP, plocha …) and record verified quotes")
    return 0


# ------------------------------------------------------------------ monuments (NPÚ open data, Památkový katalog)
NPU_OD = "https://pamatkovykatalog.cz/opendata/npu_opendata_{}.csv"
NPU_SETS = [("KP", "kulturní památky"), ("PR", "památkové rezervace"), ("PZ", "památkové zóny"), ("OP", "ochranná pásma")]


def npu_rows(code: str) -> list:
    """Rows of one NPÚ open-data set (CC BY 4.0, refreshed monthly), cached for 7 days in ~/.eko-posudky/cache/npu."""
    import csv
    f = S.HOME / "cache" / "npu" / f"{code}.csv"
    if not (f.exists() and time.time() - f.stat().st_mtime < 7 * 86400):
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(S.http_get(NPU_OD.format(code), "text/csv", timeout=180)[0])
    return list(csv.DictReader(f.read_text(encoding="utf-8").splitlines()))


def cmd_pamatky(case: Path) -> int:
    code, name, kus, n_obce = obec_of_case(case)
    parts = lambda v: {x.strip() for x in v.split(";")}
    lines = [f"Památkově chráněné objekty a území – obec {name}; katastrální území případu: {', '.join(kus)}",
             "Zdroj: Národní památkový ústav, Památkový katalog, otevřená data ÚSKP (CC BY 4.0), https://pamatkovykatalog.cz/openData; "
             "záznam lze dohledat na https://pamatkovykatalog.cz/uskp podle rejstříkového čísla; údaje nemají souřadnice – výběr je podle obce a katastrálního území, vzdálenost od záměru se určuje zvlášť (eko.py collect → kultura.md)", ""]
    found = {}
    for set_id, title in NPU_SETS:
        rows = [r for r in npu_rows(set_id) if name in parts(r["obec"]) or parts(r["katastrální_území"]) & set(kus)]
        found[set_id] = rows
        lines.append(f"## {title} – {len(rows)}")
        for r in rows:
            here = "v k. ú. případu" if parts(r["katastrální_území"]) & set(kus) else "jiné k. ú. obce"
            lines.append(f"- kat. č. {r['katalogové_číslo']}, rej. č. ÚSKP {r['rejstříkové_číslo_ÚSKP'] or '–'}: {r['název']} – {r['adresa'].strip(', ') or r['část_obce']}, "
                         f"k. ú. {r['katastrální_území']} ({here})")
        if not rows:
            lines.append("- žádné")
        lines.append("")
    if n_obce > 1:
        lines.append(f"POZOR: k. ú. případu patří do {n_obce} obcí; zde je jen první ({name}).")
    out = case / "inputs" / "kultura"
    out.mkdir(parents=True, exist_ok=True)
    md = out / "pamatky.md"
    md.write_text("\n".join(lines), encoding="utf-8")
    (out / "pamatky.json").write_text(json.dumps(found, ensure_ascii=False, indent=1), encoding="utf-8")
    S.save_entry(case, {"id": "pamatky-uskp", "kind": "web", "title": f"Památkový katalog NPÚ – otevřená data ÚSKP, obec {name}", "url": "https://pamatkovykatalog.cz/openData",
                        "retrieved_at": S.now_iso(), "file": "../kultura/pamatky.md", "text_file": "../kultura/pamatky.md", "sha256": S.sha256(md),
                        "bytes": md.stat().st_size, "content_type": "text/markdown", "origin": "NPÚ open data CSV sets KP, PR, PZ, OP filtered by municipality and cadastral area"})
    print(f"[pamatky] {name}: " + ", ".join(f"{t} {len(found[i])}" for i, t in NPU_SETS) + f" -> {md}")
    return 0


# ------------------------------------------------------------------ protected areas: decrees
SBIRKAPP = "https://sbirkapp.gov.cz"


def stems(name: str) -> list:
    """Search stems for a title in declined Czech: 'Zlatý les' is 'Zlatého lesa' in the decree. A stem drops at most the last two letters and is
    never shorter than 6 letters (a 5-letter stem once matched the decree of a different area with a similar name)."""
    return [w[:min(len(w), max(6, len(w) - 2))] for w in re.findall(r"\w{4,}", name)][:2]


def cmd_usop(case: Path) -> int:
    data = json.loads((case / "inputs" / "geodata" / "data.json").read_text(encoding="utf-8"))
    objs = []
    for key, kind in (("pp", "přírodní park"), ("mzchu", "maloplošné ZCHÚ"), ("vzchu", "velkoplošné ZCHÚ")):
        for o in data.get(key) or []:
            if o.get("_vzdalenost_m", 0) <= 3000:
                objs.append((kind, o.get("NAZEV") or o.get("nazev"), o))
    if not objs:
        print("[usop] no protected area or nature park within 3 km in the collected data")
        return 0
    out = case / "inputs" / "usop"
    out.mkdir(parents=True, exist_ok=True)
    report = []
    for kind, name, o in objs:
        found = []
        st = stems(name)
        for q in ({"hlavni_typ": "pp", "nazev": st[0]},):
            url = SBIRKAPP + "/vyhledavani/vysledek?" + urllib.parse.urlencode(q)
            try:
                page = S.http_get(url, timeout=90)[0].decode("utf-8", "replace")
            except S.FetchError as ex:
                print(ex)
                report.append((kind, name, "UNREACHABLE", ""))
                break
            for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", page, re.S):
                d = re.findall(r"/detail/([A-Z0-9]+)", tr)
                cells = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c)).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
                title = cells[3] if len(cells) > 3 else ""          # the column "Název právního předpisu"; the publisher column holds municipality names
                if d and all(S.fold(w) in S.fold(title) for w in st) and re.search(r"park|chráněn|rezervac|památk|lokalit|oblast", title, re.I):
                    found.append((d[0], " | ".join(cells)))
        if found:
            for i, (did, line) in enumerate(found[:3], 1):
                sid = f"usop-{re.sub(r'[^a-z0-9]+', '-', S.fold(name)).strip('-')}-{i}"
                try:
                    S.cmd_fetch(case, f"{SBIRKAPP}/detail/{did}/text", sid, f"Sbírka právních předpisů ÚSC: {line[:120]}")
                    report.append((kind, name, "FOUND", f"{sid}: {line[:140]}"))
                except S.FetchError as ex:
                    print(ex)
        elif str(o.get("KAT") or "") in ("NPR", "NPP") and not any(r[1] == name for r in report):
            report.append((kind, name, "NOT IN THE REGIONAL GAZETTE", "a national reserve or monument is declared by a decree of the Ministry of the Environment in the Collection of Laws (not the regional gazette): find its number "
                           f"with a web search (\"vyhláška o vyhlášení národní přírodní památky/rezervace {name}\") and store it with `eko.py law <case> <number>/<year>` (e-Sbírka open data), then `find` the protection conditions"))
        elif not any(r[1] == name for r in report):
            report.append((kind, name, "NOT IN THE REGIONAL GAZETTE", "the decree may predate the electronic gazette (parks set up in the 1990s by district offices); the authority (krajský úřad, odbor životního prostředí) holds it - a person asks; the AOPK layer says only that the area exists"))
    txt = out / "usop.md"
    txt.write_text("\n".join(f"- {k} {n}: {r} {d}" for k, n, r, d in report), encoding="utf-8")
    for k, n, r, d in report:
        print(f"[usop] {k} {n}: {r} {d}")
    return 0


# ------------------------------------------------------------------ SPPK standards
SPPK_CATALOG = Path(__file__).resolve().parent.parent / "data" / "sppk-catalog.json"
SPPK_PAGE = "https://aopk.gov.cz/web/cz/platne-standardy"


def sppk_load() -> dict:
    return json.loads(SPPK_CATALOG.read_text(encoding="utf-8"))


def cmd_sppk(args) -> int:
    cat = sppk_load()
    if args.what == "refresh":
        return sppk_refresh()
    items = cat["standards"]
    if args.what == "list":
        print(f"SPPK catalogue built {cat['built']} from {cat['source']} ({len(items)} standards; refresh: eko.py sppk refresh)")
        for e in items:
            print(f"{e['code']:9} {e['title_cs'] or e['title_en']}" + ("" if e["url_cs"] else "   [English edition only]"))
        return 0
    key = re.sub(r"\s+", "", args.what).upper()
    e = next((x for x in items if x["code"].replace(" ", "") == key), None)
    if not e:
        words = [S.fold(w) for w in re.findall(r"\w{4,}", args.what)]
        hits = [x for x in items if words and all(w in S.fold((x["title_cs"] or "") + (x["title_en"] or "")) for w in words)]
        if len(hits) != 1:
            print("sppk: no single standard matches '%s' (code like A01002, or words of the title). Candidates: %s" % (args.what, "; ".join(h["code"] + " " + (h["title_cs"] or h["title_en"]) for h in (hits or items[:8]))))
            return 1
        e = hits[0]
    url = e["url_en"] if args.en and e["url_en"] else (e["url_cs"] or e["url_en"])
    if not args.case:
        print(f"{e['code']} {e['title_cs'] or e['title_en']}: {url}")
        return 0
    sid = "sppk-" + e["code"].replace(" ", "").lower() + ("-en" if url == e["url_en"] else "")
    return S.cmd_fetch(Path(args.case).resolve(), url, sid, f"AOPK ČR, Standardy péče o přírodu a krajinu {e['code']}: {e['title_cs'] or e['title_en']}")


def sppk_refresh() -> int:
    """Rebuild the catalogue: the list page builds itself in the browser, so it is rendered with Playwright (already a dependency of the NDOP download)."""
    import subprocess
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("[sppk] installing playwright (one-time) ...", flush=True)
        if subprocess.run([sys.executable, "-m", "pip", "install", "-q", "playwright>=1.40"]).returncode:
            print("sppk refresh: playwright could not be installed; the shipped catalogue still works")
            return 1
        from playwright.sync_api import sync_playwright
    js = """() => { const out=[]; let series=''; for (const el of document.querySelectorAll('body *')) {
        if (el.children.length===0 && /^Řada [A-F]\\b/.test((el.textContent||'').trim()) && el.textContent.length<90) series=el.textContent.trim();
        if (el.tagName==='A' && /\\/documents\\//.test(el.href)) { let c=el, ctx=''; for (let i=0;i<4&&c;i++){ c=c.parentElement; if(c&&/\\d\\d \\d\\d\\d/.test(c.innerText||'')){ctx=c.innerText;break;} }
          out.push({series, text:el.textContent.trim().replace(/\\s+/g,' '), href:el.href, ctx:ctx.replace(/\\s+/g,' ').slice(0,170)}); } } return out; }"""
    with sync_playwright() as pw:
        try:
            b = pw.chromium.launch()
        except Exception:
            local = Path("/opt/pw-browsers/chromium")          # a pre-installed browser (the Claude cloud sandbox)
            try:
                if not local.exists():
                    raise FileNotFoundError
                b = pw.chromium.launch(executable_path=str(local))
            except Exception:
                print("[sppk] downloading the browser (one-time) ...", flush=True)
                subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"], check=False)
                b = pw.chromium.launch()
        pg = b.new_page()
        pg.goto(SPPK_PAGE, wait_until="networkidle", timeout=90000)
        pg.wait_for_timeout(2500)
        rows = pg.evaluate(js)
        b.close()
    cat = {}
    for x in rows:
        m = re.search(r"(\d\d \d\d\d)\s+(.*)", x["ctx"])
        letter = re.match(r"Řada ([A-F])", x["series"])
        if not m or not letter:
            continue
        e = cat.setdefault(letter.group(1) + m.group(1), {"code": letter.group(1) + m.group(1), "series": x["series"].replace("\xa0", " "), "title_cs": None, "url_cs": None, "url_en": None, "title_en": None})
        if m.group(2).startswith(x["text"]):
            e["title_cs"], e["url_cs"] = x["text"], x["href"]
        else:
            e["title_en"], e["url_en"] = x["text"], x["href"]
    if len(cat) < 20:
        print(f"sppk refresh: only {len(cat)} standards found - the page layout probably changed; the old catalogue is kept")
        return 1
    SPPK_CATALOG.write_text(json.dumps({"built": time.strftime("%Y-%m-%d"), "source": SPPK_PAGE, "standards": sorted(cat.values(), key=lambda e: e["code"])}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"sppk refresh: {len(cat)} standards written to {SPPK_CATALOG}")
    return 0


def main(argv: list) -> int:
    ap = argparse.ArgumentParser(prog="playbooks.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("archiv")
    a.add_argument("case")
    a.add_argument("--pad", type=float, default=500)
    a.add_argument("--width", type=int, default=1000)
    sp = sub.add_parser("sppk")
    sp.add_argument("what", nargs="?", default="list")
    sp.add_argument("--case")
    sp.add_argument("--en", action="store_true")
    sub.add_parser("usop").add_argument("case")
    sub.add_parser("pamatky").add_argument("case")
    z = sub.add_parser("zup")
    z.add_argument("case")
    z.add_argument("--no-download", action="store_true")
    z.add_argument("--web", help="the municipality's own page about the zoning plan (when www.<name>.cz is not the site)")
    args = ap.parse_args(argv)
    try:
        if args.cmd == "archiv":
            return cmd_archiv(Path(args.case).resolve(), args.pad, args.width)
        if args.cmd == "sppk":
            return cmd_sppk(args)
        if args.cmd == "pamatky":
            return cmd_pamatky(Path(args.case).resolve())
        if args.cmd == "usop":
            return cmd_usop(Path(args.case).resolve())
        if args.cmd == "zup":
            return cmd_zup(Path(args.case).resolve(), not args.no_download, args.web)
    except S.FetchError as ex:
        print(ex)
        return 1
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
