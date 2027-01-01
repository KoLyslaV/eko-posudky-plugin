"""The three versions of a document are derived from ONE chapter text (invariant 2). These tests pin that derivation."""
import contradictions as cx
import versions as vs

SRC = (
    "Stavba stojí 12 m od lesa. [OVĚŘIT: rozpor – PD 12 m vs výkres 9 m]\n"
    "Druh je chráněn. [OVĚŘIT: kategorie ochrany]\n"
    "[[Zimní kontrola proběhla [OVĚŘIT: termín] ==> Zimní kontrola zatím neproběhla.]]\n"
)


def test_marked_version_keeps_every_mark():
    out = vs.apply_variant(SRC, "marked")
    assert "[OVĚŘIT: rozpor" in out and "[OVĚŘIT: kategorie ochrany]" in out and "[OVĚŘIT: termín]" in out
    assert "==>" not in out and "[[" not in out


def test_clean_version_drops_only_contradiction_marks():
    out = vs.apply_variant(SRC, "clean")
    assert "rozpor" not in out
    assert "Stavba stojí 12 m od lesa." in out          # the more probable value stays
    assert "[OVĚŘIT: kategorie ochrany]" in out and "[OVĚŘIT: termín]" in out


def test_plain_version_has_no_marks_and_uses_the_plain_wording():
    out = vs.apply_variant(SRC, "plain")
    assert "OVĚŘIT" not in out and "[" not in out
    assert "Zimní kontrola zatím neproběhla." in out
    assert "proběhla [" not in out
    assert "Druh je chráněn." in out                    # no space left before the full stop


def test_plain_version_fills_empty_table_cells_and_drops_empty_list_items():
    src = "| Investor | [OVĚŘIT: doplnit investora] |\n| Obec | Lhota |\n- [OVĚŘIT: doplnit něco]\n- skutečná položka\n"
    out = vs.apply_variant(src, "plain")
    assert f"| Investor | {vs.MISSING} |" in out
    assert "| Obec | Lhota |" in out
    assert "- skutečná položka" in out and "doplnit" not in out
    assert out.count("\n-") == 1


def test_override_may_have_an_empty_plain_part():
    out = vs.apply_variant("A. [[Věta s chybou [OVĚŘIT: x] ==> ]]B.", "plain")
    assert "Věta" not in out and "OVĚŘIT" not in out


def test_source_problems_are_detected():
    assert vs.problems_in_source("ok [[a [OVĚŘIT: x] ==> b]] ok") == []
    assert any("contains a mark" in p for p in vs.problems_in_source("[[a ==> b [OVĚŘIT: x]]]"))
    assert any("nested" in p for p in vs.problems_in_source("[[a [[b ==> c]] ==> d]]"))
    assert any("stray" in p for p in vs.problems_in_source("text ==> text"))
    assert any("stray" in p for p in vs.problems_in_source("[[ unfinished"))


def test_counters():
    assert vs.count_overrides(SRC) == 1
    assert vs.count_cell_marks("| a | [OVĚŘIT: doplnit x] |\n| b | text [OVĚŘIT: y] |") == 1


def test_variant_file_names():
    assert vs.variant_name("bp", "marked") == "bp-s-rozpory.docx"
    assert vs.variant_name("bp", "clean") == "bp-bez-rozporu.docx"
    assert vs.variant_name(None, "plain") == "posudek-cisty-text.docx"
    assert cx.variant_name("kr", "plain") == "kr-cisty-text.docx"


# ------------------------------------------------------------------ contradictions.py helpers
def test_strip_marks_leaves_other_marks():
    t = "Vzdálenost 12 m [OVĚŘIT: rozpor – A vs B] a [OVĚŘIT: jiný bod]."
    assert cx.strip_marks(t) == "Vzdálenost 12 m a [OVĚŘIT: jiný bod]."


def test_entry_short_form_is_normalised():
    e = cx.normalize(["  Výška oplocení  ", "PD 1,8 m; výkres 1,5 m", ["bp"]])
    assert e["title"] == "Výška oplocení" and e["sources"].startswith("PD") and e["docs"] == ["bp"]
    assert cx.normalize({"title": "x"})["docs"] is None


def test_applies_rules():
    assert cx.applies({"docs": None}, "bp")          # default: every document
    assert cx.applies({"docs": ["bp"]}, "bp")
    assert not cx.applies({"docs": ["kr"]}, "bp")
    assert not cx.applies({"docs": []}, "bp")        # [] = none
    assert cx.applies({"docs": ["kr"]}, None)        # a case without document ids


def test_missing_fields_and_rejected_values():
    full = {"title": "t", "sources": "s", "used": "u", "why_used": "w", "cause": "c", "resolve": "r", "not_in_text": ["1,8 m"]}
    assert cx.missing_fields(full) == []
    assert set(cx.missing_fields({"title": "t", "sources": " "})) == {"sources", "used", "why_used", "cause", "resolve"}
    cfg = {"contradictions": [full, {**full, "title": "other", "docs": ["kr"], "not_in_text": ["9 m"]}]}
    assert cx.items_with_rejected(cfg, "bp") == [{"title": "t", "not_in_text": ["1,8 m"]}]
