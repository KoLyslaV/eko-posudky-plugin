#!/usr/bin/env python3
"""Parse an ATI Fusion DOCX export into an ordered block list.

Fusion fills the part of the assessment that can be computed from public
geodata (chapters 3-4) and leaves the expert chapters empty. This step turns
the export into plain data so the analysis can (a) reuse its figures, (b) read
what Fusion already stated, and (c) see exactly which chapters it left empty.

Usage: parse_fusion.py <export.docx> <out_dir>
Writes <out_dir>/fusion.json and <out_dir>/fusion_media/*.
"""
import json
import re
import sys
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn

NS_A = "http://schemas.openxmlformats.org/drawingml/2006/main"


def _text(par):
    return "".join(t.text or "" for t in par.iter(qn("w:t")))


def parse(docx_path: Path, out_dir: Path) -> dict:
    doc = Document(str(docx_path))
    media_dir = out_dir / "fusion_media"
    media_dir.mkdir(parents=True, exist_ok=True)
    rels = doc.part.rels
    blocks, n_img = [], 0
    for el in doc.element.body.iterchildren():
        if el.tag == qn("w:p"):
            style_el = el.find(qn("w:pPr") + "/" + qn("w:pStyle"))
            style = style_el.get(qn("w:val")) if style_el is not None else ""
            text = _text(el).strip()
            for blip in el.iter("{%s}blip" % NS_A):
                rid = blip.get(qn("r:embed"))
                if rid in rels:
                    part = rels[rid].target_part
                    n_img += 1
                    name = f"img{n_img:02d}{Path(part.partname).suffix}"
                    (media_dir / name).write_bytes(part.blob)
                    blocks.append({"type": "image", "file": name})
            if text:
                m = re.match(r"Heading\s*(\d)|Nadpis\s*(\d)", style)
                lvl = int(next(g for g in m.groups() if g)) if m else None
                blocks.append({"type": "heading" if lvl else "para", "level": lvl, "style": style, "text": text})
        elif el.tag == qn("w:tbl"):
            rows = []
            for tr in el.iter(qn("w:tr")):
                rows.append([" ".join(_text(p) for p in tc.iter(qn("w:p"))).strip() for tc in tr.iter(qn("w:tc"))])
            blocks.append({"type": "table", "rows": rows})
    # attach captions ("Obrázek N: ...") to the image directly before them
    for i, b in enumerate(blocks):
        if b["type"] == "para" and re.match(r"Obr[áa]zek\s+\d+", b["text"]):
            j = i - 1
            while j >= 0 and blocks[j]["type"] != "image":
                j -= 1
            if j >= 0 and "caption" not in blocks[j]:
                blocks[j]["caption"] = b["text"]
    # chapters left empty by Fusion = heading directly followed by another heading
    empty = []
    for i, b in enumerate(blocks[:-1]):
        if b["type"] == "heading" and blocks[i + 1]["type"] == "heading" and blocks[i + 1]["level"] <= b["level"]:
            empty.append(b["text"])
    out = {"source": docx_path.name, "blocks": blocks, "empty_headings": empty}
    (out_dir / "fusion.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


if __name__ == "__main__":
    res = parse(Path(sys.argv[1]), Path(sys.argv[2]))
    imgs = [b for b in res["blocks"] if b["type"] == "image"]
    print(f"{len(res['blocks'])} blocks, {len(imgs)} images, {len(res['empty_headings'])} empty headings")
