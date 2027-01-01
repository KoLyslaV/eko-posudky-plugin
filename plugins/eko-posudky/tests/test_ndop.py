"""NDOP handling: import of the summary table, aggregation of portal exports, the 2027 categories I/II/III and the portal-form guards.

No network and no browser: the portal page is replaced by a tiny fake that knows which checkboxes exist.
"""
import csv
import datetime as dt

import pytest

import analyze_base as ab
import ndop
import ndop_import

SUMMARY_MD = """# NDOP – Lhota, 2016–2026 (dotaz 1. 1. 2027)

Pozitivních nálezů: 187. Kategorie ochrany: vyhl. č. 320/2026 Sb. (I/II/III), Červený seznam (CR/EN/VU/NT).

| Druh | Kategorie | Nálezů | Lokalizace (NDOP) | Poslední nález, autor |
|-|-|-|-|-|
| ještěrka obecná (*Lacerta agilis*) | II, NT | 4 | louka u lesa; remíz | 6.6.2026, Novák J. |
| střevlík zlatitý (*Carabus auratus*) | III | 1 | pole | 4.3.2017, Svoboda P. |
| řádek bez latinského jména | I | 1 | x | y |
"""


def read_csv(p):
    return list(csv.DictReader(open(p, encoding="utf-8")))


# ------------------------------------------------------------------ ndop_import
def test_import_converts_summary_table(tmp_path, capsys):
    src, out = tmp_path / "ndop.md", tmp_path / "ndop.csv"
    src.write_text(SUMMARY_MD, encoding="utf-8")
    ndop_import.main(src, out)
    rows = read_csv(out)
    assert [r["latin"] for r in rows] == ["Lacerta agilis", "Carabus auratus"]      # the row without a Latin name is skipped
    assert rows[0] == {"latin": "Lacerta agilis", "cesky": "ještěrka obecná", "kategorie": "II,NT", "pocet": "4",
                       "lokalizace": "louka u lesa; remíz", "posledni": "6.6.2026, Novák J."}
    assert "total records in file: 187" in capsys.readouterr().out


