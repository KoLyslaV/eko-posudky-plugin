#!/usr/bin/env python3
"""GBIF occurrence records around the site (stand-in for NDOP when no ISOP account exists).

Usage: gbif.py <zamer_parcely.geojson> <out.csv> [half_side_m=1500]
Takes the bounding box of the site (S-JTSK GeoJSON) widened by half_side_m, downloads every georeferenced record
(api.gbif.org, no key needed, paged) and writes the columns analyze_base.py expects:
sci, species, lon, lat, year, date, dataset, basis, recordedBy, cls, kingdom.
GBIF mixes herbarium specimens, citizen-science observations (iNaturalist, eBird) and survey datasets: the
`basis` and `dataset` columns say which. Records are indications, not a survey; coordinate precision varies.
"""
import csv
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

from pyproj import Transformer
from shapely.geometry import shape
from shapely.ops import unary_union


def main(footprint: Path, out: Path, half: int = 1500):
    g = unary_union([shape(f["geometry"]) for f in json.loads(footprint.read_text(encoding="utf-8"))["features"]])
    x0, y0, x1, y1 = g.bounds
    to = Transformer.from_crs(5514, 4326, always_xy=True)
    lon0, lat0 = to.transform(x0 - half, y0 - half)
    lon1, lat1 = to.transform(x1 + half, y1 + half)
    geom = f"POLYGON(({lon0:.5f} {lat0:.5f},{lon1:.5f} {lat0:.5f},{lon1:.5f} {lat1:.5f},{lon0:.5f} {lat1:.5f},{lon0:.5f} {lat0:.5f}))"
    rows, offset = [], 0
    while True:
        q = urllib.parse.urlencode({"geometry": geom, "hasCoordinate": "true", "country": "CZ", "limit": 300, "offset": offset})
        req = urllib.request.Request("https://api.gbif.org/v1/occurrence/search?" + q, headers={"User-Agent": "eko-posudky"})
        data = json.loads(urllib.request.urlopen(req, timeout=120).read())
        for r in data["results"]:
            rows.append({"sci": r.get("scientificName", ""), "species": r.get("species") or r.get("scientificName", ""), "lon": r["decimalLongitude"],
                         "lat": r["decimalLatitude"], "year": r.get("year", ""), "date": (r.get("eventDate") or "")[:10], "dataset": r.get("datasetKey", ""),
                         "basis": r.get("basisOfRecord", ""), "recordedBy": r.get("recordedBy", ""), "cls": r.get("class", ""), "kingdom": r.get("kingdom", "")})
        offset += 300
        if data.get("endOfRecords") or offset >= 100000:
            break
        time.sleep(0.2)
    with open(out, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ["sci"])
        w.writeheader()
        w.writerows(rows)
    print(f"GBIF: {len(rows)} records -> {out}")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 1500)
