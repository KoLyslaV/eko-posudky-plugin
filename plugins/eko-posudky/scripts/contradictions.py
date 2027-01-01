#!/usr/bin/env python3
"""Contradictions between sources: shared helpers and the list document ("Seznam rozporů").

Every assessment is delivered in three versions plus two lists (invariant 2; see versions.py for the three versions):
  <doc>-s-rozpory.docx/pdf    the text carries `[OVĚŘIT: rozpor – A vs B]` where it uses one of the values
  <doc>-bez-rozporu.docx/pdf  the same text without those marks, with the value the author judges more probable
  <doc>-cisty-text.docx/pdf   no marks at all (points to verify are worded in plain sentences)
  rozpory.docx/pdf            one list of contradictions for the case: what the sources say, which value the text uses and why,
                              why the contradiction arose, how to settle it (whom to ask, where to find it)

`case.yaml → contradictions` holds one entry per contradiction, either a mapping (preferred) or the short list form
[title, what the sources say, [documents]]:

  - title: "Výška oplocení: 1,8 m vs 1,5 m"
    sources: "B1 (B.3.4): 1,8 m; D.1.1.1: 1,5 m"      # what each source says
    used: "1,5 m"                                       # the value the text uses
    why_used: "..."                                     # why the author finds it more probable
    cause: "..."                                        # why the contradiction arose
    resolve: "..."                                      # whom to ask, where to get the information
    marker: "oplocení"                                  # optional: a substring that identifies this entry's inline mark (default: a word or number shared with the title)
    docs: [bp, kr]                                      # documents whose text uses either value (default: all, [] = none)
    not_in_text: ["1,8 m"]                              # optional: strings the version without marks must not contain

Usage: contradictions.py <case>      builds out/rozpory.docx and out/rozpory.pdf
"""
import re
import sys
import unicodedata
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))   # -I drops the script dir from sys.path

MARK = re.compile(r"[ \t]*\[OVĚŘIT:\s*rozpor[^\]]*\]")
REQUIRED = {"sources": "co říkají zdroje", "used": "použitá hodnota", "why_used": "proč je pravděpodobnější",
            "cause": "proč rozpor vznikl", "resolve": "jak ho vyřešit"}


def strip_marks(text: str) -> str:
    """Text of the version without contradiction marks (other [OVĚŘIT] points stay)."""
    return MARK.sub("", text)


def variant_name(doc_id, variant: str) -> str:
    import versions
    return versions.variant_name(doc_id, variant)


def normalize(entry) -> dict:
    if isinstance(entry, dict):
        d = dict(entry)
    else:
        d = {"title": entry[0], "sources": entry[1] if len(entry) > 1 else "", "docs": entry[2] if len(entry) > 2 else None}
    d["title"] = str(d.get("title", "")).strip()
    d.setdefault("docs", None)
    return d


def entries(cfg: dict) -> list:
    return [normalize(e) for e in (cfg.get("contradictions") or [])]


def applies(entry: dict, doc_id) -> bool:
    docs = entry.get("docs")
    return docs is None or (bool(docs) and (not doc_id or doc_id in docs))


def missing_fields(entry: dict) -> list:
    return [k for k in REQUIRED if not str(entry.get(k) or "").strip()]


def items_with_rejected(cfg: dict, doc_id) -> list:
    """Entries of this document that name rejected values (`not_in_text`), normalised to a list."""
    out = []
    for e in entries(cfg):
        if applies(e, doc_id) and e.get("not_in_text"):
            out.append({"title": e["title"], "not_in_text": e["not_in_text"]})
    return out


def toks(s: str) -> set:
    """Words (5+ letters) and numbers by which a marker is matched to its entry."""
    s = "".join(ch for ch in unicodedata.normalize("NFKD", s.lower()) if not unicodedata.combining(ch))
    return {w for w in re.findall(r"\d+(?:,\d+)?|[a-z]{5,}", s)
            if (len(w) >= 5 or w[0].isdigit() and (len(w) >= 2 or "," in w)) and w != "rozpor"}


