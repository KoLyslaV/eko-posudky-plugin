#!/usr/bin/env python3
"""Points to verify: the list document ("Seznam míst k ověření") and the matching of text marks to their entries.

Every `[OVĚŘIT: reason]` mark in the chapters belongs to one entry of `case.yaml → verify` (contradiction marks
`[OVĚŘIT: rozpor …]` belong to `contradictions` instead). The plain version has no marks, so the list is where the biologist
finds what is unknown, why, and where to find it:

  verify:
    - title: "Kategorie ochrany zjištěných druhů"
      match: ["kategorie ochrany", "červeného seznamu"]    # substrings of the marks (case and diacritics ignored)
      why_unknown: "..."          # why we do not know it / why the text could not verify it
      where_to_find: "..."        # whom to ask, which register, which document
      in_plain: "..."             # how the plain version words it (the limit stated in ordinary words, or: sentence stands true without the mark)
      needs_access: "..."         # optional: an access only the user can give (e.g. the ISOP/NDOP sign-in); the list then says what the plugin needs from them
      docs: [bp]                  # optional: documents that carry the marks (default: all)
      plain_contains: ["není doloženo"]   # optional but recommended: words the plain version really contains (check verifies them)
      not_in_plain: ["17 m"]      # optional: strings the plain version must not contain (e.g. a guessed value)

Marks that begin with `doplnit` (identification data the case did not supply) are covered by a built-in entry.

Usage: overeni.py <case>      builds out/overeni.docx and out/overeni.pdf
"""
import re
import sys
import unicodedata
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))   # -I drops the script dir from sys.path

import sources as srcmod
import versions

REQUIRED = {"why_unknown": "proč to nevíme", "where_to_find": "kde to zjistit", "in_plain": "jak to čte čistý text"}
MARK = re.compile(r"\[OVĚŘIT:?([^\]]*)\]")
AUTO = {"title": "Chybějící identifikační údaje", "match": ["doplnit"],
        "why_unknown": "Objednatel, investor nebo projektant nebyli v podkladech ani v zadání případu uvedeni.",
        "where_to_find": "Od objednatele posudku nebo z výzvy orgánu ochrany přírody; zapsat do case.yaml (zamer, zpracovatel) a sestavit znovu.",
        "in_plain": "V identifikační tabulce stojí „neuvedeno“.", "docs": None, "_auto": True}


