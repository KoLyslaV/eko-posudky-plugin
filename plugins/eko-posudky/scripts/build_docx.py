#!/usr/bin/env python3
"""Synthesis step, part 2: assemble the DOCX from chapter files, facts and figures.

Chapter files (content/*.md) use a small Markdown subset:
  # / ## / ###          headings (numbers are part of the text, as in the Fusion export)
  Tabulka: caption {#id}   caption for the pipe table that follows
  Obrázek: key [| caption] figure from work/figures.json
  {{f.path|filter}}, {{s.name}}   values from facts.json / snippets.json (cz, km, join, len, bullets)
  {tab:id}, {fig:key}  cross references, numbered by order of appearance
  **bold**, *italic*, [OVĚŘIT: ...] (yellow highlight = point the biologist must confirm)

Two passes: pass 1 renders without page numbers, LibreOffice exports a PDF, page
numbers of headings and captions are read back, pass 2 writes the table of
contents and the lists of figures and tables with those numbers cached in real
Word fields (Word can still update them).

Usage: build_docx.py <case_dir>
"""
import datetime
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))   # -I drops the script dir from sys.path
import contradictions  # noqa: E402
import overeni  # noqa: E402
import versions  # noqa: E402
from docx import Document
from docx.enum.section import WD_ORIENT  # noqa: F401
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_COLOR_INDEX, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from PIL import Image

ACCENT = "2B7A9B"
FONT = "Calibri"  # renders as Carlito where Calibri is missing
NBSP = "\u00a0"

ABBR = [
    ("AOPK ČR", "Agentura ochrany přírody a krajiny ČR"), ("ČGS", "Česká geologická služba"),
    ("ČHMÚ", "Český hydrometeorologický ústav"), ("ČÚZK", "Český úřad zeměměřický a katastrální"),
    ("DMP 1G", "digitální model povrchu 1. generace"), ("DMR 5G", "digitální model reliéfu 5. generace"),
    ("EO", "ekvivalentní obyvatel"), ("EVL", "evropsky významná lokalita (Natura 2000)"),
    ("JESO", "Jeskyně – evidence AOPK ČR"), ("KO, SO, O", "kriticky ohrožený, silně ohrožený, ohrožený druh (kategorie podle vyhl. č. 395/1992 Sb., zrušené od 1. 1. 2027)"),
    ("KÚ SK", "Krajský úřad Středočeského kraje"), ("NDOP", "Nálezová databáze ochrany přírody (AOPK ČR)"),
    ("OOP", "orgán ochrany přírody"), ("ÚSES", "územní systém ekologické stability"),
    ("VKP", "významný krajinný prvek"), ("ZABAGED", "Základní báze geografických dat ČR (ČÚZK)"),
    ("ZCHD", "zvláště chráněný druh"), ("ZOPK", "zákon č. 114/1992 Sb., o ochraně přírody a krajiny"),
    ("ZPF", "zemědělský půdní fond"), ("ČOV", "čistírna odpadních vod"),
    ("ČESON", "Česká společnost pro ochranu netopýrů"), ("GBIF", "Global Biodiversity Information Facility (celosvětová databáze nálezů druhů)"),
    ("ISOP", "Informační systém ochrany přírody (AOPK ČR)"), ("MŽP", "Ministerstvo životního prostředí"),
    ("PD", "projektová dokumentace"), ("RÚIAN", "Registr územní identifikace, adres a nemovitostí"),
]


def joincap(caption, source):
    """'Caption text; source' without '.;' when the caption ends with a full stop."""
    c = caption.rstrip(" .")
    return f"{c}; {source}" if source else caption


# ------------------------------------------------------------------ template values
def cz(v):
    if isinstance(v, float):
        return f"{v:.2f}".rstrip("0").rstrip(".").replace(".", ",") if abs(v) < 1000 else f"{v:,.0f}".replace(",", NBSP)
    if isinstance(v, int):
        return f"{v:,}".replace(",", NBSP)
    return str(v)


def lookup(path, facts, snips):
    root, *keys = path.split(".")
    cur = facts if root == "f" else snips
    for k in keys:
        cur = cur[int(k)] if isinstance(cur, list) else cur[k]
    return cur


