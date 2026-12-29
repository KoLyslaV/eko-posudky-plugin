# Phases 3–4: analyse, then write the chapters

`EKO` = `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/eko.py"`.

## 3. Analyse

    EKO analyze <case>

Read `work/gaps.md`, skim the keys of `work/facts.json`, read `work/snippets.json` (the tables you will embed) and, for landscape documents, `work/kr_candidates.md`. Then resolve what is resolvable:

- every protected species the data names needs an `occurrence.relation` entry: does the plot fit its habitat (yes, possible, no) and one sentence why. The key is the exact Latin string of the export (no prefix matching);
- landscape features: choose from `kr_candidates.md` and write `kr-ratings.yaml` (format in `case-yaml.md`; the rating rule is in `types/kr.md`);
- anything the generic step does not produce (a special table, a tree specification for the felling permit, a comparison of variants) goes into `<case>/analyze_extra.py` with
  `def extend(case, cfg, facts, snippets, figures, gaps)`, which appends to the same three outputs. The file is code that runs on the user's computer: write it yourself, and read any existing one before the first `analyze`.

Re-run `analyze` after every change of `case.yaml`; `gaps.md` is regenerated for all documents of the case, so ignore gaps that belong to another document. Open the maps and the visibility figure.
Resolve each `[DOPLNIT …]` that `collect` left in `podklady.md` or `chranene_zajmy.md` before you use text from them.

## 4. Synthesise: write the chapters

One Markdown file per top-level chapter in `content/<doc_id>/`, named `01-…md`, `02-…md` (alphabetical order is document order). Follow the chapter list and content requirements of the document type
(`types/<type>.md`), the style and the evidence rules (`writing-rules.md`), the legal basis (`legal-basis.md`) and the markup (`chapter-markup.md`).

1. **Plan before prose.** From the data decide the list of protected interests, the impact grades and the measure list. Every impact row then points to a measure, and every measure answers an impact or a requirement of the authority
   (`impact-measures.md`). This is what prevents measures that solve nothing and impacts without measures.
2. **Write chapter by chapter**, in outline order; impacts, measures and the verdict come last among the biology chapters but follow the plan. After each chapter reread it against `facts.json` and `case.yaml`.
3. **Chapters without input** state the absence in one sentence with `[OVĚŘIT: bez podkladů]` (with a `verify` entry whose `match` contains "bez podkladů"); a consultation, variant, survey or decision that the inputs do not hold is never described.
4. **Sister documents** share numbers, measures and the verdict: change one, reread the other.
5. **Self-review before `build`:** every number appears in the facts or inputs (grep a few distances); every measure referenced exists and every impact row above grade 0 points to one; the verdict says the same in the summary,
   the impact table, the conclusion and the first page; no sentence of another case (names, dates, species, places) is left; every contradiction has its inline `[OVĚŘIT: rozpor …]` and a complete `contradictions` entry (used value and why, cause, how to settle it); the running text states one value per fact; every `[OVĚŘIT]` has its `verify` entry, and each place where deleting the mark would break the sentence or overstate it carries its plain wording `[[ … ==> … ]]`.
