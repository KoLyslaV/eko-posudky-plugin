#!/usr/bin/env python3
"""Consistency checks on the built DOCX. Exit code 1 if a hard check fails.

Hard checks: every chapter of the reference outline exists and is not empty; the document never names
the competitor tool whose exports may have served as input (ATI Fusion, AQUA TERRA INOVA); no unresolved
placeholders; every measure Ox that is referenced is defined (and vice versa);
distances stated in the text equal the measured ones; verdict statements agree.
Soft output: the list of [OVĚŘIT] points the biologist must resolve.

Usage: check.py <case_dir> [doc_id]
Checks the version with marks (<doc>-s-rozpory.docx), then the version without contradiction marks (<doc>-bez-rozporu.docx:
no contradiction marks left, otherwise the same text, none of the rejected values), then the plain version (<doc>-cisty-text.docx:
no marks at all, differs from the clean version only where the chapters carry a plain wording), the list of contradictions
(rozpory.docx) and the list of points to verify (overeni.docx: every [OVĚŘIT] mark belongs to an entry of case.yaml → verify).
"""
import json
import os
import re
import yaml
import sys
import zipfile
from pathlib import Path

from docx import Document

sys.path.insert(0, str(Path(__file__).resolve().parent))   # -I drops the script dir from sys.path
import check_coverage as cov  # noqa: E402
import contradictions as cx  # noqa: E402
import overeni as ov  # noqa: E402
import sources as src  # noqa: E402
import versions as vs  # noqa: E402

COMPETITOR = r"(?i)\bATI\W*FUSION\w*|\bFusion\w*|AQUA\W*TERRA\w*|aquaterra\w*|(?-i:\bATI\b)"


def _package_text(path: Path) -> str:
    """All text of a DOCX package (body, tables, headers, footers, notes, properties); runs are joined so a name split by formatting is still found."""
    out = []
    with zipfile.ZipFile(path) as zf:
        for name in zf.namelist():
            if re.match(r"word/[^/]+\.xml$|docProps/.*\.xml$", name):
                out.append(re.sub(r"<[^>]+>", "", zf.read(name).decode("utf-8", "ignore").replace("</w:p>", "\n")))
    return "\n".join(out)