def render_template(text, facts, snips):
    def repl(m):
        path, *flt = [x.strip() for x in m.group(1).split("|")]
        v = lookup(path, facts, snips)
        for f in flt:
            if f == "cz":
                v = cz(v)
            elif f == "km":
                v = (f"{v / 1000:.1f}".replace(".", ",") + f"{NBSP}km") if v >= 1000 else f"{v}{NBSP}m"
            elif f == "join":
                v = ", ".join(v)
            elif f == "len":
                if isinstance(v, dict):
                    raise SystemExit(f"template {{{{{m.group(1)}}}}}: `len` of a mapping counts its keys ({len(v)}), not the items - "
                                     f"use the counter inside it (e.g. {path}.n) or a list")
                v = len(v)
            elif f == "bullets":
                v = "\n".join("- " + x for x in v)
        return str(v)
    return re.sub(r"\{\{(.+?)\}\}", repl, text)


# ------------------------------------------------------------------ parsing
def parse_blocks(text):
    blocks, lines, i = [], text.split("\n"), 0
    cap = None
    while i < len(lines):
        ln = lines[i].rstrip()
        if not ln.strip():
            i += 1
        elif ln.startswith("#"):
            lvl = len(ln) - len(ln.lstrip("#"))
            blocks.append(("h", lvl, ln[lvl:].strip()))
            i += 1
        elif ln.startswith("Tabulka:"):
            m = re.match(r"Tabulka:\s*(.*?)(?:\s*\{#([\w-]+)\})?$", ln)
            cap = (m.group(1), m.group(2))
            i += 1
        elif ln.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r"-+", c) for c in cells):
                    rows.append(cells)
                i += 1
            blocks.append(("t", cap, rows))
            cap = None
        elif ln.startswith("Fotky:"):
            blocks.append(("g", [k.strip() for k in ln.split(":", 1)[1].split(",") if k.strip()]))
            i += 1
        elif ln.startswith("Obrázek:"):
            body = ln.split(":", 1)[1].strip()
            key, _, c = body.partition("|")
            blocks.append(("f", key.strip(), c.strip() or None))
            i += 1
        elif ln.startswith("- "):
            items = []
            while i < len(lines) and lines[i].startswith("- "):
                items.append(lines[i][2:].strip())
                i += 1
            blocks.append(("ul", items))
        else:
            blocks.append(("p", ln.strip()))
            i += 1
    return blocks


# ------------------------------------------------------------------ docx helpers
TOK = re.compile(r"(\*\*.+?\*\*|\*[^*\s][^*]*?\*|\[(?:OVĚŘIT|DOPLNIT)[^\]]*\])")


def add_runs(par, text, size=None, bold=False, color=None):
    for part in TOK.split(text):
        if not part:
            continue
        b, it, hl = bold, False, False
        if part.startswith("**"):
            part, b = part[2:-2], True
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            part, it = part[1:-1], True
        elif part.startswith("["):
            hl = True
        r = par.add_run(part)
        r.bold, r.italic = b, it
        if size:
            r.font.size = Pt(size)
        if color:
            r.font.color.rgb = RGBColor.from_string(color)
        if hl:
            r.font.highlight_color = WD_COLOR_INDEX.YELLOW
    return par


