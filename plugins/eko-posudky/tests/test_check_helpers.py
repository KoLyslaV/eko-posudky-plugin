"""Pure helpers behind `eko.py check` and the list of points to verify."""
import json

import pytest

import check
import check_coverage as cov
import overeni as ov


# ------------------------------------------------------------------ competitor name must never reach a document
@pytest.mark.parametrize("text", [
    "Data pocházejí z ATI Fusion.", "ATI_Fusion", "ATI-Fusion export", "podle exportu Fusionu", "ATI Fusionem",
    "AQUA TERRA INOVA s.r.o.", "Aqua-Terra", "aquaterrainova.com", "Fu\u200bsion", "ATI\u00adFusion", "A\u2060TI Fusion",
])
def test_competitor_name_is_found(text):
    assert check._competitor_hits(text), text


@pytest.mark.parametrize("text", [
    "Lokalita leží u obce Vati.", "confusion of habitats", "Atilla", "vzdálenost 12 m od lesa",
    "Fúze dvou parcel", "Aquatic habitats", "terra firma",
])
def test_ordinary_text_is_not_flagged(text):
    assert check._competitor_hits(text) == [], text


# ------------------------------------------------------------------ soft coverage checks
def test_provisions_without_record():
    cfg = {"verified": [{"id": "a", "claim": "Povinnosti podle § 5 odst. 1 ZOPK", "where": "§ 5", "quote": "x"}]}
    text = "Podle § 5 ZOPK a § 56 ZOPK i § 56 ZOPK a § 67 odst. 2.\nDále § 83a."
    out = cov.provisions_without_record(cfg, text)
    assert out == ["§ 56 (2x)", "§ 67 (1x)", "§ 83a (1x)"]


def test_provision_regexp_ignores_references_to_numbered_acts():
    assert cov.PROVISION.findall("zákon č. 114/1992 Sb., § 12/4 a § 12 odst. 4") == ["12"]


def test_standards_without_record():
    cfg = {"verified": [{"id": "s", "claim": "SPPK A01 002 Ochrana dřevin", "where": "", "quote": ""}]}
    text = "Postup dle SPPK A01 002 a SPPK A02 001.\nVýpočet dle ČSN 83 9061.\nJinde ČSN 83 9021 [OVĚŘIT: číslo normy]."
    assert cov.standards_without_record(cfg, text) == ["SPPK A02 001", "ČSN 83 9061"]


def test_numbers_without_source(tmp_path):
    (tmp_path / "work").mkdir()
    (tmp_path / "work" / "facts.json").write_text(json.dumps({"dist": 340, "plocha": 1.35, "les": 10.5}), encoding="utf-8")
    text = "Nejbližší prvek je 340 m daleko.\nParcela má 1,35 ha.\nPrvek je 512 m daleko.\nDo lesa je 10,5 m.\nPlot má 3 m.\nKrátce 4,2 km."
    out = cov.numbers_without_source(tmp_path, text)
    assert "512 m" in out                           # appears in no data file
    assert not any(x.startswith(("340", "1,35", "10,5", "3 m")) for x in out)     # known values and values below 20 m are skipped
    assert "4,2 km" in out
    # a number inside a marked sentence is the biologist's to confirm, not a finding
    assert cov.numbers_without_source(tmp_path, "Prvek je 777 m daleko [OVĚŘIT: vzdálenost].") == []


def test_numbers_without_source_is_silent_without_data(tmp_path):
    assert cov.numbers_without_source(tmp_path, "Prvek je 512 m daleko.") == []


# ------------------------------------------------------------------ matching marks to entries of case.yaml -> verify
ITEMS = ov.entries({"verify": [
    {"title": "Obecný", "match": "§", "why_unknown": "a", "where_to_find": "b", "in_plain": "c"},
    {"title": "Číslo paragrafu", "match": ["číslo § 56", "Paragraf"], "why_unknown": "a", "where_to_find": "b", "in_plain": "c"},
]})


def test_reasons_skip_contradictions_and_keep_bare_marks():
    assert ov.reasons("a [OVĚŘIT: jedna] b [OVĚŘIT: rozpor – x vs y] c [OVĚŘIT] d [OVĚŘIT: dvě]") == ["jedna", "", "dvě"]


def test_most_specific_entry_wins():
    assert ov.owner_of("ověřit číslo § 56 ZOPK", ITEMS)["title"] == "Číslo paragrafu"
    assert ov.owner_of("nějaký § jinde", ITEMS)["title"] == "Obecný"
    assert ov.owner_of("PARAGRAF 67", ITEMS)["title"] == "Číslo paragrafu"        # case and diacritics are ignored
    assert ov.owner_of("nic společného", ITEMS) is None


def test_builtin_entry_covers_missing_identification_data():
    assert ov.owner_of("doplnit investora", ITEMS)["_auto"] is True


def test_cover_reports_unmatched_and_bare_marks():
    texts = ["[OVĚŘIT: číslo § 56] [OVĚŘIT: neznámý důvod] [OVĚŘIT: neznámý důvod]", "[OVĚŘIT] [OVĚŘIT: doplnit IČO]"]
    unmatched, bare, count = ov.cover(texts, ITEMS)
    assert unmatched == ["neznámý důvod"]          # de-duplicated
    assert bare == [""]
    assert count == {"Číslo paragrafu": 1, ov.AUTO["title"]: 1}


def test_entry_validation():
    e = ov.entries({"verify": [{"title": "t", "match": "x"}]})[0]
    assert e["match"] == ["x"]
    assert set(ov.missing_fields(e)) == {"why_unknown", "where_to_find", "in_plain"}
    assert "match" in ov.missing_fields(ov.entries({"verify": [{"title": "t"}]})[0])
