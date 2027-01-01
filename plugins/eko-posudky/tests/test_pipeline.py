"""The whole deterministic pipeline on an invented case: new-case -> analyze -> build (3 versions + 2 lists) -> check.

This is what the real-case runs exercise, without the network, NDOP or private data. Each test that damages the case works on a copy.
"""
import re
import shutil
import subprocess

import pytest
from docx import Document

import check
import versions as vs


def text_of(path):
    d = Document(str(path))
    return "\n".join(p.text for p in d.paragraphs) + "\n" + "\n".join(c.text for t in d.tables for r in t.rows for c in r.cells)


def test_build_writes_three_versions_and_two_lists(built_case):
    out = built_case / "out"
    for name in ("bp-s-rozpory.docx", "bp-bez-rozporu.docx", "bp-cisty-text.docx", "rozpory.docx", "overeni.docx"):
        assert (out / name).stat().st_size > 5000, name


def test_versions_differ_exactly_where_they_should(built_case):
    out = built_case / "out"
    marked, clean, plain = (text_of(out / f"bp-{n}.docx") for n in ("s-rozpory", "bez-rozporu", "cisty-text"))
    assert "[OVĚŘIT: rozpor" in marked and "[OVĚŘIT: rozpor" not in clean and "OVĚŘIT" not in plain
    assert "[OVĚŘIT: kategorie ochrany" in clean and "[OVĚŘIT: termín zimní kontroly]" in marked
    assert "Zimní kontrola zatím neproběhla, závěr je proto předběžný." in plain
    assert "Zimní kontrola proběhla" in marked and "Zimní kontrola proběhla" not in plain
    for t in (marked, clean, plain):
        assert "k revizi autorizovanou osobou" in t          # the draft marker is on every version


def test_tables_figures_and_measures_come_through(built_case):
    t = text_of(built_case / "out" / "bp-s-rozpory.docx")
    assert "123/4" in t and "orná půda" in t                  # snippet table from the geodata
    assert "Tabulka 1" in t                                   # {tab:parcely} resolved to a number
    assert "{tab:" not in t and "{{" not in t and "{#" not in t
    assert re.search(r"^O1 – ", t, re.M) and re.search(r"^O2 – ", t, re.M)
    assert len(Document(str(built_case / "out" / "bp-s-rozpory.docx")).inline_shapes) == 1


def test_lists_name_what_they_should(built_case):
    roz, ove = text_of(built_case / "out" / "rozpory.docx"), text_of(built_case / "out" / "overeni.docx")
    assert "12 m vs 9 m" in roz and "zeptat se projektanta" in roz
    assert "Kategorie ochrany" in ove and "NDOP po přihlášení do ISOP" in ove and "Termín zimní kontroly" in ove


def test_check_passes_on_a_complete_case(built_case, capsys):
    assert check.main(built_case, "bp") == 0, capsys.readouterr().out
    out = capsys.readouterr().out
    assert "all hard checks passed" in out
    assert (built_case / "out" / "review-notes-bp.md").exists()


# ------------------------------------------------------------------ the gate must actually stop what it promises to stop
def run_check(case, capsys):
    rc = check.main(case, "bp")
    return rc, capsys.readouterr().out


def rebuild(case):
    import build_docx
    orig = build_docx.soffice_bin
    build_docx.soffice_bin = lambda: None
    try:
        build_docx.main(case, "bp")
    finally:
        build_docx.soffice_bin = orig


def chapter(case, name, old, new):
    f = case / "content" / "bp" / name
    t = f.read_text(encoding="utf-8")
    assert old in t
    f.write_text(t.replace(old, new), encoding="utf-8")


@pytest.mark.parametrize("name", ["ATI Fusion", "ATI_Fusion", "Fusionu", "AQUA TERRA INOVA"])
def test_check_fails_when_the_competitor_is_named(case_copy, capsys, name):
    chapter(case_copy, "03-d2.md", "Dozor provede biolog", f"Dozor podle {name} provede biolog")
    rebuild(case_copy)
    rc, out = run_check(case_copy, capsys)
    assert rc == 1 and "names the competitor tool" in out


def test_check_fails_when_a_chapter_is_missing(case_copy, capsys):
    (case_copy / "content" / "bp" / "04-d3.md").unlink()
    rebuild(case_copy)
    rc, out = run_check(case_copy, capsys)
    assert rc == 1 and "chapters missing vs reference outline" in out and "D.3" in out


def test_check_fails_on_an_empty_chapter(case_copy, capsys):
    (case_copy / "content" / "bp" / "03-d2.md").write_text("# D.2 Navržená opatření\n", encoding="utf-8")
    chapter(case_copy, "04-d3.md", "opatření O1 a O2", "opatření")
    rebuild(case_copy)
    rc, out = run_check(case_copy, capsys)
    assert rc == 1 and "empty chapter: D.2" in out


def test_check_fails_on_an_undefined_measure(case_copy, capsys):
    chapter(case_copy, "04-d3.md", "opatření O1 a O2", "opatření O1, O2 a O7")
    rebuild(case_copy)
    rc, out = run_check(case_copy, capsys)
    assert rc == 1 and "measures used but not defined" in out and "O7" in out


