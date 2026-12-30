#!/usr/bin/env python3
"""Visual themes of the posudek DOCX (own look, not derived from any other tool's documents).

Applied by build_docx.py after the document is built (case.yaml `document.theme`, default `herbar`):
  herbar    Herbář          Cambria, forest green and ochre, ochre bar on chapter titles, booktabs-style tables (default)
  zapisnik  Terénní zápisník  Arial 9.5, charcoal band on chapter titles, zebra tables
  mapa      Mapový list     Cambria headings + Arial text, burgundy, title spine, ruled tables
Fonts are limited to Office-standard families (Cambria, Arial) so the DOCX looks the same in Word without installed fonts.
Only appearance changes; text and structure stay as they are.
Usage (standalone): themes.py <in.docx> <out.docx> <theme>"""
import copy, re, subprocess, sys
from pathlib import Path
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

KIND_LABEL = 'BIOLOGICKÉ POSOUZENÍ'
THEMES = {
 "herbar": dict(name="Herbář", body="Cambria", head="Cambria", size=10.5, line=1.2,
    ink="262B26", accent="1F4D3A", accent2="B5832A", muted="6B6F66", rule="CFC8B4", tint="F3EFE3",
    h1="bar", table="booktabs", title="left"),
 "zapisnik": dict(name="Terénní zápisník", body="Arial", head="Arial", size=9.5, line=1.25,
    ink="23292E", accent="2D3A40", accent2="C2410C", muted="6A737A", rule="D5D9DC", tint="EEF0F1",
    h1="band", table="zebra", title="block"),
 "mapa": dict(name="Mapový list", body="Arial", head="Cambria", size=9.5, line=1.25,
    ink="2B2626", accent="6E1F33", accent2="8C7B6B", muted="76706B", rule="D9D0C8", tint="F5EFEA",
    h1="rule", table="ruled", title="spine"),
}

def rfonts(rPr, font):
    rf = rPr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts"); rPr.insert(0, rf)
    for a in list(rf.attrib):
        del rf.attrib[a]
    for a in ("ascii", "hAnsi", "cs", "eastAsia"):
        rf.set(qn("w:" + a), font)

def style_font(st, font, size=None, bold=None, italic=None, color=None, caps=None, spacing=None):
    st.font.name = font
    rfonts(st.element.get_or_add_rPr(), font)
    if size: st.font.size = Pt(size)
    if bold is not None: st.font.bold = bold
    if italic is not None: st.font.italic = italic
    if color: st.font.color.rgb = RGBColor.from_string(color)
    if caps is not None: st.font.small_caps = caps
    if spacing is not None:
        sp = OxmlElement("w:spacing"); sp.set(qn("w:val"), str(spacing)); st.element.get_or_add_rPr().append(sp)

def pborder(p, side, sz=8, color="000000", space=4):
    pPr = p._p.get_or_add_pPr()
    bd = pPr.find(qn("w:pBdr"))
    if bd is None:
        bd = OxmlElement("w:pBdr"); pPr.append(bd)
    e = OxmlElement("w:" + side)
    for k, v in (("val", "single"), ("sz", sz), ("space", space), ("color", color)):
        e.set(qn("w:" + k), str(v))
    bd.append(e)

def pshade(p, fill):
    pPr = p._p.get_or_add_pPr()
    s = OxmlElement("w:shd")
    for k, v in (("val", "clear"), ("color", "auto"), ("fill", fill)):
        s.set(qn("w:" + k), v)
    pPr.append(s)

