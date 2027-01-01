"""Shared setup of the plugin tests.

The scripts are plain modules in ../scripts (they add their own folder to sys.path when launched by eko.py, which
runs them with `python -I`). Tests import them directly, so the folders are put on sys.path here.
Nothing in this suite needs a network, an ISOP account or private case data: fixtures are small invented cases.

Run (from the repository root, about 15 s; needs the plugin requirements plus pytest):
    python3 -m pip install -r plugins/eko-posudky/requirements.txt pytest
    python3 -m pytest plugins/eko-posudky/tests -p no:cacheprovider          # add  -m "not slow"  to skip the LibreOffice build
`-p no:cacheprovider` keeps .pytest_cache out of the plugin folder (the prompt-index check lists every file there).
"""
import json
import os
import sys
import tempfile
from pathlib import Path

import pytest

PLUGIN = Path(__file__).resolve().parent.parent
SCRIPTS = PLUGIN / "scripts"

# sources.py reads EKO_HOME at import time (cache of laws, venv): never let a test touch the real ~/.eko-posudky
os.environ["EKO_HOME"] = tempfile.mkdtemp(prefix="eko-test-home-")
for p in (SCRIPTS, SCRIPTS / "collect"):
    sys.path.insert(0, str(p))


@pytest.fixture(scope="session")
def plugin_root() -> Path:
    return PLUGIN


def pytest_configure(config):
    config.addinivalue_line("markers", "slow: builds real DOCX files (LibreOffice is used when installed); deselect with -m 'not slow'")


# ------------------------------------------------------------------ a small invented case (Lhota, a barn to be demolished)
OUTLINE = ["A. Úvod a cíle průzkumů", "B.4 Výsledky průzkumu", "D.2 Navržená opatření", "D.3 Závěr a důvody pro vydání souhlasu, popřípadě výjimky"]

CHAPTERS = {
    "01-a.md": """# A. Úvod a cíle průzkumů

Posudek hodnotí demolici stodoly na parcele 123/4 v k. ú. Lhota. Parcely záměru přehledně shrnuje Tabulka {tab:parcely}.

Tabulka: Parcely záměru {#parcely}
{{s.tab_parcely}}

Obrázek: lokalizace | Poloha záměru
""",
    "02-b4.md": """# B.4 Výsledky průzkumu

Stodola stojí 12 m od okraje lesa. [OVĚŘIT: rozpor – PD uvádí 12 m, výkres C03 uvádí 9 m]

Kategorie ochrany zjištěného druhu je třeba potvrdit. [OVĚŘIT: kategorie ochrany ještěrky obecné]

[[Zimní kontrola proběhla [OVĚŘIT: termín zimní kontroly] ==> Zimní kontrola zatím neproběhla, závěr je proto předběžný.]]
""",
    "03-d2.md": """# D.2 Navržená opatření

O1 – Demolice mimo hnízdní období. Práce se provedou od září do února.

O2 – Ekologický dozor. Dozor provede biolog před zahájením prací.
""",
    "04-d3.md": """# D.3 Závěr a důvody pro vydání souhlasu, popřípadě výjimky

Záměr je akceptovatelný za podmínky dodržení opatření O1 a O2.
""",
}


def make_case(root: Path, chapters: dict | None = None, **cfg_changes) -> Path:
    """Scaffold with the plugin's own `new-case`, fill case.yaml and the geodata of an invented site, run `analyze`. No network."""
    import eko
    import yaml
    from PIL import Image

    case = root / "lhota"
    assert eko.new_case([str(case), "--name", "Stodola Lhota", "--docs", "bp"]) == 0
    cfg = yaml.safe_load((case / "case.yaml").read_text(encoding="utf-8"))
    cfg["analysis_date"] = "1. 1. 2027"
    cfg["zamer"].update({"objednatel": "Obec Lhota", "investor": "Obec Lhota", "projektant": "Projekt s.r.o.", "popis": "Demolice zemědělské stodoly."})
    cfg["rizeni"].update({"organ": "AOPK ČR", "vyzva": "SR/0123/2026"})
    cfg["teren"].update({"person": "J. Novák", "date": "14. 10. 2026", "visits": [{"date": "14. 10. 2026", "what": "pochůzka", "season": "podzim"}]})
    cfg["zpracovatel"] = {"jmeno": "Ing. Testovací Biolog", "adresa": "Lhota 1", "ico": "12345678", "autorizace": "č. j. TEST/1"}
    cfg["documents"]["bp"].update({"outline": OUTLINE, "date": "leden 2027"})
    cfg["contradictions"] = [{"title": "Vzdálenost stodoly od lesa: 12 m vs 9 m", "marker": "výkres C03", "sources": "PD: 12 m; výkres C03: 9 m", "used": "12 m",
                              "why_used": "PD je závazný podklad", "cause": "výkres je starší", "resolve": "zeptat se projektanta", "docs": ["bp"], "not_in_text": ["9 m"]}]
    cfg["verify"] = [
        {"title": "Kategorie ochrany", "match": ["kategorie ochrany"], "why_unknown": "export z NDOP chybí", "where_to_find": "NDOP po přihlášení do ISOP",
         "in_plain": "Kategorie ochrany není doložena.", "docs": ["bp"]},
        {"title": "Termín zimní kontroly", "match": ["termín zimní"], "why_unknown": "kontrola nebyla naplánována", "where_to_find": "objednatel",
         "in_plain": "Zimní kontrola zatím neproběhla.", "docs": ["bp"], "plain_contains": ["Zimní kontrola zatím neproběhla"]},
    ]
    cfg["known_gaps"] = ["chybí export z NDOP"]
    cfg.update(cfg_changes)
    (case / "case.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False, width=200), encoding="utf-8")
    (case / "inputs" / "geodata" / "data.json").write_text(json.dumps({
        "parcely": [{"ku": "Lhota", "parcela": "123/4", "vymera_m2": 1350, "druh": "orná půda", "vyuziti": ""}],
        "bioregion": [{"BIOREG": "1.1", "NAZEV": "Testovský"}], "biochora": [{"BIOCHORA": "1Xy", "NAZEV_BI": "Testovská "}]}, ensure_ascii=False), encoding="utf-8")
    Image.new("RGB", (400, 300), (200, 220, 200)).save(case / "inputs" / "geodata" / "mapa_lokalizace.png")
    import analyze_base
    analyze_base.main(case)
    folder = case / "content" / "bp"
    folder.mkdir(parents=True, exist_ok=True)
    for name, text in (chapters or CHAPTERS).items():
        (folder / name).write_text(text, encoding="utf-8")
    return case


@pytest.fixture(scope="session")
def built_case(tmp_path_factory):
    """A case built once (three versions + both lists). LibreOffice is switched off: the DOCX files are complete, only the PDFs and the cached page numbers are missing."""
    import build_docx
    root = tmp_path_factory.mktemp("case")
    case = make_case(root)
    orig = build_docx.soffice_bin
    build_docx.soffice_bin = lambda: None
    try:
        build_docx.main(case, "bp")
    finally:
        build_docx.soffice_bin = orig
    return case


@pytest.fixture
def case_copy(built_case, tmp_path):
    """A private copy of the built case that a test may damage."""
    import shutil
    dst = tmp_path / "lhota"
    shutil.copytree(built_case, dst)
    return dst
