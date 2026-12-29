#!/usr/bin/env python3
"""Consistency checks on the built DOCX. Exit code 1 if a hard check fails.

Hard checks: every chapter of the reference outline exists and is not empty; the document never names
the competitor tool whose exports may have served as input (ATI Fusion, AQUA TERRA INOVA); no unresolved
placeholders; every measure Ox that is referenced is defined (and vice versa);
distances stated in the text equal the measured ones; verdict statements agree.
Soft output: the list of [OVĚŘIT] points the biologist must resolve.

Usage: check.py <case_dir>
"""
import json
import re
import yaml
import sys
from pathlib import Path

from docx import Document

SKIP = {"Identifikační údaje", "Obsah", "Seznam zkratek", "Údaje o zpracovateli", "Údaje o zpracovateli průzkumů", "Použité zdroje", "Přílohy",
        "Seznam obrázků", "Seznam tabulek"}


def main(case: Path, doc_id: str | None = None) -> int:
    cfg = yaml.safe_load((case / "case.yaml").read_text(encoding="utf-8"))
    doc = Document(str(case / "out" / (f"{doc_id}.docx" if doc_id else "posudek.docx")))
    facts = json.loads((case / "work" / "facts.json").read_text(encoding="utf-8"))
    fpath = case / "work" / (f"fusion_{doc_id}/fusion.json" if doc_id else "fusion.json")
    # cases without a Fusion export of their own state the reference outline in case.yaml (documents.<id>.outline)
    outline = (cfg.get("documents", {}).get(doc_id, {}) if doc_id else cfg.get("document", {})).get("outline")
    # themes separate chapter numbers with an en/em space: compare headings with whitespace normalised
    paras = [(p.style.name, re.sub(r"\s+", " ", p.text) if p.style.name.startswith("Heading") else p.text) for p in doc.paragraphs]
    text = "\n".join(t for _, t in paras) + "\n" + "\n".join(c.text for t in doc.tables for r in t.rows for c in r.cells)
    fails = []

    # 1. structure vs Fusion export (levels 1-3)
    ours = [(s, t) for s, t in paras if s.startswith("Heading")]
    ours_set = {t for _, t in ours}
    if fpath.exists():
        fus = json.loads(fpath.read_text(encoding="utf-8"))
        want = [b["text"] for b in fus["blocks"] if b["type"] == "heading" and b["level"] <= 3 and b["text"] not in SKIP]
    else:
        want = []
    want += [w for w in (outline or []) if w not in want]   # case.yaml outline is always enforced, in addition to the Fusion list
    miss = [w for w in want if w not in ours_set]
    if miss:
        fails.append(f"chapters missing vs reference outline: {miss}")
    # 2. empty chapters: heading directly followed by a heading of same or higher level
    for i, (s, t) in enumerate(paras[:-1]):
        if s.startswith("Heading") and t not in SKIP:
            nxt = paras[i + 1]
            if nxt[0].startswith("Heading") and int(nxt[0][-1]) <= int(s[-1]):
                fails.append(f"empty chapter: {t}")
    # 2b. a finished assessment never names the competitor tool (body, tables, headers, footers, properties); a value that only
    # such an export had must be re-measured from the primary source or left out / marked [OVĚŘIT]
    everything = [text]
    for sec in doc.sections:
        for part in (sec.header, sec.footer, sec.first_page_header, sec.first_page_footer):
            everything.append("\n".join(p.text for p in part.paragraphs))
            everything += [c.text for t in part.tables for r in t.rows for c in r.cells]
    cp = doc.core_properties
    everything += [cp.title or "", cp.author or "", cp.subject or "", cp.comments or "", cp.keywords or ""]
    hit = re.findall(r"(?i)\bATI[\s\-]*FUSION\b|\bFusion\b|AQUA\s*TERRA(?:\s*INOVA)?|aquaterrainova", "\n".join(everything))
    if hit:
        fails.append(f"the document names the competitor tool ({len(hit)}x, e.g. '{hit[0]}'): remove it and re-establish the data from a primary source or mark [OVĚŘIT]")
    # 3. unresolved placeholders
    for pat in (r"\{\{", r"\{fig:", r"\{tab:", r"\{#", r"\[DOPLNIT"):
        if re.search(pat, text):
            fails.append(f"unresolved placeholder {pat}")
    # 4. measures: O1.. (biological assessment) or K1.. (landscape character); used must be defined (here or in a sister
    # document of the case), defined must be numbered without gaps
    sister = "\n".join(p.read_text(encoding="utf-8") for p in (case / "content").glob("*/*.md")) if (case / "content").exists() else ""
    for pre in ("O", "K"):
        defined = set(re.findall(rf"^({pre}\d+) – ", text, re.M))
        elsewhere = set(re.findall(rf"^({pre}\d+) – ", sister, re.M))
        # `K3` after "biotop" or followed by a space + digit is a habitat code, not a measure
        used = {f"{pre}{n}" for n in re.findall(rf"(?<!biotop )(?<!biotopy )(?<![A-Za-z]){pre}(\d+)\b(?! ?/)", text)}
        if (defined or elsewhere) and used - defined - elsewhere:
            fails.append(f"measures used but not defined in any document of the case: {sorted(used - defined - elsewhere)}")
        if defined:
            nums = sorted(int(x[1:]) for x in defined)
            if nums != list(range(1, len(nums) + 1)):
                fails.append(f"measure numbering of {pre} has gaps: {nums}")
    # 5. checks declared in case.yaml (`checks:`); a distance quoted in the text must equal the measured one
    chk = cfg.get("checks") or {}
    for c in chk.get("distances") or []:
        if c.get("docs") and doc_id not in c["docs"]:
            continue
        rows = facts.get("prox", {}).get("layers", {}).get(c["layer"], [])
        d = rows[c["rank"]]["dist_m"] if len(rows) > c["rank"] else None
        if c["label"] != f"{d} m":
            fails.append(f"distance {c['label']} != measured {d} m ({c['layer']})")
        if not re.search(r"(?<![\d,])" + re.escape(c["label"]).replace(r"\ ", r"[\s\u00a0]"), text):
            fails.append(f"expected distance {c['label']} not in text")
    for c in chk.get("must_contain") or []:      # e.g. the verdict sentence, the legal basis of the exemption
        if c.get("docs") and doc_id not in c["docs"]:
            continue
        if c["text"] not in text:
            fails.append(f"required statement missing: {c['text']}")
    if not (chk.get("distances") or chk.get("must_contain")):
        print("note: no `checks:` in case.yaml - distances and verdict sentences were not cross-checked")
    # 5b. things the built document must visibly contain or must not contain
    dcfg_ = (cfg.get("documents", {}).get(doc_id, {}) if doc_id else cfg.get("document", {})) or {}
    flat = re.sub(r"\s+", " ", text)
    if dcfg_.get("status") and re.sub(r"\s+", " ", dcfg_["status"]) not in flat:
        fails.append(f"the draft-status line from case.yaml is not in the document (title page): '{dcfg_['status']}'")
    for t_ in doc.tables[:4]:            # title page / identification tables: a label without a value is a blank field
        for r_ in t_.rows:
            cells = [c.text.strip() for c in r_.cells]
            if len(cells) == 2 and cells[0] and not cells[1]:
                fails.append(f"empty value in an identification table: '{cells[0]}' (supply it in case.yaml or write [OVĚŘIT: ...])")
    blank_unit = re.findall(r"\([^()\d]{0,40}\s{2,}(?:m|km|ha|m²|%)\)", text)      # "(výška  m)": the number was empty
    if blank_unit:
        fails.append(f"a number is missing before the unit in {len(blank_unit)} place(s), e.g. '{blank_unit[0]}'")
    # 6. every figure and table cross reference in the text resolved (build_docx raises otherwise); images present
    if not len(doc.inline_shapes):
        fails.append("document has no images (maps, photographs)")
    # report
    verify = [m for m in re.findall(r"\[OVĚŘIT:[^\]]*\]", text) if m != "[OVĚŘIT: …]"]
    n_all = len(verify)
    verify = list(dict.fromkeys(verify))
    print(f"headings: {len(ours)}; paragraphs: {len(paras)}; words: {len(text.split())}; tables: {len(doc.tables)}; "
          f"images: {len(doc.inline_shapes)}")
    print(f"[OVĚŘIT] points for the biologist: {len(verify)} distinct ({n_all} occurrences)")
    for v in dict.fromkeys(verify):
        print("  -", v)
    # review notes for the biologist (written next to the document)
    paras_cited = sorted(set(re.findall(r"§ \d+[a-z]?(?: odst\. \d+)?", text)), key=lambda x: (int(re.search(r"\d+", x).group()), x))
    notes = ["# Review notes\n", "Generated by check.py. Open points before the document leaves the office.\n",
             "## 1. Points marked [OVĚŘIT] in the text\n"] + [f"- {v}" for v in dict.fromkeys(verify)]
    notes += ["", "## 2. Legal citations to confirm against the current wording\n",
              "ZOPK (114/1992 Sb.) is amended repeatedly (most recently in connection with the single environmental opinion, "
              "zákon č. 148/2023 Sb.). e-Sbírka is not reachable from the cloud, so paragraph numbers were taken from the "
              "wording used by the earlier documents and checked against secondary sources only (§ 5a birds, § 9 replacement "
              "planting, § 46 protection zone of memorial trees). Cited: " + ", ".join(paras_cited) + ".", ""]
    notes += [(case / "work" / "gaps.md").read_text(encoding="utf-8").replace("# Analysis gaps and contradictions", "## 3. Analysis gaps and contradictions")]
    (case / "out" / (f"review-notes-{doc_id}.md" if doc_id else "review-notes.md")).write_text("\n".join(notes), encoding="utf-8")
    if fails:
        print("FAILED:")
        for f in fails:
            print("  x", f)
        return 1
    print("all hard checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else None))