def fold(s: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFKD", s.lower()) if not unicodedata.combining(ch))


def entries(cfg: dict) -> list:
    out = []
    for e in cfg.get("verify") or []:
        d = dict(e)
        d["title"] = str(d.get("title", "")).strip()
        m = d.get("match") or []
        d["match"] = [m] if isinstance(m, str) else list(m)
        d.setdefault("docs", None)
        out.append(d)
    return out


def applies(entry: dict, doc_id) -> bool:
    docs = entry.get("docs")
    return docs is None or (bool(docs) and (not doc_id or doc_id in docs))


def missing_fields(entry: dict) -> list:
    miss = [k for k in REQUIRED if not str(entry.get(k) or "").strip()]
    if not entry.get("match"):
        miss.append("match")
    return miss


def reasons(text: str) -> list:
    """Reasons of all non-contradiction marks in a text, as written (empty string = a bare [OVĚŘIT])."""
    out = []
    for m in MARK.finditer(text):
        r = m.group(1).strip()
        if not re.match(r"rozpor\b", r, re.I):
            out.append(r)
    return out


def owner_of(reason: str, items: list):
    """The entry with the most specific match: the longest `match` substring found in the reason wins (ties: the earlier entry); built-in entry last.
    A generic entry (e.g. "§") therefore cannot swallow the marks of a specific one."""
    f = fold(reason)
    best, best_len = None, 0
    for e in items + [AUTO]:
        for s in e["match"]:
            s = fold(str(s))
            if s.strip() and s in f and len(s) > best_len:
                best, best_len = e, len(s)
    return best


def cover(texts: list, items: list):
    """(marks without an entry, bare marks, {entry title: number of marks}) over the given texts."""
    unmatched, bare, count = [], [], {}
    for t in texts:
        for r in reasons(t):
            if not r:
                bare.append(r)
                continue
            e = owner_of(r, items)
            if e is None:
                unmatched.append(r)
            else:
                count[e["title"]] = count.get(e["title"], 0) + 1
    return list(dict.fromkeys(unmatched)), bare, count


def sources(case: Path, cfg: dict) -> list:
    """[(doc id, chapter heading, text of the chapter)] for every chapter file of every document."""
    out = []
    for d in (list(cfg.get("documents") or {}) or [None]):
        folder = case / "content" / d if d else case / "content"
        for f in sorted(folder.glob("*.md")):
            out.append((d, f.stem, f.read_text(encoding="utf-8")))
    return out


def locate(case: Path, cfg: dict, entry: dict) -> list:
    """Where the text carries marks of the entry: [(doc id, chapter heading)]."""
    found = []
    for d, stem, text in sources(case, cfg):
        if not applies(entry, d):
            continue
        heading = stem
        for line in text.splitlines():
            m = re.match(r"#{1,4}\s+(.*)", line)
            if m:
                heading = m.group(1).strip()
            for r in reasons(line):
                if owner_of(r, [entry]) is entry and (d, heading) not in found:
                    found.append((d, heading))
    return found


def build_list(case: Path):
    from listdoc import ListDoc

    cfg = yaml.safe_load((case / "case.yaml").read_text(encoding="utf-8"))
    items = entries(cfg)
    bad = [(e["title"], missing_fields(e)) for e in items if missing_fields(e)]
    if bad:
        sys.exit("verify: incomplete entries (each needs match, why_unknown, where_to_find, in_plain):\n" +
                 "\n".join(f"  - {t}: missing {', '.join(m)}" for t, m in bad))
    src = sources(case, cfg)
    unmatched, bare, count = cover([t for _, _, t in src], items)
    if unmatched or bare:
        sys.exit("verify: marks without an entry in case.yaml → verify (add one whose `match` occurs in the mark):\n" +
                 "\n".join(f"  - {u}" for u in unmatched) + ("\n  - a bare [OVĚŘIT] without a reason" if bare else ""))
    from docx import Document
    gen = 0     # `[OVĚŘIT: doplnit …]` written by the build itself for identification data the case did not supply
    for d in (list(cfg.get("documents") or {}) or [None]):
        f = case / "out" / versions.variant_name(d, "marked")
        if f.exists():
            dd = Document(str(f))
            blob = "\n".join(p.text for p in dd.paragraphs) + "\n".join(c.text for t in dd.tables for r in t.rows for c in r.cells)
            gen = max(gen, len(re.findall(r"\[OVĚŘIT: doplnit", blob)))
    if gen > count.get(AUTO["title"], 0):
        count[AUTO["title"]] = gen
    used = [e for e in items if count.get(e["title"])]
    if count.get(AUTO["title"]):
        used.append(AUTO)
    doc_cfgs = cfg.get("documents") or {}
    names = {"bp": "Biologické posouzení", "kr": "Krajinný ráz", "par67": "Hodnocení podle § 67", "pn": "Ptáci a netopýři"}
    ld = ListDoc()
    subject = next((str(v.get("subject")) for v in doc_cfgs.values() if isinstance(v, dict) and v.get("subject")), "")
    ld.para("Seznam míst k ověření", 20, True, 4, "2F5D3A")
    if subject:
        ld.para(subject, 12, False, 8)
    ld.para("Pracovní verze k revizi autorizovanou osobou. Seznam doplňuje verze posudku: v první a druhé verzi jsou tato místa v textu označena "
            "žlutě jako [OVĚŘIT], v čistém textu jsou vyjádřena běžnou větou nebo vynechána. Na seznamu zůstává jen to, co plugin nemohl zjistit "
            "z veřejných zdrojů: buď k tomu potřebuje přístup, který může dát jen uživatel (označeno „Přístup“), nebo musí rozhodnout či potvrdit člověk "
            "(označeno „Člověk“). Co plugin dohledal a přečetl sám, je v oddíle „Dohledáno z veřejných zdrojů“ na konci. Rozpory mezi zdroji jsou "
            "v samostatném seznamu rozporů.", 10, False, 8)
    verified = srcmod.rows_for_list(case, cfg)
    if not used:
        ld.para("V textu nejsou žádná místa k ověření.", 11, True)
    else:
        n = sum(count.values())
        ld.para(f"Počet míst k ověření: {len(used)} (značek v textu: {n})", 11, True, 4)
        ld.summary(("Č.", "Místo k ověření", "Druh", "Značek"),
                   [(i, e["title"], "Přístup" if e.get("needs_access") else "Člověk", count.get(e["title"], 0)) for i, e in enumerate(used, 1)],
                   (1.0, 11.5, 2.5, 2.0))
        for i, e in enumerate(used, 1):
            where = locate(case, cfg, e)
            where_txt = "; ".join(f"{names.get(d, d or 'posudek')}: {h}" for d, h in where) or "v textu nenalezeno"
            rows = [("Kde se projeví v textu", where_txt), ("Proč to nevíme", e["why_unknown"]),
                    ("Kde to zjistit", e["where_to_find"])]
            if str(e.get("needs_access") or "").strip():
                rows.append(("Co plugin potřebuje od vás", e["needs_access"]))
            rows.append(("Jak to čte čistý text", e["in_plain"]))
            ld.entry(i, e["title"], rows)
    if verified:
        ld.para("Dohledáno z veřejných zdrojů (plugin přečetl sám)", 14, True, 4, "2F5D3A")
        ld.para("U každé položky je uložená kopie zdroje, adresa, datum stažení a doslovná citace, kterou kontrola nalezla v uložené kopii.", 10, False, 6)
        for i, (claim, where, stitle, url, got, quote) in enumerate(verified, 1):
            ld.entry(i, claim, [("Zdroj", stitle + (f" ({where})" if where else "")), ("Adresa", url), ("Staženo", got), ("Doslovná citace", quote)])
    return ld.save(case / "out" / "overeni.docx", f"{len(used)} points to verify, {sum(count.values())} marks, {len(verified)} verified from public sources")


if __name__ == "__main__":
    build_list(Path(sys.argv[1]))