# ------------------------------------------------------------------ analyze_base.load_ndop
def write_csv(path, header, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


REC_HEAD = ["id", "latin", "cesky", "lokalizace", "od", "do", "autor", "kategorie"]


def test_records_are_aggregated_per_species(tmp_path):
    f = tmp_path / "ndop_vse.csv"
    write_csv(f, REC_HEAD, [
        [1, "Lacerta agilis", "ještěrka obecná", "a", "4.3.2017", "", "x", "II,NT"],
        [2, "Lacerta agilis", "ještěrka obecná", "b", "22.3.2025 11:02", "", "x", "II,NT"],
        [3, "Bubo bubo", "výr velký", "c", "1.1.2020", "", "y", "I"],
        [4, "Solidago canadensis", "zlatobýl kanadský", "d", "1.1.2020", "", "y", "BL"],       # only an invasive-species list: not significant
        [5, "Poa annua", "lipnice roční", "e", "1.1.2020", "", "y", ""],                       # no category: not significant
    ])
    gaps = []
    species, n = ab.load_ndop([f], gaps)
    by = {r["latin"]: r for r in species}
    assert n == 5 and set(by) == {"Lacerta agilis", "Bubo bubo"}
    assert by["Lacerta agilis"]["pocet"] == "2"
    assert by["Lacerta agilis"]["posledni"] == "22. 3. 2025"        # compared as dates, not as text ("4.3.2017" > "22.3.2025" as strings)
    assert by["Bubo bubo"]["kategorie"] == "I"
    assert any("aggregated from 5 records" in g for g in gaps)


def test_a_summary_row_keeps_its_categories_but_gets_the_recomputed_last_date(tmp_path):
    summ, rec = tmp_path / "ndop.csv", tmp_path / "ndop_vse.csv"
    write_csv(summ, ["latin", "cesky", "kategorie", "pocet", "lokalizace", "posledni"],
              [["Lacerta agilis", "ještěrka obecná", "II,NT", "9", "x", "1.1.2010"]])
    write_csv(rec, REC_HEAD, [[1, "Lacerta agilis", "ještěrka obecná", "a", "5.5.2024", "", "x", "III"]])
    species, _ = ab.load_ndop([summ, rec], [])
    assert len(species) == 1 and species[0]["kategorie"] == "II,NT" and species[0]["pocet"] == "9" and species[0]["posledni"] == "5. 5. 2024"


def test_file_without_latin_column_is_skipped_with_a_gap(tmp_path):
    f = tmp_path / "bad.csv"
    write_csv(f, ["druh", "kat"], [["a", "I"]])
    gaps = []
    assert ab.load_ndop([f], gaps) == ([], 0)
    assert any("bad.csv" in g for g in gaps)


# ------------------------------------------------------------------ categories (decree 320/2026 Sb. vs the repealed 395/1992 Sb.)
def occurrence_gaps(tmp_path, categories):
    (tmp_path / "inputs" / "occurrence").mkdir(parents=True)
    write_csv(tmp_path / "inputs" / "occurrence" / "ndop.csv", ["latin", "cesky", "kategorie", "pocet", "lokalizace", "posledni"],
              [[f"Species {i}", f"druh {i}", c, "1", "x", "1.1.2020"] for i, c in enumerate(categories)])
    gaps, facts, snip = [], {}, {}
    ab.occurrence_block(tmp_path, {}, {"source": "ndop"}, {}, facts, snip, gaps)
    return gaps, facts, snip


def test_new_categories_are_accepted_without_a_warning_about_the_old_ones(tmp_path):
    gaps, facts, snip = occurrence_gaps(tmp_path, ["I", "II,NT", "III", "CR"])
    assert facts["occurrence"]["protected_species"] == 3           # CR alone is a Red List category, not legal protection
    assert not any("KO/SO/O" in g and "mixes" in g for g in gaps)
    assert not any("old categories" in g for g in gaps)
    assert "II, NT" in snip["tab_occurrence"]


def test_old_categories_are_flagged_and_not_converted(tmp_path):
    gaps, facts, _ = occurrence_gaps(tmp_path, ["KO", "SO,VU", "O"])
    assert facts["occurrence"]["protected_species"] == 3
    assert any("old categories KO/SO/O" in g and "do not convert" in g for g in gaps)


def test_mixed_old_and_new_categories_are_flagged(tmp_path):
    gaps, _, _ = occurrence_gaps(tmp_path, ["KO", "II"])
    assert any("mixes the old categories" in g for g in gaps)


def test_missing_source_is_an_error(tmp_path):
    (tmp_path / "inputs" / "occurrence").mkdir(parents=True)
    (tmp_path / "inputs" / "occurrence" / "x.csv").write_text("latin\n", encoding="utf-8")
    with pytest.raises(SystemExit):
        ab.occurrence_block(tmp_path, {}, {}, {}, {}, {}, [])


def test_species_without_relation_are_listed_as_a_gap(tmp_path):
    gaps, _, _ = occurrence_gaps(tmp_path, ["II"])
    assert any("occurrence.relation" in g and "Species 0" in g for g in gaps)


# ------------------------------------------------------------------ the portal script (ndop.py)
def test_category_filters_match_the_2027_portal():
    names = dict(ndop.KAT)
    assert [names[k] for k in ndop.LEGAL] == ["rfZchdI", "rfZchdII", "rfZchdIII"]
    assert not {"rfKO", "rfSO", "rfO"} & {n for _, n in ndop.KAT + ndop.NEPUV}      # filters of the repealed decree 395/1992 Sb.
    assert {k for k, _ in ndop.KAT} == {"I", "II", "III", "CR", "EN", "VU", "NT"}


class FakePage:
    """Just enough of a Playwright page: checkboxes by name, a record of what was (un)checked."""
    def __init__(self, names, checked=()):
        self.state = {n: n in checked for n in names}

    def locator(self, sel):
        name = sel.split("name=")[1].rstrip("]")
        page = self

        class Loc:
            def count(self):
                return 1 if name in page.state else 0

            def is_checked(self):
                return page.state[name]

            def uncheck(self):
                page.state[name] = False
        return Loc()

    def evaluate(self, js):
        return sorted(self.state)

    def check(self, sel):
        name = sel.split("name=")[1].rstrip("]")
        self.state[name] = True


def test_missing_filter_stops_the_run_instead_of_returning_everything():
    page = FakePage(["rfCcsCR", "rfKO"])
    with pytest.raises(RuntimeError) as e:
        ndop.check_form(page, ["rfZchdI", "rfCcsCR"])
    assert "rfZchdI" in str(e.value) and "rfKO" in str(e.value)        # names what is missing and what the portal offers


def test_filters_are_reset_before_the_wanted_one_is_checked():
    all_names = [n for _, n in ndop.KAT + ndop.NEPUV]
    page = FakePage(all_names, checked={"rfZchdI", "rfBL"})             # the portal remembers the last filter
    ndop.set_filters(page, all_names, ("rfZchdII",))
    assert [n for n, v in page.state.items() if v] == ["rfZchdII"]


def test_last_finding_is_found_by_date_not_by_text():
    finds = [{"od": "4.3.2017"}, {"od": "22.3.2025 11:02"}, {"od": "bez data"}]
    assert ndop._last(finds)["od"] == "22.3.2025 11:02"
    assert ndop._date("bez data") == dt.date.min
    assert ndop._date(" 5. 6. 2020 ") == dt.date(2020, 6, 5)


def test_row_parsing():
    td = ["", "64284128", "", "", "Lacerta agilis|ještěrka obecná", "louka", "4.3.2017", "5.3.2017", "Novák"]
    assert ndop.parse(td) == {"id": "64284128", "latin": "Lacerta agilis", "cesky": "ještěrka obecná", "lokalizace": "louka",
                              "od": "4.3.2017", "do": "5.3.2017", "autor": "Novák"}