def cell_shade(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr()
    for s in tcPr.findall(qn("w:shd")): tcPr.remove(s)
    s = OxmlElement("w:shd")
    for k, v in (("val", "clear"), ("color", "auto"), ("fill", fill)):
        s.set(qn("w:" + k), v)
    tcPr.append(s)

def cell_borders(cell, **edges):
    tcPr = cell._tc.get_or_add_tcPr()
    b = tcPr.find(qn("w:tcBorders"))
    if b is None:
        b = OxmlElement("w:tcBorders"); tcPr.append(b)
    for edge, (sz, color) in edges.items():
        e = OxmlElement("w:" + edge)
        e.set(qn("w:val"), "nil" if not sz else "single"); e.set(qn("w:sz"), str(sz or 0))
        e.set(qn("w:color"), color or "auto"); b.append(e)

def tbl_borders(tbl, **edges):
    tblPr = tbl._tbl.tblPr
    for old in tblPr.findall(qn("w:tblBorders")): tblPr.remove(old)
    b = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        sz, color = edges.get(edge, (0, None))
        e = OxmlElement("w:" + edge)
        e.set(qn("w:val"), "single" if sz else "nil"); e.set(qn("w:sz"), str(sz)); e.set(qn("w:color"), color or "auto")
        b.append(e)
    tblPr.append(b)

def cell_margins(tbl, top=60, bottom=60, left=90, right=90):
    tblPr = tbl._tbl.tblPr
    for old in tblPr.findall(qn("w:tblCellMar")): tblPr.remove(old)
    m = OxmlElement("w:tblCellMar")
    for k, v in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        e = OxmlElement("w:" + k); e.set(qn("w:w"), str(v)); e.set(qn("w:type"), "dxa"); m.append(e)
    tblPr.append(m)

def fld(par, instr, cached="1", **fmt):
    def mk(kind):
        r = par.add_run(); c = OxmlElement("w:fldChar"); c.set(qn("w:fldCharType"), kind); r._r.append(c); return r
    runs = [mk("begin")]
    r = par.add_run(); it = OxmlElement("w:instrText"); it.set(qn("xml:space"), "preserve"); it.text = f" {instr} "; r._r.append(it); runs.append(r)
    runs.append(mk("separate")); runs.append(par.add_run(cached)); runs.append(mk("end"))
    for r in runs: fmt_run(r, **fmt)

def fmt_run(r, font=None, size=None, bold=None, italic=None, color=None, caps=None, spacing=None):
    if font: rfonts(r._r.get_or_add_rPr(), font)
    if size: r.font.size = Pt(size)
    if bold is not None: r.font.bold = bold
    if italic is not None: r.font.italic = italic
    if color: r.font.color.rgb = RGBColor.from_string(color)
    if caps is not None: r.font.small_caps = caps
    if spacing is not None:
        sp = OxmlElement("w:spacing"); sp.set(qn("w:val"), str(spacing)); r._r.get_or_add_rPr().append(sp)
    return r

def clear_par(p):
    for ch in list(p._p):
        if ch.tag != qn("w:pPr"): p._p.remove(ch)

def remove(p): p._p.getparent().remove(p._p)

def new_par_before(anchor_el, text="", style=None):
    """Insert a fresh empty paragraph before an element; returns python-docx Paragraph."""
    from docx.text.paragraph import Paragraph
    p = OxmlElement("w:p"); anchor_el.addprevious(p)
    par = Paragraph(p, None)
    return par

# ------------------------------------------------------------------ styles
def styles(doc, T):
    n = doc.styles["Normal"]
    style_font(n, T["body"], T["size"], color=T["ink"])
    n.paragraph_format.line_spacing = T["line"]
    n.paragraph_format.space_after = Pt(6)
    hs = {"herbar": {1: (19, True, "accent"), 2: (13, True, "accent"), 3: (11.5, False, "accent2"), 4: (10.5, True, "ink"), 5: (10.5, False, "muted")},
          "zapisnik": {1: (15, True, "accent"), 2: (11.5, True, "accent2"), 3: (10, True, "accent"), 4: (9.5, True, "ink"), 5: (9.5, False, "muted")},
          "mapa": {1: (20, True, "accent"), 2: (13, True, "accent"), 3: (11, False, "accent2"), 4: (10, True, "ink"), 5: (10, False, "muted")}}
    key = [k for k, v in THEMES.items() if v is T][0]
    for lvl, (size, bold, col) in hs[key].items():
        h = doc.styles[f"Heading {lvl}"]
        style_font(h, T["head"], size, bold=bold, italic=(key == "herbar" and lvl == 3), color=T[col])
        pf = h.paragraph_format
        pf.space_before = Pt({1: 6, 2: 16, 3: 12}.get(lvl, 10)); pf.space_after = Pt({1: 10, 2: 5}.get(lvl, 4)); pf.keep_with_next = True
        pf.line_spacing = 1.05
    cap = doc.styles["Caption"]
    style_font(cap, T["body"] if key != "mapa" else T["body"], T["size"] - 1.5, bold=False, italic=False, color=T["muted"])
    cap.paragraph_format.space_after = Pt(8)
    for i, (sz, b) in enumerate(((T["size"], True), (T["size"], False), (T["size"] - 1, False)), 1):
        st = doc.styles[f"TOC {i}"]
        style_font(st, T["body"], sz, bold=b, color=T["ink"] if i < 3 else T["muted"])
        st.paragraph_format.space_before = Pt(5 if i == 1 else 0); st.paragraph_format.space_after = Pt(1)
        st.paragraph_format.left_indent = Cm(0.55 * (i - 1))
    tf = doc.styles["Table of Figures"]; style_font(tf, T["body"], T["size"] - 0.5, color=T["ink"])
    doc.styles["List Bullet"].font.name = T["body"]
    rfonts(doc.styles["List Bullet"].element.get_or_add_rPr(), T["body"])

# ------------------------------------------------------------------ headings, body text, captions
def headings_and_body(doc, T):
    for p in doc.paragraphs:
        sn = p.style.name
        if sn == "Normal" and p.alignment == WD_ALIGN_PARAGRAPH.JUSTIFY:
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        if sn == "List Bullet":
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        if sn.startswith("Heading"):
            lvl = int(sn.split()[-1])
            m = re.match(r"^([A-D]\.(?:\d+)*(?:\.\d+)*|\d+(?:\.\d+)*\.?)\s+(.*)$", p.text)
            if lvl <= 3 and m and p.runs:
                num, rest = m.group(1), m.group(2)
                clear_par(p)
                r1 = p.add_run(num + "\u2002" if lvl > 1 else num + "\u2003")
                fmt_run(r1, color=T["accent2"] if lvl == 1 and T["h1"] != "band" else None)
                if T["h1"] == "band" and lvl == 1:
                    fmt_run(r1, color="F4B58F")
                p.add_run(rest)
            if lvl == 1:
                if T["h1"] == "bar":
                    pborder(p, "left", 36, T["accent2"], 10)
                    p.paragraph_format.left_indent = Cm(0.35)
                elif T["h1"] == "band":
                    pshade(p, T["accent"]); p.paragraph_format.left_indent = Cm(0.0)
                    for r in p.runs:
                        if r.font.color.rgb is None: r.font.color.rgb = RGBColor(255, 255, 255)
                    pborder(p, "left", 48, T["accent2"], 4); pborder(p, "top", 6, T["accent"], 6); pborder(p, "bottom", 6, T["accent"], 6)
                    p.paragraph_format.left_indent = Cm(0.2)
                else:
                    pborder(p, "bottom", 12, T["accent"], 6)
            if lvl == 2 and T["h1"] == "rule":
                pborder(p, "bottom", 4, T["rule"], 3)
        if sn == "Caption":
            runs = p.runs
            last = len(runs) - 1
            for i, r in enumerate(runs):
                if i < last:  # "Tabulka N" label
                    fmt_run(r, bold=True, color=T["accent2"] if T["h1"] != "rule" else T["accent"])
            if p.alignment == WD_ALIGN_PARAGRAPH.CENTER:
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        if sn == "Table of Figures":
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT

# ------------------------------------------------------------------ tables
def has_picture(t): return bool(t._tbl.xpath(".//w:drawing"))

def tables(doc, T):
    for t in doc.tables:
        if has_picture(t):
            tbl_borders(t); continue
        if len(t.columns) == 2 and t.rows[0].cells[0].text.strip() in ("Údaj", "Položka", "") and False:
            pass
        kind = T["table"]; n = len(t.rows)
        cell_margins(t, 55, 55, 85, 85)
        if kind == "booktabs":
            tbl_borders(t, top=(12, T["accent"]), bottom=(12, T["accent"]), insideH=(4, T["rule"]))
        elif kind == "zebra":
            tbl_borders(t, bottom=(8, T["accent"]))
        else:  # ruled: light grid, burgundy head
            tbl_borders(t, top=(8, T["accent"]), bottom=(8, T["accent"]), insideH=(4, T["rule"]), insideV=(4, T["rule"]))
        for ri, row in enumerate(t.rows):
            for c in row.cells:
                for s in c._tc.get_or_add_tcPr().findall(qn("w:shd")): s.getparent().remove(s)
                if ri == 0:
                    if kind == "booktabs":
                        cell_borders(c, bottom=(6, T["accent"]))
                        for p in c.paragraphs:
                            for r in p.runs: fmt_run(r, bold=True, color=T["accent"], caps=True, spacing=6)
                    elif kind == "zebra":
                        cell_shade(c, T["accent"])
                        for p in c.paragraphs:
                            for r in p.runs: fmt_run(r, bold=True, color="FFFFFF")
                    else:
                        cell_shade(c, T["accent"])
                        for p in c.paragraphs:
                            for r in p.runs: fmt_run(r, bold=True, color="FFFFFF", font=T["head"])
                else:
                    if kind == "zebra" and ri % 2 == 0: cell_shade(c, T["tint"])
                    if kind == "ruled" and c is row.cells[0]:
                        cell_shade(c, T["tint"])
                        for p in c.paragraphs:
                            for r in p.runs: fmt_run(r, bold=True)
                    if kind == "booktabs" and c is row.cells[0]:
                        for p in c.paragraphs:
                            for r in p.runs:
                                if r.bold is None: fmt_run(r, color=T["accent"])

# ------------------------------------------------------------------ title page and identification
def kv_table(doc, anchor, pairs, T, label_color, widths=(3.4, 13.2)):
    t = doc.add_table(rows=len(pairs), cols=2)
    anchor.addprevious(t._tbl)
    tbl_borders(t, insideH=(4, T["rule"]), top=(4, T["rule"]), bottom=(4, T["rule"]))
    cell_margins(t, 70, 70, 60, 60)
    t.autofit = False
    for ci, w in enumerate(widths): t.columns[ci].width = Cm(w)
    for i, (k, v) in enumerate(pairs):
        for ci, w in enumerate(widths):
            t.cell(i, ci).width = Cm(w)
        a, b = t.cell(i, 0).paragraphs[0], t.cell(i, 1).paragraphs[0]
        a.paragraph_format.space_after = b.paragraph_format.space_after = Pt(0)
        fmt_run(a.add_run(k.upper()), size=T["size"] - 2, bold=True, color=label_color, spacing=10)
        add_text(b, v, T)
    return t

def add_text(p, text, T, **kw):
    # keep yellow highlight markers [OVĚŘIT...]
    from docx.enum.text import WD_COLOR_INDEX
    for part in re.split(r"(\[(?:OVĚŘIT|DOPLNIT)[^\]]*\])", text):
        if not part: continue
        r = p.add_run(part); fmt_run(r, **kw)
        if part.startswith("["): r.font.highlight_color = WD_COLOR_INDEX.YELLOW

def title_page(doc, T):
    ps = doc.paragraphs
    kicker, subject = ps[2].text, ps[3].text
    global KIND_LABEL
    kl = kicker.lower()
    KIND_LABEL = 'KRAJINNÝ RÁZ' if 'krajin' in kl else ('BIOLOGICKÉ POSOUZENÍ' if 'biolog' in kl else kicker.upper()[:40])
    # the title page ends at the first page break; the paragraph before it is the draft-status line, the ones between the
    # subject and the status are the title lines and the date (their number depends on case.yaml `title_lines`)
    pb_i = next(i for i, p in enumerate(ps) if p._p.xpath('.//w:br[@w:type="page"]'))
    status = ps[pb_i - 1].text
    lines = [ps[i].text for i in range(4, pb_i - 1) if ps[i].text.strip()]
    pb = ps[pb_i]  # page-break paragraph stays
    anchor = pb._p
    for p in ps[:pb_i]: remove(p)
    kind = T["title"]
    W = 16.2
    def P(text="", **fmt):
        par = new_par_before(anchor)
        if text: add_text(par, text, T, **fmt)
        return par
    if kind == "left":
        P(after := "") ; P()
        for _ in range(4): P()
        k = P(kicker, size=9, bold=True, color=T["accent2"], spacing=40, font=T["body"])
        t = P(subject, size=34, bold=False, color=T["accent"], font=T["head"])
        t.paragraph_format.space_before = Pt(10); t.paragraph_format.space_after = Pt(14); t.paragraph_format.line_spacing = 1.0
        t.paragraph_format.left_indent = Cm(0.5); pborder(t, "left", 48, T["accent2"], 14)
        if lines:
            s = P(lines[0], size=12, italic=True, color=T["muted"], font=T["head"]); s.paragraph_format.left_indent = Cm(0.5)
        for _ in range(7): P()
        pairs = []
        for ln in lines[1:]:
            if ":" in ln: k_, v_ = ln.split(":", 1); pairs.append((k_.strip(), v_.strip()))
            else: pairs.append(("Datum", ln))
        kv_table(doc, anchor, pairs, T, T["accent2"], (3.2, 13.0))
        P(); P()
        P(status, size=9, italic=True, color=T["muted"])
    elif kind == "block":
        t = doc.add_table(rows=1, cols=1); anchor.addprevious(t._tbl); tbl_borders(t); t.autofit = False
        c = t.cell(0, 0); c.width = Cm(W); t.columns[0].width = Cm(W); cell_shade(c, T["accent"])
        cell_borders(c, left=(72, T["accent2"]))
        trPr = t.rows[0]._tr.get_or_add_trPr(); h = OxmlElement("w:trHeight"); h.set(qn("w:val"), str(int(8.2 * 567))); h.set(qn("w:hRule"), "atLeast"); trPr.append(h)
        tcPr = c._tc.get_or_add_tcPr(); va = OxmlElement("w:vAlign"); va.set(qn("w:val"), "bottom"); tcPr.append(va)
        mar = OxmlElement("w:tcMar")
        for k_, v_ in (("top", 400), ("left", 480), ("bottom", 420), ("right", 400)):
            e = OxmlElement("w:" + k_); e.set(qn("w:w"), str(v_)); e.set(qn("w:type"), "dxa"); mar.append(e)
        tcPr.append(mar)
        p0 = c.paragraphs[0]; p0.paragraph_format.space_after = Pt(10)
        fmt_run(p0.add_run(kicker), size=8.5, bold=True, color="F4B58F", spacing=40)
        p1 = c.add_paragraph(); p1.paragraph_format.space_after = Pt(8); p1.paragraph_format.line_spacing = 1.0
        fmt_run(p1.add_run(subject), size=27, bold=True, color="FFFFFF")
        if lines:
            p2 = c.add_paragraph(); p2.paragraph_format.space_after = Pt(0)
            fmt_run(p2.add_run(lines[0]), size=10.5, color="D5DBDF")
        P(); P()
        pairs = []
        for ln in lines[1:]:
            if ":" in ln: k_, v_ = ln.split(":", 1); pairs.append((k_.strip(), v_.strip()))
            else: pairs.append(("Datum", ln))
        kv_table(doc, anchor, pairs, T, T["accent2"], (3.2, 13.0))
        for _ in range(3): P()
        sp = P(status, size=8.5, color=T["ink"]); pborder(sp, "left", 24, T["accent2"], 8)
    else:  # spine
        t = doc.add_table(rows=1, cols=2); anchor.addprevious(t._tbl); tbl_borders(t); t.autofit = False
        c0, c1 = t.cell(0, 0), t.cell(0, 1)
        c0.width, c1.width = Cm(3.0), Cm(13.2); t.columns[0].width, t.columns[1].width = Cm(3.0), Cm(13.2)
        cell_shade(c0, T["accent"])
        trPr = t.rows[0]._tr.get_or_add_trPr(); h = OxmlElement("w:trHeight"); h.set(qn("w:val"), str(int(23.3 * 567))); h.set(qn("w:hRule"), "exact"); trPr.append(h)
        tcPr = c0._tc.get_or_add_tcPr(); td = OxmlElement("w:textDirection"); td.set(qn("w:val"), "btLr"); tcPr.append(td)
        va = OxmlElement("w:vAlign"); va.set(qn("w:val"), "center"); tcPr.append(va)
        pp = c0.paragraphs[0]; pp.alignment = WD_ALIGN_PARAGRAPH.LEFT
        fmt_run(pp.add_run(kicker), size=11, bold=True, color="FFFFFF", spacing=60)
        mar = OxmlElement("w:tcMar")
        for k_, v_ in (("left", 500), ("right", 200), ("top", 200), ("bottom", 200)):
            e = OxmlElement("w:" + k_); e.set(qn("w:w"), str(v_)); e.set(qn("w:type"), "dxa"); mar.append(e)
        c1._tc.get_or_add_tcPr().append(mar)
        va = OxmlElement("w:vAlign"); va.set(qn("w:val"), "center"); c1._tc.get_or_add_tcPr().append(va)
        q = c1.paragraphs[0]; q.paragraph_format.space_after = Pt(6)
        fmt_run(q.add_run(subject), size=29, bold=True, color=T["accent"], font=T["head"]); q.paragraph_format.line_spacing = 1.0
        r_ = c1.add_paragraph(); pborder(r_, "top", 18, T["accent"], 1); r_.paragraph_format.space_after = Pt(8)
        fmt_run(r_.add_run(lines[0] if lines else ""), size=11, italic=True, color=T["muted"], font=T["head"])
        for ln in lines[1:]:
            q = c1.add_paragraph(); q.paragraph_format.space_after = Pt(3)
            if ":" in ln:
                k_, v_ = ln.split(":", 1)
                fmt_run(q.add_run(k_.strip() + "  "), size=8, bold=True, color=T["accent"], caps=True, spacing=10)
                add_text(q, v_.strip(), T, size=9)
            else:
                fmt_run(q.add_run(ln), size=9, color=T["muted"])
        c1.add_paragraph()
        q = c1.add_paragraph(); add_text(q, status, T, size=8.5, italic=True, color=T["muted"])

def ident_page(doc, T):
    ps = doc.paragraphs
    idx = next(i for i, p in enumerate(ps) if p.style.name == "Heading 1" and p.text.strip() == "Identifikační údaje")
    j = idx + 1
    pairs = []
    while j < len(ps) and not ps[j]._p.xpath('.//w:br[@w:type="page"]'):
        p = ps[j]
        if p.text.strip():
            m = re.match(r"^([^:]{2,30}):\s*(.*)$", p.text, re.S)
            pairs.append((m.group(1), m.group(2)) if m else ("", p.text))
        j += 1
    anchor = ps[j]._p
    for p in ps[idx + 1:j]: remove(p)
    key = [k for k, v in THEMES.items() if v is T][0]
    kv_table(doc, anchor, pairs, T, T["accent2"] if key != "mapa" else T["accent"], (3.2, 13.0))

# ------------------------------------------------------------------ header/footer
def header_footer(doc, T):
    sec = doc.sections[0]
    key = [k for k, v in THEMES.items() if v is T][0]
    short = sec.header.paragraphs[0].text
    hp, fp = sec.header.paragraphs[0], sec.footer.paragraphs[0]
    for nm in ("Header", "Footer"):
        tabs = doc.styles[nm].element.pPr.find(qn("w:tabs")) if doc.styles[nm].element.pPr is not None else None
        if tabs is not None: tabs.getparent().remove(tabs)
    for p in (hp, fp): clear_par(p); p.paragraph_format.tab_stops.add_tab_stop(Cm(16.2), WD_TAB_ALIGNMENT.RIGHT)
    for p in (hp, fp): p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    if key == "herbar":
        fmt_run(hp.add_run(short.upper()), size=7.5, color=T["muted"], spacing=20)
        hp.add_run("\t"); fmt_run(hp.add_run(KIND_LABEL), size=7.5, color=T["accent2"], bold=True, spacing=20)
        fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        fmt_run(fp.add_run("\u2014  "), size=9, color=T["accent2"]); fld(fp, "PAGE", "2", size=9, color=T["accent"], font=T["head"]); fmt_run(fp.add_run("  \u2014"), size=9, color=T["accent2"])
    elif key == "zapisnik":
        fmt_run(hp.add_run(short), size=8, color=T["muted"]); pborder(hp, "bottom", 12, T["accent2"], 4)
        fmt_run(fp.add_run(short), size=7.5, color=T["muted"]); fp.add_run("\t")
        fmt_run(fp.add_run("STRANA "), size=7.5, color=T["muted"], spacing=10); fld(fp, "PAGE", "2", size=9, bold=True, color=T["accent2"])
        fmt_run(fp.add_run(" / "), size=7.5, color=T["muted"]); fld(fp, "NUMPAGES", "40", size=7.5, color=T["muted"])
    else:
        hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        fmt_run(hp.add_run(short), size=8, italic=True, color=T["muted"], font=T["head"])
        pborder(fp, "top", 6, T["accent"], 6)
        fld(fp, "PAGE", "2", size=13, bold=True, color=T["accent"], font=T["head"]); fp.add_run("\t")
        fmt_run(fp.add_run(KIND_LABEL), size=7, color=T["muted"], spacing=20)

def fix_toc_pages(out, doc_path):
    """Re-read page numbers from a rendered PDF and patch the cached TOC / list results."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import build_docx as B
    d = Document(str(doc_path)); pdf = B.to_pdf(Path(doc_path))
    ents = [p for p in d.paragraphs if p.style.name in ("TOC 1", "TOC 2", "TOC 3", "Table of Figures") and "\t" in p.text]
    titles = [p.text.split("\t")[0] for p in ents]
    caps = [t for t in titles if re.match(r"(Obrázek|Tabulka) \d+", t)]       # captions are located by their beginning (the rendered line may carry the source after it)
    pages = B.read_pages(pdf, {"headings": [("x", t) for t in titles if t not in caps], "captions": caps})
    for p, t in zip(ents, titles):
        if t in pages:
            for r in reversed(p.runs):
                if r.text.startswith("\t"): r.text = "\t" + str(pages[t]); break
    d.save(str(doc_path)); B.to_pdf(Path(doc_path))

def apply(src, dst, key):
    """Restyle `src` into `dst`; page numbers in the lists are NOT refreshed here (see fix_toc_pages)."""
    T = THEMES[key]
    doc = Document(src)
    styles(doc, T); headings_and_body(doc, T); tables(doc, T)
    title_page(doc, T); ident_page(doc, T); header_footer(doc, T)
    doc.save(dst)

def main(src, dst, key):
    apply(src, dst, key); fix_toc_pages(dst, dst)

if __name__ == "__main__":
    main(*sys.argv[1:4])
