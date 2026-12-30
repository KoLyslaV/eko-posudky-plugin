#!/usr/bin/env python3
"""Live reachability probe of every public source the plugin relies on.

Usage: probe.py [--only id,id] [--json file]
For each source in skills/dohledani-zdroju/zdroje.yaml it tries a small real request (an index page, a service
directory, a one-row query) and checks that the answer holds an expected marker. Prints a table (OK / BLOCKED /
CHANGED / FAIL) and writes ~/.eko-posudky/probe.json, so a person or an agent can see what answers on THIS computer.
A probe proves that the host answers and still looks as expected; it does not prove that the full procedure works:
`status.live` in zdroje.yaml is set only after a real run on a real case.
"""
import argparse
import json
import socket
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

UA = "Mozilla/5.0 (X11; Linux x86_64) eko-posudky-probe"
REGISTRY = Path(__file__).resolve().parent.parent / "skills" / "dohledani-zdroju" / "zdroje.yaml"

# id -> list of (label, url, expected substring of the answer). One passing candidate makes the source OK.
CANDIDATES = {
    "ruian-parcely": [("RÚIAN service", "https://ags.cuzk.gov.cz/arcgis/rest/services/RUIAN/MapServer?f=json", "layers")],
    "aopk-gis": [("AOPK service list", "https://gis.nature.cz/arcgis/rest/services?f=json", "services")],
    "cuzk-zabaged-dmr": [("ZABAGED", "https://ags.cuzk.gov.cz/arcgis/rest/services/ZABAGED_POLOHOPIS/MapServer?f=json", "layers"),
                         ("DMR 5G", "https://ags.cuzk.gov.cz/arcgis2/rest/services/dmr5g/ImageServer?f=json", "pixelType")],
    "chmi-climate": [("ČHMÚ open data", "https://opendata.chmi.cz/meteorology/products/grids_CZ/climate_normals/period_1991_2020/", "")],
    "gbif": [("GBIF count", "https://api.gbif.org/v1/occurrence/count?country=CZ", "")],
    "esbirka-open-data": [("SPARQL ask", "https://opendata.eselpoint.gov.cz/sparql?query=ASK%7B%3Fs%20%3Fp%20%3Fo%7D", "true")],
    "redlist-portal": [("Red List search", "https://portal23.nature.cz/redlist/v_cis_redlist.php?promka=Euphorbia+falcata&but_action=Vyhledat", "falcata")],
    "aopk-krajinny-raz": [("AOPK landscape page", "https://aopk.gov.cz/krajinny-raz", "")],
    "sppk-standard": [("SPPK list page", "https://aopk.gov.cz/web/cz/standardy-pece-o-prirodu-a-krajinu", ""),
                      ("SPPK A01 002 PDF", "https://aopk.gov.cz/documents/20121/1199516/01002_PROTECTION+OF+WOODY.pdf/ea456af0-ff4b-a242-b60d-f577515ec2f9", "%PDF")],
    "ndop": [("NDOP portal host", "https://portal23.nature.cz/", "")],
    "zoning-plan": [("planning register NGÚP (municipal documents)", "https://uzemniplanovani.gov.cz/dokumenty-obci", ""),
                    ("planning portal www", "https://www.uzemniplanovani.gov.cz/", "")],
    "protected-area-decree": [("DRUSOP", "https://drusop.nature.cz/portal/", ""),
                              ("regional gazette", "https://sbirkapp.gov.cz/", "")],
    "geology": [("ČGS services", "https://mapy.geology.cz/arcgis/rest/services?f=json", "services")],
    "heritage": [("NPÚ geoportal", "https://geoportal.npu.cz/arcgis/rest/services?f=json", "services"),
                 ("Památkový katalog", "https://pamatkovykatalog.cz/", ""),
                 ("NPÚ IISPP", "https://iispp.npu.cz/", ""),
                 ("NPÚ open data ÚSKP (index file)", "https://pamatkovykatalog.cz/opendata/otevrenaDataUSKP.json", "")],
    "historic-imagery": [("ČÚZK archive orthophoto WMS", "https://geoportal.cuzk.cz/WMS_ORTOFOTO_ARCHIV/WMService.aspx?service=WMS&request=GetCapabilities", "WMS_Capabilities"),
                         ("CENIA historical orthophoto 1950s", "https://gis.cenia.cz/mapcache/ortofotomapa_historicka/wms?SERVICE=WMS&REQUEST=GetCapabilities", "WMT_MS_Capabilities"),
                         ("CENIA II. military survey", "https://gis.cenia.cz/mapcache/II_vojenske_mapovani/wms?SERVICE=WMS&REQUEST=GetCapabilities", "WMT_MS_Capabilities")],
    "kr-method": [("AOPK landscape character page", "https://aopk.gov.cz/krajinny-raz", ""),
                  ("MŽP instruction § 12/4 ZOPK", "https://mzp.gov.cz/system/files/2025-02/OAZK-Vestnik_9_2017_Metodicky_pokyn_12_4_ZOPK-20170930.pdf", "%PDF")],
    "inspire-parcels": [("INSPIRE parcels WFS", "https://services.cuzk.cz/wfs/inspire-cp-wfs.asp?service=WFS&request=GetCapabilities", "WFS_Capabilities")],
}


def check(label, url, expect, timeout=40):
    t0 = time.time()
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read(400000).decode("utf-8", "replace")
            final = r.geturl()
        if expect and expect not in body:
            return {"label": label, "url": url, "result": "CHANGED", "detail": f"answered, but '{expect}' is not in it (final address {final[:90]})"}
        return {"label": label, "url": url, "result": "OK", "detail": f"{len(body)} bytes, {time.time() - t0:.1f} s, final address {final[:90]}"}
    except urllib.error.HTTPError as ex:
        kind = "BLOCKED" if ex.code in (401, 403, 405, 407) else "FAIL"
        return {"label": label, "url": url, "result": kind, "detail": f"HTTP {ex.code} {ex.reason}"}
    except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError) as ex:
        why = str(getattr(ex, "reason", ex))
        return {"label": label, "url": url, "result": "BLOCKED" if "403" in why or "Tunnel" in why else "FAIL", "detail": why[:120]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only")
    ap.add_argument("--json")
    a = ap.parse_args()
    only = set(a.only.split(",")) if a.only else None
    jobs = [(sid, c) for sid, cs in CANDIDATES.items() if not only or sid in only for c in cs]
    with ThreadPoolExecutor(8) as ex:
        res = list(ex.map(lambda j: (j[0], check(*j[1])), jobs))
    out = {}
    for sid, r in res:
        out.setdefault(sid, []).append(r)
    print(f"{'source':24} {'result':8} candidate")
    for sid, rs in out.items():
        for r in rs:
            print(f"{sid:24} {r['result']:8} {r['label']}: {r['detail']}")
    summary = {sid: ("OK" if any(r['result'] == 'OK' for r in rs) else rs[0]['result']) for sid, rs in out.items()}
    print("\nanswering:", ", ".join(s for s, v in summary.items() if v == "OK") or "none")
    print("not answering:", ", ".join(f"{s} ({v})" for s, v in summary.items() if v != "OK") or "none")
    path = Path(a.json) if a.json else Path.home() / ".eko-posudky" / "probe.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"when": time.strftime("%Y-%m-%d %H:%M"), "results": out}, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
