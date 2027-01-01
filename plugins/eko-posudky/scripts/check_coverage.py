#!/usr/bin/env python3
"""Soft coverage checks for a built document (notes, never failures): which legal provisions, standards and measured-looking numbers
in the text have no record behind them. They list what a reviewer would have to look up; the biologist decides.

  provisions_without_record   "§ N" in the text that no `verified` record (claim / where / quote) mentions
  standards_without_record    "SPPK X00 000" / "ČSN nn nnnn" in the text without a `verified` record and without an [OVĚŘIT] in the same paragraph
  numbers_without_source      "N m", "N m²", "N ha", "N km" in the text that appear in no data file of the case
"""
import json
import re
from pathlib import Path

PROVISION = re.compile(r"§\s*(\d+[a-z]?)(?![\d/])")
SPPK = re.compile(r"SPPK\s+([A-Z])?\s?(\d{2})\s?(\d{3})")
CSN = re.compile(r"ČSN\s+(\d{2})\s?(\d{4})")
MEASURE = re.compile(r"(?<![\w/,.])(\d{1,3}(?:[ \u00a0]\d{3})*(?:,\d+)?|\d+(?:,\d+)?)\s*(m²|m2|km|ha|m)(?![\w²])")
MARK = re.compile(r"\[(?:OVĚŘIT|DOPLNIT)")


def _record_text(cfg: dict) -> str:
    return " ".join(f"{v.get('claim', '')} {v.get('where', '')} {v.get('quote', '')}" for v in (cfg.get("verified") or []) if isinstance(v, dict))


def provisions_without_record(cfg: dict, text: str) -> list:
    """Paragraph numbers ("§ 83a") cited in the text that no verified record mentions (an act-independent match: § 5 of ZOPK and of another act are one key)."""
    have = set(PROVISION.findall(_record_text(cfg)))
    cited = {}
    for line in text.splitlines():
        for n in PROVISION.findall(line):
            cited.setdefault(n, 0)
            cited[n] += 1
    missing = sorted((n for n in cited if n not in have), key=lambda x: (int(re.match(r"\d+", x).group()), x))
    return [f"§ {n} ({cited[n]}x)" for n in missing]


def standards_without_record(cfg: dict, text: str) -> list:
    """Standard numbers in the text with neither a verified record nor an [OVĚŘIT] in their paragraph."""
    rec = re.sub(r"\s+", "", _record_text(cfg)).upper()
    out = {}
    for line in text.splitlines():
        if MARK.search(line):
            continue
        for m in SPPK.finditer(line):
            key = f"{m.group(1) or ''}{m.group(2)}{m.group(3)}".upper()
            if key not in rec:
                out[f"SPPK {m.group(1) or ''}{m.group(2)} {m.group(3)}".replace("SPPK  ", "SPPK ")] = 1
        for m in CSN.finditer(line):
            key = f"{m.group(1)}{m.group(2)}"
            if key not in rec:
                out[f"ČSN {m.group(1)} {m.group(2)}"] = 1
    return sorted(out)


def _num(s: str) -> float:
    return float(re.sub(r"[ \u00a0]", "", s).replace(",", "."))


def _known_numbers(case: Path) -> set:
    """Every number of the data the text may rest on: facts, snippets, all proximity files, case.yaml and the parcel/occurrence notes."""
    blobs = []
    for rel in ("work/facts.json", "work/snippets.json", "case.yaml", "inputs/geodata/podklady.md", "work/gaps.md"):
        f = case / rel
        if f.exists():
            blobs.append(f.read_text(encoding="utf-8", errors="ignore"))
    for f in (case / "work").glob("proximity*.json"):
        blobs.append(f.read_text(encoding="utf-8", errors="ignore"))
    vals = set()
    for b in blobs:
        for m in re.finditer(r"(?<![\w.])(\d+(?:[.,]\d+)?)(?![\w])", b):
            try:
                vals.add(float(m.group(1).replace(",", ".")))
            except ValueError:
                pass
    return vals


def numbers_without_source(case: Path, text: str) -> list:
    """Distances and areas written in the text that occur in no data file. Small values (< 20 m) and values inside a marked sentence are skipped."""
    known = _known_numbers(case)
    if not known:
        return []
    out = {}
    for line in text.splitlines():
        if MARK.search(line):
            continue
        for m in MEASURE.finditer(line):
            v, unit = _num(m.group(1)), m.group(2)
            if unit == "m" and v < 20:
                continue
            cands = {v}
            if unit == "km":
                cands.add(v * 1000)
            if unit == "ha":
                cands |= {v * 10000}
            tol = 0.51 if float(v).is_integer() else 0.051 + (0.5 if unit in ("m", "m²", "m2") else 0)
            if not any(abs(k - c) <= tol or (c >= 1000 and abs(k - c) / c <= 0.005) for c in cands for k in known):
                out.setdefault(f"{m.group(1)} {unit}", 0)
                out[f"{m.group(1)} {unit}"] += 1
    return [f"{k} ({n}x)" if n > 1 else k for k, n in out.items()]
