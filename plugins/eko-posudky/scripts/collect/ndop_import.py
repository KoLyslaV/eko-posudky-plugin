#!/usr/bin/env python3
"""Convert an NDOP summary table (Markdown pipe table: Druh | Kategorie | Nálezů | Lokalizace | Poslední nález) to CSV.

Usage: ndop_import.py <ndop.md> <out.csv>
Row format: `střevlík zlatitý (*Carabus auratus*) | KO, VU | 1 | place list | 6.6.2020, author`.
Output columns (analyze_base.py, occurrence.source: ndop): latin, cesky, kategorie, pocet, lokalizace, posledni.
`kategorie` keeps legal categories (I/II/III from 2027; KO/SO/O in older tables) and Red List categories (CR/EN/VU/NT) comma separated, no spaces.
The first line of the file that contains `Pozitivních nálezů: N` gives the total (put N into case.yaml occurrence.records_total).
"""
import csv
import re
import sys
from pathlib import Path


def main(src: Path, out: Path):
    text = src.read_text(encoding="utf-8")
    total = re.search(r"Pozitivních nálezů:\s*(\d+)", text)
    rows = []
    for ln in text.splitlines():
        if not ln.startswith("|") or ln.startswith("|-") or ln.startswith("| Druh"):
            continue
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        m = re.match(r"(.+?)\s*\(\*(.+?)\*\)", cells[0])
        if not m or len(cells) < 5:
            continue
        rows.append({"latin": m.group(2), "cesky": m.group(1), "kategorie": re.sub(r"\s+", "", cells[1]), "pocet": cells[2],
                     "lokalizace": cells[3], "posledni": cells[4]})
    with open(out, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["latin", "cesky", "kategorie", "pocet", "lokalizace", "posledni"])
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} species -> {out}; total records in file: {total.group(1) if total else 'unknown'}")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
