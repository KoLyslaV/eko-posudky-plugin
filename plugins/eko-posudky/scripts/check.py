#!/usr/bin/env python3
"""Consistency checks on the built DOCX. Exit code 1 if a hard check fails.

Hard checks: every chapter of the reference outline exists and is not empty; the document never names
the competitor tool whose exports may have served as input (ATI Fusion, AQUA TERRA INOVA); no unresolved
placeholders; every measure Ox that is referenced is defined (and vice versa);
distances stated in the text equal the measured ones; verdict statements agree.
Soft output: the list of [OVĚŘIT] points the biologist must resolve.

Usage: check.py <case_dir> [doc_id]
Checks the version with contradiction marks (<doc>-s-rozpory.docx), then the version without them (<doc>-bez-rozporu.docx:
no marks left, otherwise the same text, none of the rejected values) and the list of contradictions (rozpory.docx).
"""
import json
import re
import yaml
import sys
import zipfile
from pathlib import Path

from docx import Document

sys.path.insert(0, str(Path(__file__).resolve().parent))   # -I drops the script dir from sys.path
import contradictions as cx  # noqa: E402

COMPETITOR = r"(?i)\bATI\W*FUSION\w*|\bFusion\w*|AQUA\W*TERRA\w*|aquaterra\w*|(?-i:\bATI\b)"
INLINE_CONTRADICTIONS = True    # set to False to stop requiring an inline [OVĚŘIT: rozpor …] for every `contradictions` entry (invariant 2)
DRAFT_MARKER = "k revizi autorizovanou osobou"      # the draft wording is a constant of the plugin, not a value taken from case.yaml

SKIP = {"Identifikační údaje", "Obsah", "Seznam zkratek", "Údaje o zpracovateli", "Údaje o zpracovateli průzkumů", "Použité zdroje", "Přílohy",
        "Seznam obrázků", "Seznam tabulek"}


def main(case: Path, doc_id: str | None = None) -> int:
    cfg = yaml.safe_load((case / "case.yaml").read_text(encoding="utf-8"))
    doc = Document(str(case / "out" / cx.variant_name(doc_id, "marked")))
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
    if not outline and not want:
        fails.append("no reference outline for this document (documents.<id>.outline is empty): create the case with `eko.py new-case --docs ...` or copy the headings from outlines.yaml")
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
    # footnotes, comments, header/footer parts, document properties and hyperlink targets are scanned in the raw package as well;
    # the pattern also matches Czech inflection ("Fusionu", "ATI Fusionem") and spelling variants ("Aqua-Terra")
    with zipfile.ZipFile(case / "out" / cx.variant_name(doc_id, "marked")) as zf:
        for name in zf.namelist():
            if re.match(r"word/(footnotes|endnotes|comments|header\d*|footer\d*)\.xml$|docProps/.*\.xml$|word/_rels/.*\.rels$", name):
                raw = zf.read(name).decode("utf-8", "ignore")
                everything.append(re.sub(r"<[^>]+>", " ", raw) if name.endswith(".xml") else raw)
    hit = re.findall(COMPETITOR, "\n".join(everything))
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
    if DRAFT_MARKER not in flat:
        fails.append(f"the document does not carry the draft marker '{DRAFT_MARKER}' (title page): it is a draft for the authorised person")
    for t_ in doc.tables[:4]:            # title page / identification tables: a label without a value is a blank field
        for r_ in t_.rows:
            cells = [c.text.strip() for c in r_.cells]
            if len(cells) == 2 and cells[0] and not cells[1]:
                fails.append(f"empty value in an identification table: '{cells[0]}' (supply it in case.yaml or write [OVĚŘIT: ...])")
    blank_unit = re.findall(r"\([^()\d]{0,40}\s{2,}(?:m|km|ha|m²|%)\)", text)      # "(výška  m)": the number was empty
    if blank_unit:
        fails.append(f"a number is missing before the unit in {len(blank_unit)} place(s), e.g. '{blank_unit[0]}'")
    # 5c. contradictions (invariant 2). The version with marks carries one [OVĚŘIT: rozpor – A vs B] per entry in every document the entry
    # concerns; the version without marks is the same text minus those marks and contains none of the rejected values; the list exists
    # and every entry says why the contradiction arose and how to settle it.
    items = cx.entries(cfg)
    if INLINE_CONTRADICTIONS:
        free = cx.markers(text)
        for e in items:
            if not cx.applies(e, doc_id):
                continue
            hit = next((m for m in free if cx.toks(e["title"]) & cx.toks(m)), None)
            if hit is None:
                fails.append(f"contradiction '{e['title']}' has no inline [OVĚŘIT: rozpor – …] in this document: put it where the text uses one of the values, "
                             f"or limit the entry to the documents it concerns (docs: [bp], [] when no text uses either value)")
            else:
                free.remove(hit)
        clean_p = case / "out" / cx.variant_name(doc_id, "clean")
        if not clean_p.exists():
            fails.append(f"the version without contradiction marks is missing ({clean_p.name}): run `build` (it writes both versions)")
        else:
            cdoc = Document(str(clean_p))

            def lines(d):
                got = [re.sub(r"\s+", " ", cx.strip_marks(p.text)).strip() for p in d.paragraphs]
                got += [re.sub(r"\s+", " ", cx.strip_marks(c.text)).strip() for t in d.tables for r in t.rows for c in r.cells]
                return [re.sub(r"[\s.…]*\d+$", "", g) for g in got if g]       # page numbers of the contents lists differ between versions
            ctext = "\n".join(lines(cdoc))
            raw_c = "\n".join(p.text for p in cdoc.paragraphs) + "\n".join(c.text for t in cdoc.tables for r in t.rows for c in r.cells)
            if cx.markers(raw_c):
                fails.append(f"{clean_p.name} still carries contradiction marks")
            a, b = lines(doc), lines(cdoc)
            if a != b:
                diff = [(x, y) for x, y in zip(a, b) if x != y][:2] or [("(different number of lines)", f"{len(a)} vs {len(b)}")]
                fails.append(f"{clean_p.name} differs from the marked version beyond the marks, e.g. '{diff[0][0][:80]}' vs '{diff[0][1][:80]}': rebuild both")
            flat_c = re.sub(r"\s+", " ", raw_c)
            for e in items:
                for bad in (e.get("not_in_text") or []) if cx.applies(e, doc_id) else []:
                    if re.search(r"(?<![\d,])" + re.escape(re.sub(r"\s+", " ", str(bad))), flat_c):    # "46 m" does not match "4,46 m"
                        fails.append(f"the version without marks still contains '{bad}' (rejected value of '{e['title']}'): the text must carry one value")
        for e in items:
            if cx.missing_fields(e):
                fails.append(f"contradiction '{e['title']}' lacks {', '.join(cx.missing_fields(e))} (needed for the list of contradictions)")
        if items and not (case / "out" / "rozpory.docx").exists():
            fails.append("the list of contradictions is missing (out/rozpory.docx): run `build` or `eko.py rozpory <case>`")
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
              "zákon č. 148/2023 Sb.; changes of the exemption grounds are announced from 1. 1. 2027). Confirm every paragraph number "
              "below against the current wording in e-Sbírka before signature; the plugin takes them from its own list "
              "(legal-basis.md) or from the sources the author opened. Cited: " + ", ".join(paras_cited) + ".", ""]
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
