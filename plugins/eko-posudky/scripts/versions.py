#!/usr/bin/env python3
"""The three versions of every document (invariant 2) and how the text of each is derived from the one source text.

  marked  <doc>-s-rozpory.docx/pdf    contradictions between sources AND every other point to verify are marked in the text
  clean   <doc>-bez-rozporu.docx/pdf  the same, without the contradiction marks (the value the author finds more probable stays)
  plain   <doc>-cisty-text.docx/pdf   no marks at all: continuous text, readable as a finished document

The chapters are written once. A mark that can simply be deleted leaves a true sentence. A mark that stands where a fact is
missing, or where deleting it would let an unknown look established, carries its own plain wording:

    [[ text with the mark [OVĚŘIT: reason] ==> text as it reads in the plain version ]]

The marked and clean versions show the left part, the plain version the right part. The right part may be empty (the sentence
disappears) and must contain no marks. Everything else in the plain version is the clean version minus its remaining marks.
"""
import re

CONTRA = re.compile(r"[ \t]*\[OVĚŘIT:\s*rozpor[^\]]*\]")
ANY_MARK = re.compile(r"[ \t]*\[(?:OVĚŘIT|DOPLNIT)[^\]]*\]")
OVERRIDE = re.compile(r"\[\[(.*?)==>(.*?)\]\]", re.S)
CELL_MARK = re.compile(r"(\|[ \t]*)\[(?:OVĚŘIT|DOPLNIT)[^\]]*\]([ \t]*(?=\|))")
VARIANTS = ("marked", "clean", "plain")
SUFFIX = {"marked": "-s-rozpory", "clean": "-bez-rozporu", "plain": "-cisty-text"}
LABEL = {"marked": "s rozpory a místy k ověření", "clean": "bez rozporů, s místy k ověření", "plain": "čistý text"}
DRAFT_STATUS = "Pracovní verze k revizi autorizovanou osobou"      # the title-page draft line; `status` in case.yaml is optional and defaults to this
PROCESS_NOTE_START = "Podklady pro analýzu a návrh textu připravil"      # the note on how the draft came about: printed in the marked and clean versions only, so the plain-vs-clean comparison skips it
MISSING = "neuvedeno"        # what an identification cell reads in the plain version when the data were not supplied


def variant_name(doc_id, variant: str) -> str:
    return f"{doc_id or 'posudek'}{SUFFIX[variant]}.docx"


def count_overrides(text: str) -> int:
    return len(OVERRIDE.findall(text))


def count_cell_marks(text: str) -> int:
    """Table cells that hold nothing but a mark (the plain version prints MISSING there)."""
    return len(CELL_MARK.findall(OVERRIDE.sub(lambda m: m.group(2).strip(), text)))


def apply_variant(text: str, variant: str) -> str:
    """The text of one version, derived from the source text of the chapters."""
    if variant == "plain":
        text = OVERRIDE.sub(lambda m: m.group(2).strip(), text)
    else:
        text = OVERRIDE.sub(lambda m: m.group(1).strip(), text)
    if variant in ("clean", "plain"):
        text = CONTRA.sub("", text)
    if variant == "plain":
        text = CELL_MARK.sub(lambda m: f"{m.group(1)}{MISSING}{m.group(2)}", text)
        text = ANY_MARK.sub("", text)
        text = re.sub(r"(?m)^[ \t]*(?:[-*•]|\d+[.)])[ \t]*$\n?", "", text)      # list items that held nothing but a mark
        text = re.sub(r"[ \t]+([,.;)])", r"\1", text)
        text = re.sub(r"(?m)^[ \t]+$", "", text)
    return text


def problems_in_source(text: str) -> list:
    """Defects of the override markup in a chapter source."""
    out = []
    for m in OVERRIDE.finditer(text):
        if re.search(r"\[(?:OVĚŘIT|DOPLNIT)", m.group(2)):
            out.append("a plain-version wording after ==> contains a mark: '" + m.group(2).strip()[:60] + "'")
        if "[[" in m.group(1) or "[[" in m.group(2):
            out.append("nested [[ ]]")
    rest = OVERRIDE.sub("", text)
    if "[[" in rest or "]]" in rest or "==>" in rest:
        out.append("a stray [[, ]] or ==> outside a complete [[ marked ==> plain ]] pair")
    return out