def test_check_fails_on_a_gap_in_measure_numbering(case_copy, capsys):
    chapter(case_copy, "03-d2.md", "O2 – Ekologický dozor", "O3 – Ekologický dozor")
    chapter(case_copy, "04-d3.md", "O1 a O2", "O1 a O3")
    rebuild(case_copy)
    rc, out = run_check(case_copy, capsys)
    assert rc == 1 and "numbering" in out and "gaps" in out


def test_build_refuses_a_mark_without_a_verify_entry(case_copy):
    """The list of points to verify cannot be written while a mark has no entry: the biologist would not find it on the list."""
    chapter(case_copy, "02-b4.md", "Kategorie ochrany zjištěného druhu je třeba potvrdit.", "Kategorie ochrany zjištěného druhu je třeba potvrdit. [OVĚŘIT: původ fotografie]")
    with pytest.raises(SystemExit) as e:
        rebuild(case_copy)
    assert "marks without an entry" in str(e.value.code) and "původ fotografie" in str(e.value.code)


def test_check_fails_on_a_mark_without_a_verify_entry(case_copy, capsys):
    """Same defect found by `check` when the documents were built earlier and only the chapter was edited afterwards."""
    chapter(case_copy, "02-b4.md", "Kategorie ochrany zjištěného druhu je třeba potvrdit.", "Kategorie ochrany zjištěného druhu je třeba potvrdit. [OVĚŘIT: původ fotografie]")
    # write the marked version by hand: the build refuses, so patch the existing DOCX instead
    marked = case_copy / "out" / "bp-s-rozpory.docx"
    d = Document(str(marked))
    d.add_paragraph("Věta. [OVĚŘIT: původ fotografie]")
    d.save(str(marked))
    rc, out = run_check(case_copy, capsys)
    assert rc == 1 and "has no entry in case.yaml → verify" in out


def test_check_fails_on_an_unresolved_contradiction_value(case_copy, capsys):
    chapter(case_copy, "02-b4.md", "Stodola stojí 12 m od okraje lesa.", "Stodola stojí 9 m od okraje lesa.")
    rebuild(case_copy)
    rc, out = run_check(case_copy, capsys)
    assert rc == 1 and "rejected value" in out


def test_check_fails_when_a_contradiction_has_no_inline_mark(case_copy, capsys):
    chapter(case_copy, "02-b4.md", " [OVĚŘIT: rozpor – PD uvádí 12 m, výkres C03 uvádí 9 m]", "")
    rebuild(case_copy)
    rc, out = run_check(case_copy, capsys)
    assert rc == 1 and "has no inline [OVĚŘIT: rozpor" in out


def test_check_fails_when_facts_are_older_than_case_yaml(case_copy, capsys):
    import yaml
    p = case_copy / "case.yaml"
    cfg = yaml.safe_load(p.read_text(encoding="utf-8"))
    cfg["zamer"]["investor"] = "Jiný investor"
    p.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    rc, out = run_check(case_copy, capsys)
    assert rc == 1 and "facts.json was made from an older case.yaml" in out


def test_check_fails_on_a_distance_that_differs_from_the_measurement(case_copy, capsys):
    import json
    facts = json.loads((case_copy / "work" / "facts.json").read_text(encoding="utf-8"))
    facts["prox"] = {"footprint_m2": 96, "radius_m": 300, "layers": {"les": [{"dist_m": 10.5, "dir": "S"}]}}
    (case_copy / "work" / "facts.json").write_text(json.dumps(facts, ensure_ascii=False), encoding="utf-8")
    import yaml
    p = case_copy / "case.yaml"
    cfg = yaml.safe_load(p.read_text(encoding="utf-8"))
    cfg["checks"] = {"distances": [{"layer": "les", "rank": 0, "label": "12 m"}]}
    p.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    # keep facts.json consistent with case.yaml so only the distance check speaks
    facts["case"]["zamer"] = cfg["zamer"]
    (case_copy / "work" / "facts.json").write_text(json.dumps(facts, ensure_ascii=False), encoding="utf-8")
    rc, out = run_check(case_copy, capsys)
    assert rc == 1 and "distance 12 m != measured 10.5 m" in out


def test_check_fails_when_the_plain_version_has_a_leftover_mark(case_copy, capsys):
    plain = case_copy / "out" / "bp-cisty-text.docx"
    d = Document(str(plain))
    d.add_paragraph("Zbylá značka [OVĚŘIT: něco]")
    d.save(str(plain))
    rc, out = run_check(case_copy, capsys)
    assert rc == 1 and "still carries marks" in out


@pytest.mark.skipif(not (shutil.which("soffice") or shutil.which("libreoffice")) or not shutil.which("pdftotext"), reason="LibreOffice and poppler are not installed")
@pytest.mark.slow
def test_build_with_libreoffice_writes_pdfs_and_page_numbers(tmp_path):
    import conftest
    import build_docx
    case = conftest.make_case(tmp_path)
    build_docx.main(case, "bp")
    assert (case / "out" / "bp-cisty-text.pdf").stat().st_size > 5000
    assert check.main(case, "bp") == 0
