#!/usr/bin/env python3
"""Contradictions between sources: shared helpers and the list document ("Seznam rozporů").

Every assessment is delivered in two versions plus one list (invariant 2):
  <doc>-s-rozpory.docx/pdf    the text carries `[OVĚŘIT: rozpor – A vs B]` where it uses one of the values
  <doc>-bez-rozporu.docx/pdf  the same text without those marks, with the value the author judges more probable
  rozpory.docx/pdf            one list for the case: what the sources say, which value the text uses and why,
                              why the contradiction arose, how to settle it (whom to ask, where to find it)

`case.yaml → contradictions` holds one entry per contradiction, either a mapping (preferred) or the short list form
[title, what the sources say, [documents]]:

  - title: "Výška oplocení: 1,8 m vs 1,5 m"
    sources: "B1 (B.3.4): 1,8 m; D.1.1.1: 1,5 m"      # what each source says
    used: "1,5 m"                                       # the value the text uses
    why_used: "..."                                     # why the author finds it more probable
    cause: "..."                                        # why the contradiction arose
    resolve: "..."                                      # whom to ask, where to get the information
    docs: [bp, kr]                                      # documents whose text uses either value (default: all, [] = none)
    not_in_text: ["1,8 m"]                              # optional: strings the version without marks must not contain

Usage: contradictions.py <case>      builds out/rozpory.docx and out/rozpory.pdf
"""
import re
import sys
import unicodedata
from pathlib import Path

import yaml

MARK = re.compile(r"[ \t]*\[OVĚŘIT:\s*rozpor[^\]]*\]")
REQUIRED = {"sources": "co říkají zdroje", "used": "použitá hodnota", "why_used": "proč je pravděpodobnější",
            "cause": "proč rozpor vznikl", "resolve": "jak ho vyřešit"}


def strip_marks(text: str) -> str:
    """Text of the version without contradiction marks (other [OVĚŘIT] points stay)."""
    return MARK.sub("", text)


def variant_name(doc_id, variant: str) -> str:
    base = doc_id or "posudek"
    return f"{base}-s-rozpory.docx" if variant == "marked" else f"{base}-bez-rozporu.docx"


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


def toks(s: str) -> set:
    """Words (5+ letters) and numbers by which a marker is matched to its entry."""
    s = "".join(ch for ch in unicodedata.normalize("NFKD", s.lower()) if not unicodedata.combining(ch))
    return {w for w in re.findall(r"\d+(?:,\d+)?|[a-z]{5,}", s)
            if (len(w) >= 5 or w[0].isdigit() and (len(w) >= 2 or "," in w)) and w != "rozpor"}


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
                    if toks(entry["title"]) & toks(mk):
                        found = found or heading
        if found:
            out.append((d, found))
    return out


