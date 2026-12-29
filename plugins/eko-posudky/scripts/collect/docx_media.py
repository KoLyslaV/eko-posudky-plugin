#!/usr/bin/env python3
"""Extract the pictures of an earlier Word document in reading order, with the nearest caption.

Usage: docx_media.py <document.docx> <out_dir>
Writes <out_dir>/img_NN.<ext> and <out_dir>/media.json: [{file, caption, before, width_px, height_px}]
`caption` is the next paragraph starting with "Obrázek" / "Foto" / "Fotografie" (or the paragraph right after the
picture); `before` is the last heading above it. Photographs carry no EXIF in most Word files, so dates exist only
in the captions: never invent them. View every image before writing the caption of the figure you register in case.yaml.
"""
import json
import sys
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn

A = "http://schemas.openxmlformats.org/drawingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def main(src: Path, out: Path):
    out.mkdir(parents=True, exist_ok=True)
    doc = Document(str(src))
    paras = list(doc.element.body.iter(qn("w:p")))
    texts = ["".join(t.text or "" for t in p.iter(qn("w:t"))) for p in paras]
    res, last_head, n = [], "", 0
    for i, p in enumerate(paras):
        st = p.find(qn("w:pPr") + "/" + qn("w:pStyle"))
        if st is not None and st.get(qn("w:val"), "").lower().startswith(("heading", "nadpis")):
            last_head = texts[i]
        for blip in p.iter(f"{{{A}}}blip"):
            rid = blip.get(f"{{{R}}}embed")
            part = doc.part.related_parts.get(rid)
            if part is None:
                continue
            n += 1
            name = f"img_{n:02d}{Path(part.partname).suffix}"
            (out / name).write_bytes(part.blob)
            cap = next((texts[j].strip() for j in range(i, min(i + 4, len(texts))) if texts[j].strip().startswith(("Obrázek", "Foto", "Fotografie"))), "")
            res.append({"file": name, "caption": cap or (texts[i + 1].strip() if i + 1 < len(texts) else ""), "before": last_head})
    (out / "media.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{n} pictures -> {out}")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