def fold(s: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFKD", s.lower()) if not unicodedata.combining(ch))


def belongs(entry: dict, mark: str) -> bool:
    """Does the inline mark belong to the entry? With `marker:` (a substring or a list of them) only that decides; without it the title and the
    mark must share a word of 5+ letters or a number (which collides on common words - say `marker:` when two entries share one)."""
    mk = entry.get("marker")
    if mk:
        return any(fold(str(x)) in fold(mark) for x in ([mk] if isinstance(mk, str) else mk))
    return bool(toks(entry["title"]) & toks(mark))


def markers(text: str) -> list:
    return list(dict.fromkeys(re.findall(r"\[OVĚŘIT:\s*rozpor[^\]]*\]", text)))


def locate(case: Path, entry: dict, doc_ids: list) -> list:
    """Where the text carries the entry's marker: [(doc id, chapter heading)]."""
    out = []
    for d in doc_ids:
        if not applies(entry, d):
            continue
        folder = case / "content" / d if d else case / "content"
        found = None
        for f in sorted(folder.glob("*.md")):
            heading = f.stem
            for line in f.read_text(encoding="utf-8").splitlines():
                m = re.match(r"#{1,4}\s+(.*)", line)
                if m:
                    heading = m.group(1).strip()
                for mk in markers(line):
                    if belongs(entry, mk):
                        found = found or heading
        if found:
            out.append((d, found))
    return out


def build_list(case: Path) -> Path | None:
    from listdoc import ListDoc

    cfg = yaml.safe_load((case / "case.yaml").read_text(encoding="utf-8"))
    items = entries(cfg)
    doc_cfgs = cfg.get("documents") or {}
    doc_ids = list(doc_cfgs) or [None]
    bad = [(e["title"], missing_fields(e)) for e in items if missing_fields(e)]
    if bad:
        sys.exit("contradictions: incomplete entries (each needs sources, used, why_used, cause, resolve):\n" +
                 "\n".join(f"  - {t}: missing {', '.join(m)}" for t, m in bad))
    ld = ListDoc()
    subject = next((str(v.get("subject")) for v in doc_cfgs.values() if isinstance(v, dict) and v.get("subject")), "")
    ld.para("Seznam rozporů ve zdrojích", 20, True, 4, "2F5D3A")
    if subject:
        ld.para(subject, 12, False, 8)
    ld.para("Pracovní verze k revizi autorizovanou osobou. Seznam doplňuje verze posudku (s rozpory v textu, bez rozporů a čistý text). "
            "Hodnota, kterou text používá, je návrh zpracovatele podle toho, který zdroj je pravděpodobnější; o rozporu rozhoduje biolog "
            "nebo příslušný orgán. U každého rozporu je uvedeno, kde se v textu projevuje, proč vznikl a jak ho lze vyřešit.", 10, False, 8)
    if not items:
        ld.para("Ve zdrojích nebyl nalezen žádný rozpor.", 11, True)
    else:
        ld.para(f"Počet rozporů: {len(items)}", 11, True, 4)
        ld.summary(("Č.", "Rozpor", "Hodnota použitá v textu"),
                   [(i, e["title"], e["used"]) for i, e in enumerate(items, 1)], (1.2, 9.3, 6.5))
        names = {"bp": "Biologické posouzení", "kr": "Krajinný ráz", "par67": "Hodnocení podle § 67", "pn": "Ptáci a netopýři"}
        for i, e in enumerate(items, 1):
            where = locate(case, e, doc_ids)
            if where:
                where_txt = "; ".join(f"{names.get(d, d or 'posudek')}: {h_}" for d, h_ in where)
            elif e.get("docs") == []:
                where_txt = "v textu posudků se nepromítá (týká se podkladů)"
            else:
                where_txt = "nenalezeno v textu (doplňte značku [OVĚŘIT: rozpor …])"
            ld.entry(i, e["title"], [("Kde se projeví v textu", where_txt), ("Co říkají zdroje", e["sources"]),
                                     ("Hodnota použitá v textu", f"{e['used']}. {e['why_used']}"),
                                     ("Proč rozpor vznikl", e["cause"]), ("Jak ho vyřešit", e["resolve"])])
    return ld.save(case / "out" / "rozpory.docx", f"{len(items)} contradictions")


if __name__ == "__main__":
    build_list(Path(sys.argv[1]))