def build_list(case: Path) -> Path | None:
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Cm, Pt

    cfg = yaml.safe_load((case / "case.yaml").read_text(encoding="utf-8"))
    items = entries(cfg)
    doc_cfgs = cfg.get("documents") or {}
    doc_ids = list(doc_cfgs) or [None]
    bad = [(e["title"], missing_fields(e)) for e in items if missing_fields(e)]
    if bad:
        sys.exit("contradictions: incomplete entries (each needs sources, used, why_used, cause, resolve):\n" +
                 "\n".join(f"  - {t}: missing {', '.join(m)}" for t, m in bad))

    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2)
    sec.top_margin = sec.bottom_margin = Cm(2)
    st = doc.styles["Normal"]
    st.font.name, st.font.size = "Calibri", Pt(10)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")

    def shade(cell, fill):
        pr = cell._tc.get_or_add_tcPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), fill)
        pr.append(shd)

    def para(text, size=10, bold=False, after=4, color=None):
        p = doc.add_paragraph()
        r = p.add_run(text)
        r.font.size, r.bold = Pt(size), bold
        if color:
            from docx.shared import RGBColor
            r.font.color.rgb = RGBColor.from_string(color)
        p.paragraph_format.space_after = Pt(after)
        return p

    subject = next((str(v.get("subject")) for v in doc_cfgs.values() if isinstance(v, dict) and v.get("subject")), "")
    para("Seznam rozporů ve zdrojích", 20, True, 4, "2F5D3A")
    if subject:
        para(subject, 12, False, 8)
    para("Pracovní verze k revizi autorizovanou osobou. Seznam doplňuje obě verze posudku (s rozpory v textu a bez nich). "
         "Hodnota, kterou text používá, je návrh zpracovatele podle toho, který zdroj je pravděpodobnější; o rozporu rozhoduje biolog "
         "nebo příslušný orgán. U každého rozporu je uvedeno, kde se v textu projevuje, proč vznikl a jak ho lze vyřešit.", 10, False, 8)
    if not items:
        para("Ve zdrojích nebyl nalezen žádný rozpor.", 11, True)
    else:
        para(f"Počet rozporů: {len(items)}", 11, True, 4)
        t = doc.add_table(rows=1, cols=3)
        t.style = "Table Grid"
        for c, h in zip(t.rows[0].cells, ("Č.", "Rozpor", "Hodnota použitá v textu")):
            c.text = ""
            c.paragraphs[0].add_run(h).bold = True
            shade(c, "DDE8DD")
        for i, e in enumerate(items, 1):
            row = t.add_row().cells
            row[0].text, row[1].text, row[2].text = str(i), e["title"], str(e["used"])
        t.autofit = False
        for col, w in zip(t.columns, (1.2, 9.3, 6.5)):
            col.width = Cm(w)
        for r in t.rows:
            for c, w in zip(r.cells, (1.2, 9.3, 6.5)):
                c.width = Cm(w)
        doc.add_paragraph()
        for i, e in enumerate(items, 1):
            h = para(f"{i}. {e['title']}", 12, True, 3, "2F5D3A")
            h.paragraph_format.keep_with_next = True
            where = locate(case, e, doc_ids)
            if where:
                names = {"bp": "Biologické posouzení", "kr": "Krajinný ráz", "par67": "Hodnocení podle § 67"}
                where_txt = "; ".join(f"{names.get(d, d or 'posudek')}: {h_}" for d, h_ in where)
            elif e.get("docs") == []:
                where_txt = "v textu posudků se nepromítá (týká se podkladů)"
            else:
                where_txt = "nenalezeno v textu (doplňte značku [OVĚŘIT: rozpor …])"
            rows = [("Kde se projeví v textu", where_txt), ("Co říkají zdroje", e["sources"]),
                    ("Hodnota použitá v textu", f"{e['used']}. {e['why_used']}"),
                    ("Proč rozpor vznikl", e["cause"]), ("Jak ho vyřešit", e["resolve"])]
            tb = doc.add_table(rows=0, cols=2)
            tb.style = "Table Grid"
            tb.autofit = False
            tb.columns[0].width, tb.columns[1].width = Cm(4.2), Cm(12.8)
            for lab, val in rows:
                cells = tb.add_row().cells
                cells[0].text, cells[1].text = lab, str(val)
                cells[0].paragraphs[0].runs[0].bold = True
                shade(cells[0], "EEF3EE")
                cells[0].width, cells[1].width = Cm(4.2), Cm(12.8)
            doc.add_paragraph().paragraph_format.space_after = Pt(2)
    out = case / "out" / "rozpory.docx"
    out.parent.mkdir(exist_ok=True)
    doc.save(out)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import build_docx
    if build_docx.soffice_bin():
        build_docx.to_pdf(out)
    print(f"built {out.name} ({len(items)} contradictions)" + ("; pdf rozpory.pdf" if out.with_suffix('.pdf').exists() else ""))
    return out


if __name__ == "__main__":
    build_list(Path(sys.argv[1]))