def _competitor_hits(text: str) -> list:
    """Underscores, soft hyphens and zero-width characters are removed first: `ATI_Fusion` must not slip past the pattern."""
    text = re.sub(r"[\u200b-\u200f\u2060\ufeff\u00ad]", "", text).replace("_", " ")
    return re.findall(COMPETITOR, text)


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
    try:
        n_build = json.loads((case / "work" / "build-count.json").read_text(encoding="utf-8")).get("n", 0)
    except (OSError, ValueError):
        n_build = 0
    if n_build > 3:
        print(f"note: this is build no. {n_build}; three build-check cycles are allowed. Report what still fails to the user verbatim; never add marks or change outline/status to pass (a check that fails by a constant amount is a plugin defect)")
    # 0. facts.json must have been made from the current case.yaml (an edit of zamer / rizeni / teren / zpracovatel / kr after `analyze` leaves old values in the tables and snippets)
    def _norm(o):
        return json.loads(json.dumps(o, ensure_ascii=False, default=str, sort_keys=True))
    stale = [k for k, v in (facts.get("case") or {}).items() if _norm(v) != _norm(cfg.get(k))]
    stale += [k for k in ("zamer", "rizeni", "teren", "zpracovatel", "kr") if cfg.get(k) is not None and k not in (facts.get("case") or {})]
    if stale:
        fails.append(f"work/facts.json was made from an older case.yaml (differs in: {', '.join(sorted(set(stale)))}): run `eko.py analyze <case>` and build again")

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
    # the other documents built from this case are scanned too: the version without marks, the two lists
    for other in [cx.variant_name(doc_id, v) for v in vs.SUFFIX if v != "marked"] + ["rozpory.docx", "overeni.docx"]:
        if (case / "out" / other).exists():
            everything.append(_package_text(case / "out" / other))
    hit = _competitor_hits("\n".join(everything))
    if hit:
        fails.append(f"the document names the competitor tool ({len(hit)}x, e.g. '{hit[0]}'): remove it and re-establish the data from a primary source or mark [OVĚŘIT]")
    # 3. unresolved placeholders
    for pat in (r"\{\{", r"\{fig:", r"\{tab:", r"\{#", r"\[DOPLNIT", r"\[\[", r"\]\]", r"==>"):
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
            hit = next((m for m in free if cx.belongs(e, m)), None)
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
    def unfinished(txt, label):
        """Placeholders, a cut-off sentence, the test author profile - outside an [OVĚŘIT] mark, in any version."""
        unmarked = re.sub(r"\[OVĚŘIT[^\]]*\]", " ", txt)
        for pat, what in ((r"(?i)\b(?:doplnit|doplňte|todo|xxx)\b", "a placeholder to fill in"),
                          (r"[A-Za-zÀ-ž]\.\.(?!\.)", "a double period (a sentence cut off or a join of two texts)"),
                          (r"(?i)zkušební údaje", "the test author profile (set the real one: eko.py profile --jmeno … --adresa … --ico … --autorizace …)")):
            m_ = re.search(pat, unmarked)
            if m_ and not (what.startswith("the test") and os.environ.get("EKO_ALLOW_TEST_PROFILE")):
                ctx = unmarked[max(0, m_.start() - 40): m_.end() + 30].replace("\n", " ")
                fails.append(f"{label}: unfinished text outside an [OVĚŘIT] mark – {what}: '…{ctx}…' (write the content, mark it [OVĚŘIT: …] with a verify entry, or delete it)")

    # 5d. the plain version (invariant 2): no marks at all, the draft notice stays, the competitor tool is not named, and the text differs from
    # the clean version only where a chapter gives its own plain wording ([[ marked ==> plain ]]) or an identification cell reads "neuvedeno"
    plain_p = case / "out" / vs.variant_name(doc_id, "plain")
    if not plain_p.exists():
        fails.append(f"the plain version is missing ({plain_p.name}): run `build` (it writes all three versions)")
    else:
        pdoc = Document(str(plain_p))
        ptext = "\n".join(p.text for p in pdoc.paragraphs) + "\n" + "\n".join(c.text for t in pdoc.tables for r in t.rows for c in r.cells)
        left = re.findall(r"\[(?:OVĚŘIT|DOPLNIT)[^\]]*\]|\bOVĚŘIT\b|\[\[|\]\]|==>|\{\{|\}\}", ptext)
        if left:
            fails.append(f"{plain_p.name} still carries marks or markup ({len(left)}x, e.g. '{left[0][:60]}'): the plain version has none")
        if DRAFT_MARKER not in re.sub(r"\s+", " ", ptext):
            fails.append(f"{plain_p.name} lost the draft marker '{DRAFT_MARKER}'")
        if re.findall(COMPETITOR, ptext):
            fails.append(f"{plain_p.name} names the competitor tool")
        clean_p2 = case / "out" / cx.variant_name(doc_id, "clean")
        if clean_p2.exists():
            def lines_nomarks(d):
                got = [p.text for p in d.paragraphs] + [c.text for t in d.tables for r in t.rows for c in r.cells]
                got = [re.sub(r"\s+", " ", vs.ANY_MARK.sub("", g)).strip() for g in got]
                got = [g for g in got if not g.startswith(vs.PROCESS_NOTE_START)]      # the note on how the draft came about is printed in the clean version only (build_docx.process_note)
                return [re.sub(r"[\s.…]*\d+$", "", g) for g in got if g]
            import difflib
            a, b = lines_nomarks(Document(str(clean_p2))), lines_nomarks(pdoc)
            sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
            changed = [(a[i1:i2], b[j1:j2]) for tag, i1, i2, j1, j2 in sm.get_opcodes() if tag != "equal"]
            n_changed = sum(max(len(x), len(y)) for x, y in changed)
            try:
                st = json.loads((case / "work" / f"versions-plain-{doc_id or 'posudek'}.json").read_text(encoding="utf-8"))
            except OSError:
                st = {"overrides": 0, "missing_cells": 0}
            allowed = st["overrides"] + st["missing_cells"]
            if n_changed < allowed:      # the comparison is an upper bound: spare allowance would hide a real unmarked difference, so say so
                print(f"note: {plain_p.name}: {allowed - n_changed} plain wording(s)/missing cell(s) allowed but not found as line differences (the chapters count {allowed}, the documents differ in {n_changed}); a spare allowance can hide a real difference - read the plain version against the clean one")
            if n_changed > allowed:
                x, y = next(((x, y) for x, y in changed if x != y), ([""], [""]))
                fails.append(f"{plain_p.name} differs from the clean version in {n_changed} line(s) but the chapters have only {st['overrides']} plain wording(s) "
                             f"[[ … ==> … ]] and {st['missing_cells']} missing identification cell(s), e.g. '{(x or [''])[0][:70]}' vs '{(y or [''])[0][:70]}': rebuild all versions")
        unfinished(ptext, "plain version")
        flat_p = re.sub(r"\s+", " ", ptext)
        for e in cx.items_with_rejected(cfg, doc_id):
            for bad in e["not_in_text"]:
                if re.search(r"(?<![\d,])" + re.escape(re.sub(r"\s+", " ", str(bad))), flat_p):
                    fails.append(f"the plain version still contains '{bad}' (rejected value of '{e['title']}')")
        for e in ov.entries(cfg):
            for need_ in (e.get("plain_contains") or []) if ov.applies(e, doc_id) else []:      # the sentence the entry says the plain version contains
                if re.sub(r"\s+", " ", str(need_)) not in flat_p:
                    fails.append(f"the plain version does not contain '{need_}', which verify entry '{e['title']}' says it states (in_plain and the text disagree)")
            for bad in (e.get("not_in_plain") or []) if ov.applies(e, doc_id) else []:
                if re.search(r"(?<![\d,])" + re.escape(re.sub(r"\s+", " ", str(bad))), flat_p):
                    fails.append(f"the plain version contains '{bad}', which must not stand there without verification ('{e['title']}')")
    # 5e. points to verify: every [OVĚŘIT: reason] mark of this document belongs to an entry of case.yaml → verify (that is what the list
    # of points to verify and the plain version rest on); every entry says why we do not know, where to find it and how the plain version reads
    vitems = ov.entries(cfg)
    unmatched, bare, vcount = ov.cover([text], vitems)
    if bare:
        fails.append(f"{len(bare)} bare [OVĚŘIT] mark(s) without a reason: write what is to be verified and by whom ([OVĚŘIT: reason; who])")
    for u in unmatched:
        fails.append(f"[OVĚŘIT: {u[:80]}] has no entry in case.yaml → verify (add one whose `match` occurs in the mark)")
    for e in vitems:
        if ov.missing_fields(e):
            fails.append(f"verify entry '{e['title']}' lacks {', '.join(ov.missing_fields(e))}")
    if (vcount or vitems) and not (case / "out" / "overeni.docx").exists():
        fails.append("the list of points to verify is missing (out/overeni.docx): run `build` or `eko.py overeni <case>`")
    _, _, all_count = ov.cover([t for _, _, t in ov.sources(case, cfg)], vitems)
    for e in vitems:
        if not all_count.get(e["title"]):
            print(f"note: verify entry '{e['title']}' matches no [OVĚŘIT] mark in any document of the case (remove it or fix `match`)")
    unfinished(text, "this version")
    # 5f. what the document claims to have read: `verified` records must point to a stored, unchanged source that contains the quote;
    # legal citations must exist in the stored wording of the act; points to verify that a public source answers are not left on the list
    ev_problems, ev_notes = src.check_evidence(case, cfg)
    fails += ev_problems
    cite_problems, cite_notes = src.check_citations(case, cfg, text)
    fails += cite_problems
    for n_ in ev_notes + cite_notes:
        print(f"note: {n_}")
    # soft coverage lists (never a failure; measured on three real cases before they were added): what the reviewer would have to look up
    for label_, items_ in (("legal provisions (§) cited without any verified record", cov.provisions_without_record(cfg, text)),
                           ("standards cited without a verified record or an [OVĚŘIT] in the paragraph", cov.standards_without_record(cfg, text)),
                           ("distances and areas in the text that occur in no data file of the case (facts, snippets, proximity*.json, case.yaml)", cov.numbers_without_source(case, text))):
        if items_:
            print(f"note: {label_}: {'; '.join(items_)}")
    for e in vitems:
        if re.search(r"e-?sb[ií]rk|zakonyprolidi|aktuáln\w+ znění", f"{e.get('where_to_find','')} {e.get('why_unknown','')}", re.I):
            print(f"note: verify entry '{e['title']}' sends the reader to a public legal source - read it with `eko.py law` and record it in `verified` instead of listing it")
    # 5g. tables stay inside the text block of the page (a table wider than the text block runs into the margin or off the page)
    sec_ = doc.sections[0]
    text_w = (sec_.page_width - sec_.left_margin - sec_.right_margin) / 360000
    for i_, t_ in enumerate(doc.tables, 1):
        w_ = sum(c.width for c in t_.columns if c.width) / 360000
        if w_ > text_w + 0.05:
            fails.append(f"table no. {i_} of the document ({len(t_.columns)} columns) is {w_:.1f} cm wide, the text block {text_w:.1f} cm: split it or shorten its headings")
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
    laws_ = [e for e in src.load_manifest(case) if e.get("kind") == "law"]
    ver_ = src.verified_entries(cfg)
    notes += ["", "## 2. Legal citations and sources read by the plugin\n"]
    if laws_:
        notes += ["Wordings stored in the case (read from the e-Sbírka open data; `check` confirmed that every cited ZOPK paragraph exists in the stored wording):", ""]
        notes += [f"- {e['title']} – read {str(e['retrieved_at'])[:10]}" + (f"; later wordings already published from {', '.join(e['future_wordings'])}" if e.get("future_wordings") else "") for e in laws_]
        notes += ["", "Existence of a paragraph is not the same as the right paragraph for the claim: the biologist reads each cited provision once. Cited: " + ", ".join(paras_cited) + ".", ""]
    else:
        notes += ["No wording was stored (`law_not_fetched`: " + str(cfg.get("law_not_fetched") or "-") + "). Confirm every paragraph number against the current e-Sbírka wording. Cited: " + ", ".join(paras_cited) + ".", ""]
    notes += [f"Records of what was read in a public source (`verified`): {len(ver_)}", ""] + [f"- {v.get('id')}: {v.get('claim')} [{v.get('source')}]" for v in ver_] + [""]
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
