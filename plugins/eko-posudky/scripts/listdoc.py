#!/usr/bin/env python3
"""Shared layout of the two list documents (rozpory.docx, overeni.docx): title, summary table, one table per entry."""
import sys
from pathlib import Path

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

GREEN = "2F5D3A"


class ListDoc:
    def __init__(self):
        self.doc = Document()
        sec = self.doc.sections[0]
        sec.page_width, sec.page_height = Cm(21), Cm(29.7)
        sec.left_margin = sec.right_margin = Cm(2)
        sec.top_margin = sec.bottom_margin = Cm(2)
        st = self.doc.styles["Normal"]
        st.font.name, st.font.size = "Calibri", Pt(10)
        st.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")

    @staticmethod
    def shade(cell, fill):
        pr = cell._tc.get_or_add_tcPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), fill)
        pr.append(shd)

    def para(self, text, size=10, bold=False, after=4, color=None):
        p = self.doc.add_paragraph()
        r = p.add_run(text)
        r.font.size, r.bold = Pt(size), bold
        if color:
            r.font.color.rgb = RGBColor.from_string(color)
        p.paragraph_format.space_after = Pt(after)
        return p

    def summary(self, headers, rows, widths):
        t = self.doc.add_table(rows=1, cols=len(headers))
        t.style = "Table Grid"
        t.autofit = False
        for c, h in zip(t.rows[0].cells, headers):
            c.text = ""
            c.paragraphs[0].add_run(h).bold = True
            self.shade(c, "DDE8DD")
        for row in rows:
            cells = t.add_row().cells
            for c, v in zip(cells, row):
                c.text = str(v)
        for col, w in zip(t.columns, widths):       # the grid widths too: LibreOffice ignores cell widths alone and splits the table evenly
            col.width = Cm(w)
        for r in t.rows:
            for c, w in zip(r.cells, widths):
                c.width = Cm(w)
        self.doc.add_paragraph()

    def entry(self, number, title, rows):
        h = self.para(f"{number}. {title}", 12, True, 3, GREEN)
        h.paragraph_format.keep_with_next = True
        tb = self.doc.add_table(rows=0, cols=2)
        tb.style = "Table Grid"
        tb.autofit = False
        tb.columns[0].width, tb.columns[1].width = Cm(4.2), Cm(12.8)
        for lab, val in rows:
            cells = tb.add_row().cells
            cells[0].text, cells[1].text = lab, str(val)
            cells[0].paragraphs[0].runs[0].bold = True
            self.shade(cells[0], "EEF3EE")
            cells[0].width, cells[1].width = Cm(4.2), Cm(12.8)
        self.doc.add_paragraph().paragraph_format.space_after = Pt(2)

    def save(self, path: Path, count_text: str):
        path.parent.mkdir(exist_ok=True)
        self.doc.save(path)
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import build_docx
        if build_docx.soffice_bin():
            build_docx.to_pdf(path)
        print(f"built {path.name} ({count_text})" + (f"; pdf {path.stem}.pdf" if path.with_suffix('.pdf').exists() else ""))
        return path