def shade(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr()
    s = OxmlElement("w:shd")
    s.set(qn("w:val"), "clear")
    s.set(qn("w:color"), "auto")
    s.set(qn("w:fill"), fill)
    tcPr.append(s)


def set_borders(table, color="BFBFBF"):
    tblPr = table._tbl.tblPr
    b = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        e = OxmlElement(f"w:{edge}")
        e.set(qn("w:val"), "single")
        e.set(qn("w:sz"), "4")
        e.set(qn("w:color"), color)
        b.append(e)
    tblPr.append(b)


def fld_runs(par, instr, cached="", rpr=None):
    def mk(kind):
        r = par.add_run()
        c = OxmlElement("w:fldChar")
        c.set(qn("w:fldCharType"), kind)
        r._r.append(c)
        return r
    mk("begin")
    r = par.add_run()
    it = OxmlElement("w:instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = f" {instr} "
    r._r.append(it)
    mk("separate")
    par.add_run(cached)
    mk("end")


def ensure_style(doc, name, base="Normal"):
    try:
        return doc.styles[name]
    except KeyError:
        st = doc.styles.add_style(name, 1)
        st.base_style = doc.styles[base]
        return st


def process_note(case, facts, cfg) -> str:
    """The note about how the draft came about. It names only the sources this case really has: NDOP only with an NDOP export,
    GBIF only with GBIF records (a fixed wording once claimed NDOP in documents built without it). `process_note:` under `document:` in case.yaml replaces it."""
    if str(cfg.get("process_note") or "").strip():
        return str(cfg["process_note"]).strip()
    occ_source = (facts.get("occurrence") or {}).get("source")
    parts = []
    if (case / "inputs" / "geodata" / "data.json").exists():
        parts.append("sběr geodat")
    if occ_source == "ndop":
        parts.append("export z NDOP")
    elif occ_source == "gbif":
        parts.append("záznamy z GBIF")
    if (case / "work" / "proximity.json").exists():
        parts.append("měření vzdáleností")
    if (case / "inputs" / "kultura" / "viditelnost.json").exists():
        parts.append("analýza viditelnosti")
    what = f" ({', '.join(parts)})" if parts else ""
    return f"{versions.PROCESS_NOTE_START} automatizovaný postup{what}; odborné závěry a opatření odpovídají zpracovateli po revizi."


def setup_styles(doc):
    sec = doc.sections[0]
    sec.page_height, sec.page_width = Cm(29.7), Cm(21.0)
    sec.left_margin = sec.right_margin = Cm(2.4)
    sec.top_margin, sec.bottom_margin = Cm(2.3), Cm(2.0)
    n = doc.styles["Normal"]
    n.font.name, n.font.size = FONT, Pt(10)
    n.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    n.paragraph_format.space_after = Pt(6)
    n.paragraph_format.line_spacing = 1.15
    sizes = {1: 15, 2: 12.5, 3: 11, 4: 10.5, 5: 10}
    for lvl, size in sizes.items():
        h = doc.styles[f"Heading {lvl}"]
        h.font.name, h.font.size, h.font.bold, h.font.italic = FONT, Pt(size), True, False
        h.font.color.rgb = RGBColor.from_string(ACCENT)
        h.element.rPr.rFonts.set(qn("w:ascii"), FONT)
        h.element.rPr.rFonts.set(qn("w:hAnsi"), FONT)
        h.paragraph_format.space_before = Pt(14 if lvl == 1 else 10)
        h.paragraph_format.space_after = Pt(5)
        h.paragraph_format.keep_with_next = True
    cap = ensure_style(doc, "Caption")
    cap.font.size, cap.font.italic, cap.font.bold = Pt(9), True, False
    cap.font.color.rgb = RGBColor.from_string("1F5F7A")
    cap.paragraph_format.space_after = Pt(8)
    for i in (1, 2, 3):
        st = ensure_style(doc, f"TOC {i}")
        st.paragraph_format.left_indent = Cm(0.5 * (i - 1))
        st.paragraph_format.space_after = Pt(1.5)
        st.font.size = Pt(10)
        st.paragraph_format.tab_stops.add_tab_stop(Cm(16.2), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
    tf = ensure_style(doc, "Table of Figures")
    tf.paragraph_format.space_after = Pt(1.5)
    tf.paragraph_format.tab_stops.add_tab_stop(Cm(16.2), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
    lb = doc.styles["List Bullet"]
    lb.font.name = FONT


def add_header_footer(doc, short_title):
    sec = doc.sections[0]
    sec.different_first_page_header_footer = True
    hp = sec.header.paragraphs[0]
    add_runs(hp, short_title, size=8, color="808080")
    fp = sec.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r = fp.add_run("Strana ")
    r.font.size = Pt(8)
    fld_runs(fp, "PAGE", "1")
    for r in fp.runs:
        r.font.size, r.font.color.rgb = Pt(8), RGBColor.from_string("808080")


def shrunk(path, case, max_px=1600, max_bytes=350_000):
    """Large images are recompressed into work/_img (the original is untouched): a 12 MB DOCX of full-size photographs and map
    screenshots cannot be e-mailed to the authorised person. Longer side > max_px or file > max_bytes: resize to max_px; photographs
    become JPEG (quality 82), PNG pictures with flat colours (maps, drawings) are reduced to 256 colours."""
    path = Path(path)
    try:
        im = Image.open(path)
        if max(im.size) <= max_px and path.stat().st_size <= max_bytes:
            return str(path)
        is_png = path.suffix.lower() == ".png"
        out = case / "work" / "_img" / (path.stem + ("_s.png" if is_png else "_s.jpg"))
        if not out.exists() or out.stat().st_mtime < path.stat().st_mtime:
            out.parent.mkdir(parents=True, exist_ok=True)
            if max(im.size) > max_px:
                im.thumbnail((max_px, max_px), Image.LANCZOS)
            if is_png:
                (im.convert("RGBA").quantize(256, method=Image.FASTOCTREE) if "A" in im.mode else im.convert("RGB").quantize(256)).save(out, optimize=True)
            else:
                im.convert("RGB").save(out, quality=82, optimize=True)
        return str(out) if out.stat().st_size < path.stat().st_size else str(path)
    except Exception:
        return str(path)


def page_break(doc):
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def add_toc_block(doc, instr, entries, style):
    """Real Word field whose cached result is the given (level, text, page) entries."""
    entries = entries or [(1, "(po otevření ve Wordu aktualizujte pole – F9)", "")]
    for i, (lvl, text, page) in enumerate(entries):
        par = doc.add_paragraph(style=style.format(lvl=lvl))
        if i == 0:
            for kind in ("begin",):
                r = par.add_run()
                c = OxmlElement("w:fldChar")
                c.set(qn("w:fldCharType"), kind)
                r._r.append(c)
            r = par.add_run()
            it = OxmlElement("w:instrText")
            it.set(qn("xml:space"), "preserve")
            it.text = f" {instr} "
            r._r.append(it)
            r = par.add_run()
            c = OxmlElement("w:fldChar")
            c.set(qn("w:fldCharType"), "separate")
            r._r.append(c)
        par.add_run(text)
        par.add_run("\t" + str(page))
        if i == len(entries) - 1:
            r = par.add_run()
            c = OxmlElement("w:fldChar")
            c.set(qn("w:fldCharType"), "end")
            r._r.append(c)


# ------------------------------------------------------------------ main build
def build(case: Path, pages: dict | None = None, doc_id: str | None = None, variant: str = "marked"):
    cfg = yaml.safe_load((case / "case.yaml").read_text(encoding="utf-8"))
    # one case can hold several documents (case.yaml: documents.<id>); they share facts, tables and figures
    dcfg = {**cfg.get("document", {}), **(cfg.get("documents", {}).get(doc_id, {}) if doc_id else {})}
    content_dir = case / "content" / doc_id if doc_id else case / "content"
    out_name = versions.variant_name(doc_id, variant)
    facts = json.loads((case / "work" / "facts.json").read_text(encoding="utf-8"))
    snips = json.loads((case / "work" / "snippets.json").read_text(encoding="utf-8"))
    figs = json.loads((case / "work" / "figures.json").read_text(encoding="utf-8"))
    pages = pages or {}
    raw = "\n\n".join(render_template(p.read_text(encoding="utf-8"), facts, snips)
                      for p in sorted(content_dir.glob("*.md")))
    defects = versions.problems_in_source(raw)
    if defects:
        raise SystemExit("chapter markup [[ marked ==> plain ]]: " + "; ".join(dict.fromkeys(defects)))
    n_over, n_cells = versions.count_overrides(raw), versions.count_cell_marks(raw)
    abbr_source = versions.apply_variant(raw, "marked")      # the default abbreviation list comes from the fullest text, so all three versions list the same
    raw = versions.apply_variant(raw, variant)      # marked: as written; clean: no contradiction marks; plain: no marks at all
    n_need = [0]
    blocks = parse_blocks(raw)

    # numbering by order of appearance
    fig_no, tab_no = {}, {}
    for b in blocks:
        if b[0] == "f" and b[1] not in fig_no:
            fig_no[b[1]] = len(fig_no) + 1
        if b[0] == "g":
            for k in b[1]:
                fig_no.setdefault(k, len(fig_no) + 1)
        if b[0] == "t" and b[1]:
            tab_no[b[1][1] or f"anon{len(tab_no)}"] = len(tab_no) + 1

    def refs(t):
        def one(kind, table):
            def f(m):
                if m.group(1) not in table:
                    raise SystemExit(f"unknown {kind} key '{m.group(1)}' in the text (figures: {sorted(figs)[:12]}...; tables: {sorted(tab_no)}); "
                                     f"figure keys are listed in work/figures.json, a table key is the {{#id}} of its 'Tabulka:' caption; "
                                     f"a {{fig:key}} also needs the figure placed in the text with a line 'Obrázek: key'")
                return str(table[m.group(1)])
            return f
        t = re.sub(r"\{fig:([\w-]+)\}", one("figure", fig_no), t)
        return re.sub(r"\{tab:([\w-]+)\}", one("table", tab_no), t)

    doc = Document()
    setup_styles(doc)
    z, ident = cfg.get("zamer", {}), cfg.get("zpracovatel") or {}
    teren = cfg.get("teren") or {}

    def need(val, what):
        """Identification data the biologist did not supply print as a highlighted [OVĚŘIT], never as a blank."""
        if str(val or "").strip():
            return val
        n_need[0] += 1
        return versions.MISSING if variant == "plain" else f"[OVĚŘIT: doplnit {what}]"
    add_header_footer(doc, dcfg["short"])

    # ---- title page
    def para(text="", size=10, bold=False, color=None, after=6, align=None):
        p = doc.add_paragraph()
        add_runs(p, text, size=size, bold=bold, color=color)
        p.paragraph_format.space_after = Pt(after)
        if align is not None:
            p.alignment = align
        return p
    para("", after=40)
    rule = para("", after=2)
    pPr = rule._p.get_or_add_pPr()
    bd = OxmlElement("w:pBdr")
    top = OxmlElement("w:top")
    for k, v in (("val", "single"), ("sz", "24"), ("color", ACCENT), ("space", "1")):
        top.set(qn(f"w:{k}"), v)
    bd.append(top)
    pPr.append(bd)
    para(dcfg["kind"].upper(), size=9, color=ACCENT, after=10)
    para(dcfg["subject"], size=26, bold=True, after=14)
    for line in dcfg.get("title_lines") or [f'Objednatel: {need(z.get("objednatel"), "objednatele")}', f'Investor: {need(z.get("investor"), "investora")}']:
        para(versions.apply_variant(str(line), variant), size=9, after=2)      # the plain version carries no marks on the title page either
    mesice = ["leden", "únor", "březen", "duben", "květen", "červen", "červenec", "srpen", "září", "říjen", "listopad", "prosinec"]
    today = datetime.date.today()
    para(dcfg.get("date") or f"{mesice[today.month - 1]} {today.year}", size=9, after=2)
    para("", after=30)
    status = para(dcfg.get("status") or versions.DRAFT_STATUS, size=9, after=2)
    for r in status.runs:
        if variant != "plain":      # the draft notice stays in every version; only the highlight (a mark for the biologist) goes
            r.font.highlight_color = WD_COLOR_INDEX.YELLOW
    page_break(doc)

    # ---- identification
    doc.add_heading("Identifikační údaje", 1).paragraph_format.page_break_before = False
    for label, val in (dcfg.get("ident") or (("Objednatel", need(z.get("objednatel"), "objednatele")), ("Projektant", need(z.get("projektant"), "projektanta")), ("Investor", need(z.get("investor"), "investora")),
                       ("Zpracovatel", ", ".join(x for x in (str(ident.get("jmeno") or "").strip(), str(ident.get("adresa") or "").strip(),
                                                              f'IČO {str(ident.get("ico")).strip()}' if str(ident.get("ico") or "").strip() else "") if x)
                        or need("", "zpracovatele")))):      # empty profile fields are left out (no ", , IČO"); with all three empty the row is a mark
        p = para("", after=2)
        add_runs(p, f"**{label}:** {versions.apply_variant(str(val), variant)}")
    para("", after=4)
    if not dcfg.get("ident"):      # a custom `ident:` list in case.yaml is printed as written (it may hold its own "Autorizace" row, or none)
        p = para("", after=6)
        autor = str(ident.get("autorizace") or "").strip().rstrip(".")
        add_runs(p, f'**Autorizace:** {autor or need("", "autorizaci (číslo a obor)")}' + ("." if autor else ""))
    page_break(doc)

    # ---- contents
    doc.add_heading("Obsah", 1)
    toc_entries = [(lvl, txt, pages.get(txt, 0)) for kind, lvl, txt in
                   ((b[0], b[1], b[2]) for b in blocks if b[0] == "h") if lvl <= 3]
    front = [(1, "Seznam zkratek", pages.get("Seznam zkratek", 0)), (1, "Údaje o zpracovateli", pages.get("Údaje o zpracovateli", 0))]
    tail = [(1, "Seznam obrázků", pages.get("Seznam obrázků", 0)), (1, "Seznam tabulek", pages.get("Seznam tabulek", 0))]
    add_toc_block(doc, 'TOC \\o "1-3" \\h \\z \\u', front + toc_entries + tail, "TOC {lvl}")
    page_break(doc)
    doc.add_heading("Seznam zkratek", 1)
    body = " ".join(str(b[2]) if b[0] == "h" else " ".join(map(str, b[1:])) for b in blocks) + " " + abbr_source
    for a, d in (dcfg.get("abbr") or [x for x in ABBR if re.search(r"(?<!\w)" + re.escape(x[0].split(",")[0].strip()) + r"(?!\w)", body)]):     # default list: only abbreviations the text uses
        p = para("", after=1)
        add_runs(p, f"**{a}** – {d}")
    page_break(doc)
    doc.add_heading("Údaje o zpracovateli", 1)
    para("Řešitelský kolektiv:", after=2)
    if str(ident.get("jmeno") or "").strip():
        para(ident["jmeno"], bold=True, after=2)
    for line in dcfg.get("authors") or [f'Terénní šetření a fotodokumentace: {need(teren.get("person"), "jméno")}, {need(teren.get("date"), "datum návštěvy")}']:
        para(versions.apply_variant(str(line), variant), after=2)
    if variant != "plain":      # a note about how the draft came about belongs in the working versions, not in the text handed over
        para(process_note(case, facts, dcfg), size=9, after=2)

    # ---- body
    fig_seen, captions_f, captions_t = set(), [], []
    first_h1 = True
    for b in blocks:
        kind = b[0]
        if kind == "h":
            lvl, text = b[1], refs(b[2])
            h = doc.add_heading(text, lvl)
            if lvl == 1:
                h.paragraph_format.page_break_before = True
        elif kind == "p":
            par = doc.add_paragraph()
            add_runs(par, refs(b[1]))
            par.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        elif kind == "ul":
            for it in b[1]:
                par = doc.add_paragraph(style="List Bullet")
                add_runs(par, refs(it))
                par.paragraph_format.space_after = Pt(3)
                par.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        elif kind == "t":
            cap, rows = b[1], b[2]
            if cap:
                n = tab_no[cap[1] or f"anon{len(captions_t)}"]
                text = f"Tabulka {n}: {refs(cap[0])}"
                cp = doc.add_paragraph(style="Caption")
                cp.paragraph_format.keep_with_next = True
                cp.paragraph_format.space_after = Pt(3)
                cp.add_run("Tabulka ")
                fld_runs(cp, "SEQ Tabulka \\* ARABIC", str(n))
                cp.add_run(f": {refs(cap[0])}")
                captions_t.append(text)
            ncol = max(len(r) for r in rows)
            table = doc.add_table(rows=len(rows), cols=ncol)
            table.alignment = WD_TABLE_ALIGNMENT.CENTER
            set_borders(table)
            fs = 9 if ncol <= 4 else 8
            # column widths follow the text length (long descriptions get room, codes and marks stay narrow)
            wts = [min(max(len(re.sub(r"[*\\[\\]]", "", r[c])) if c < len(r) else 0 for r in rows), 55) for c in range(ncol)]
            wts = [max(w, 10) ** 0.8 for w in wts]
            sec0 = doc.sections[0]
            total_w = (sec0.page_width - sec0.left_margin - sec0.right_margin) / 360000      # the text width of the page (EMU -> cm); a fixed 16.6 cm was wider than the 16.2 cm text block
            table.autofit = False
            widths = None
            for fs_try in ([fs] if fs <= 7 else [fs, 7]):
                fs = fs_try
                # a column is never narrower than its longest word (no mid-word wraps such as "doplňujíc|í")
                char_cm = {9: 0.19, 8: 0.17}.get(fs, 0.15)
                floors = [max((len(w) for r in rows if c < len(r) for w in re.sub(r"[*\[\]]", "", r[c]).split()), default=1) * char_cm + 0.35
                          for c in range(ncol)]
                widths = [total_w * wts[c] / sum(wts) for c in range(ncol)]
                for _ in range(ncol):  # raise the narrow columns to their floor, take the surplus from the wide ones
                    low = [c for c in range(ncol) if widths[c] < floors[c]]
                    if not low:
                        break
                    need = sum(floors[c] - widths[c] for c in low)
                    rest = [c for c in range(ncol) if c not in low and widths[c] > floors[c]]
                    room = sum(widths[c] - floors[c] for c in rest)
                    for c in low:
                        widths[c] = floors[c]
                    for c in rest:
                        widths[c] -= need * (widths[c] - floors[c]) / room if room else 0
                if sum(widths) <= total_w + 0.01:
                    break
            if sum(widths) > total_w + 0.01:      # even 7 pt does not fit the longest words: squeeze to the text width (words may break) and say so
                print(f"[build] warning: table {len(captions_t)} ({ncol} columns) does not fit the text width with whole words; "
                      "split it or shorten its headings and cells")
                widths = [w * total_w / sum(widths) for w in widths]
            widths = [max(w, 1.1) for w in widths]      # no column narrower than 1.1 cm ...
            for _ in range(ncol):                       # ... and the sum still stays within the text width: the surplus comes off the wider columns
                over = sum(widths) - total_w
                wide = [c for c in range(ncol) if widths[c] > 1.1 + 0.01]
                if over <= 0.01 or not wide:
                    break
                room = sum(widths[c] - 1.1 for c in wide)
                for c in wide:
                    widths[c] -= min(over, room) * (widths[c] - 1.1) / room
            for ci in range(ncol):
                wcm = widths[ci]
                table.columns[ci].width = Cm(wcm)
                for ri in range(len(rows)):
                    table.cell(ri, ci).width = Cm(wcm)
            for ri, row in enumerate(rows):
                for ci in range(ncol):
                    cell = table.cell(ri, ci)
                    cell.text = ""
                    par = cell.paragraphs[0]
                    par.paragraph_format.space_after = Pt(1)
                    par.paragraph_format.line_spacing = 1.0
                    add_runs(par, refs(row[ci]) if ci < len(row) else "", size=fs, bold=(ri == 0))
                    if ri == 0:
                        shade(cell, "DCEBF1")
                        par.paragraph_format.keep_with_next = True   # header row stays with the first data row
            for ri, trow in enumerate(table.rows):
                trPr = trow._tr.get_or_add_trPr()
                trPr.append(OxmlElement("w:cantSplit"))              # a row is never split across pages
                if ri == 0 and len(rows) > 1:
                    trPr.append(OxmlElement("w:tblHeader"))          # header repeats on the next page
            sp = doc.add_paragraph()
            sp.paragraph_format.space_after = Pt(4)
        elif kind == "g":
            keys = [k for k in b[1] if k not in fig_seen]
            fig_seen.update(keys)
            for r0 in range(0, len(keys), 2):
                pair = keys[r0:r0 + 2]
                tbl = doc.add_table(rows=1, cols=2)
                tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
                for ci, key in enumerate(pair):
                    f = figs[key]
                    cell = tbl.cell(0, ci)
                    cell.text = ""
                    pp = cell.paragraphs[0]
                    pp.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    w_, h_ = Image.open(case / f["file"]).size
                    pp.add_run().add_picture(shrunk(case / f["file"], case), width=Cm(7.6) if h_ / w_ * 7.6 < 6.5 else Cm(6.5 * w_ / h_))
                    cp = cell.add_paragraph(style="Caption")
                    cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    cp.add_run("Obrázek ")
                    fld_runs(cp, "SEQ Obrázek \\* ARABIC", str(fig_no[key]))
                    cp.add_run(": " + versions.apply_variant(joincap(f["caption"], f["source"]), variant))
                    captions_f.append(f"Obrázek {fig_no[key]}: {versions.apply_variant(f['caption'], variant)}")
            sp = doc.add_paragraph()
            sp.paragraph_format.space_after = Pt(2)
        elif kind == "f":
            key = b[1]
            if key in fig_seen:
                continue
            fig_seen.add(key)
            f = figs[key]
            path = case / f["file"]
            w, h = Image.open(path).size
            width = Cm(15.0)
            if h / w * 15.0 > 17.5:
                width = Cm(17.5 * w / h)
            par = doc.add_paragraph()
            par.alignment = WD_ALIGN_PARAGRAPH.CENTER
            par.paragraph_format.keep_with_next = True
            par.paragraph_format.space_after = Pt(2)
            par.add_run().add_picture(shrunk(path, case), width=width)
            n = fig_no[key]
            ctext = versions.apply_variant(b[2] or f["caption"], variant)
            cp = doc.add_paragraph(style="Caption")
            cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
            cp.add_run("Obrázek ")
            fld_runs(cp, "SEQ Obrázek \\* ARABIC", str(n))
            cp.add_run(": " + versions.apply_variant(joincap(ctext, f["source"]), variant))
            captions_f.append(f"Obrázek {n}: {ctext}")

    # ---- lists of figures and tables
    doc.add_heading("Seznam obrázků", 1).paragraph_format.page_break_before = True
    add_toc_block(doc, 'TOC \\h \\z \\c "Obrázek"', [(1, t, pages.get(t, 0)) for t in captions_f], "Table of Figures")
    doc.add_heading("Seznam tabulek", 1)
    add_toc_block(doc, 'TOC \\h \\z \\c "Tabulka"', [(1, t, pages.get(t, 0)) for t in captions_t], "Table of Figures")

    out = case / "out" / out_name
    out.parent.mkdir(exist_ok=True)
    cp_ = doc.core_properties      # python-docx would leave "python-docx" as the author
    cp_.author = "" if "doplní" in str(ident.get("jmeno", "")) else str(ident.get("jmeno", ""))
    cp_.last_modified_by = cp_.author
    cp_.title = re.sub(r"\[[^\]]*\]", "", str(dcfg.get("subject", ""))).strip()
    cp_.comments = ""
    doc.save(out)
    meta = {"headings": [("front", "Seznam zkratek"), ("front", "Údaje o zpracovateli")] +
            [(lvl, t) for k, lvl, t in ((b[0], b[1], b[2]) for b in blocks if b[0] == "h")] + [("tail", "Seznam obrázků"), ("tail", "Seznam tabulek")],
            "captions": captions_f + captions_t}
    meta["overrides"], meta["need"] = n_over, n_need[0]
    (case / "work").mkdir(exist_ok=True)
    (case / "work" / f"versions-{variant}-{doc_id or 'posudek'}.json").write_text(json.dumps({"overrides": n_over, "missing_cells": n_need[0] + n_cells}), encoding="utf-8")
    return out, meta


def soffice_bin():
    import shutil
    for n in ("soffice", "libreoffice"):
        if shutil.which(n):
            return n
    for p in ("/Applications/LibreOffice.app/Contents/MacOS/soffice", r"C:\Program Files\LibreOffice\program\soffice.exe"):
        if Path(p).exists():
            return p
    return None


def to_pdf(docx: Path) -> Path:
    outdir = docx.parent
    import tempfile  # file:// URI of a profile folder that exists on Windows, macOS and Linux (a fixed /tmp path does not)
    profile = (Path(tempfile.gettempdir()) / f"lo_build_{docx.stem}").as_uri()
    subprocess.run([soffice_bin(), "--headless", f"-env:UserInstallation={profile}", "--convert-to", "pdf",
                    "--outdir", str(outdir), str(docx)], check=True, capture_output=True, timeout=300)
    return docx.with_suffix(".pdf")


def read_pages(pdf: Path, meta) -> dict:
    n = int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True).stdout).group(1))
    texts = [subprocess.run(["pdftotext", "-layout", "-f", str(i), "-l", str(i), str(pdf), "-"], capture_output=True, text=True).stdout
             for i in range(1, n + 1)]
    pages = {}
    wanted = [h[1] if isinstance(h, tuple) else h for h in meta["headings"]] + meta["captions"]
    for w in wanted:
        key = re.sub(r"\s+", " ", w).strip()
        for i, t in enumerate(texts, 1):
            for line in t.splitlines():
                ln = re.sub(r"\s+", " ", line).strip()
                if "....." in ln or "…" in ln:
                    continue
                if ln == key or (len(key) > 45 and ln.startswith(key[:45])) or (w in meta["captions"] and key[:30] in ln):
                    pages.setdefault(w, i)
                    break
            if w in pages:
                break
    return pages


def theme_key(case: Path, doc_id: str | None):
    """`document.theme` of case.yaml (or documents.<id>.theme): herbar (default), zapisnik, mapa or none."""
    import yaml
    cfg = yaml.safe_load((case / "case.yaml").read_text(encoding="utf-8")) or {}
    dcfg = {**cfg.get("document", {}), **(cfg.get("documents", {}).get(doc_id, {}) if doc_id else {})}
    key = str(dcfg.get("theme", "herbar")).lower()
    return None if key in ("none", "plain", "") else key


def build_variant(case: Path, doc_id: str | None, variant: str):
    out, meta = build(case, None, doc_id, variant)         # pass 1: layout without page numbers
    if soffice_bin() is None or not all(__import__("shutil").which(x) for x in ("pdftotext", "pdfinfo")):
        print(f"built {out.name}; LibreOffice or poppler (pdftotext) not found: no PDF and no cached page numbers "
              "(open the DOCX in Word and press F9 to fill the table of contents)")
        return
    pdf = to_pdf(out)
    pages = read_pages(pdf, meta)
    out, meta = build(case, pages, doc_id, variant)        # pass 2: cached page numbers
    pdf = to_pdf(out)
    missing = [w for w in [h[1] for h in meta["headings"]] + meta["captions"] if w not in pages]
    theme = theme_key(case, doc_id)
    if theme:                                       # own visual theme, then refresh the cached page numbers from the themed PDF
        import themes
        themes.apply(out, out, theme)
        themes.fix_toc_pages(out, out)
        pdf = out.with_suffix(".pdf")
    total = len(meta["headings"]) + len(meta["captions"])
    print(f"built {out.name} (theme {theme or 'plain'}); pdf {pdf.name}; headings and captions located in the PDF: {total - len(missing)} of {total}")
    for m in missing[:8]:
        print("  no page for:", m)


def main(case: Path, doc_id: str | None = None):
    """The three versions of the document (invariant 2) and the two case-wide lists (contradictions, points to verify)."""
    cfg = yaml.safe_load((case / "case.yaml").read_text(encoding="utf-8")) or {}
    docs = cfg.get("documents") or {}
    if doc_id is None and docs:
        ids = list(docs)                       # a case with several documents builds all of them
    elif doc_id is not None and docs and doc_id not in docs:
        raise SystemExit(f"build: no document '{doc_id}' in case.yaml → documents (have: {', '.join(docs)})")
    else:
        ids = [doc_id]
    for d in ids:
        for variant in versions.VARIANTS:
            build_variant(case, d, variant)
    contradictions.build_list(case)
    overeni.build_list(case)


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else None)
