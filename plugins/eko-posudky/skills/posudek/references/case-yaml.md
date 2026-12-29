# case.yaml, data contract and chapter markup

The template with all keys is `case.template.yaml` (copied by `new-case`). This page explains the keys that are not
obvious, what `analyze` produces from them, and the markup the chapter files use.

## Keys

- `analysis_date` – date of the live data queries (printed in source lines). Use the real date.
- `zamer` – `nazev`, `objednatel`, `investor`, `projektant`, `popis`, `objekty` (table rows
  `[objekt, rozměry, výška, zastavěná plocha m², obestavěný prostor m³, poznámka]`). Title page and tables use these.
- `rizeni` – authority, kind of proceeding, request number/date. `teren` – who/when/which seasons, `photos`
  (`key: {file, caption, source}`; `file` is relative to `inputs/photos/`). Captions state what the picture shows
  and from where; no photograph is described that you have not looked at.
- `zpracovatel` – from the author profile.
- `documents` – one entry per document: `kind` (title-page label, e.g. "Biologické posouzení"), `subject`, `short`
  (running header), `date`, `status` (yellow line on the title page; keep "pracovní verze k revizi"), `outline`
  (headings that must exist – `check` compares; copy from the document type), optional `ident` (list of
  `[label, value]` for the identification page), `abbr`, `authors`, `title_lines`.
- `flora`, `fauna` – species list rows `[český název, latinsky, status, poznámka]`; status is `KO`/`SO`/`O` (decree
  395/1992 Sb.), Red List category, `invazní`, or `-`. Only species that were OBSERVED. `dreviny.druhy` rows
  `[český název, latinsky, poznámka]`; `dreviny.stromy` rows `{c, druh, prumer, obvod, pozn}` (one per tree to be
  felled or protected; `obvod` is the circumference at 130 cm).
- `occurrence` – occurrence data block:

      occurrence:
        source: ndop | gbif          # ndop: csv columns latin, cesky, kategorie, pocet, posledni
        glob: "*.csv"                # optional; default: every CSV in inputs/occurrence (summary and record-level files are merged)
        query_date: "11. 12. 2026"
        area: "k. ú. A, k. ú. B, 2016–2026"
        records_total: 6044          # number of records the NDOP query reported
        src: "NDOP, AOPK ČR, dotaz ..."
        radius_m: 1500               # gbif: records within this distance count
        status: {"Thymelaea passerina": "EN (Grulich 2017)"}     # gbif: protection / Red List per taxon prefix, each verified
        cs: {"Thymelaea passerina": "lýkovec vonný"}               # gbif: Czech names
        relation:                    # the biologist's judgement per species the text discusses
          "Triturus cristatus": {fit: possible, relation: "one sentence: why the species could or could not use the plot"}
  `fit` is `yes`, `possible` or `no`. A protected NDOP species without a `relation` entry is reported as a gap.
- `fusion` – `{doc_id: "inputs/fusion/export.docx"}`: the export is parsed; its empty chapters are listed in
  `gaps.md` (these are the chapters you must write). Its figures and numbers are not reused.
- `documents.<id>.theme` (or `document.theme`) – visual theme applied after the build: `herbar` (default), `zapisnik`, `mapa` or `none`.
- `drawings` – PDF pages from the PD turned into figures. `figures` – any other image under `inputs/`.
- `kr` – `height_m` (ridge height used for visibility), `viewpoints` (rows `{id, label, ref: <feature id>, type}`).
- `parcely_role` – what the PD does on each parcel (column in `tab_parcely`).
- `vyzva_pozadavky` – `[{txt: "requirement as worded by the authority", kap: "chapter that answers it", doc: bp}]`; `doc` optional.
  `tab_vyzva` lists all; `tab_vyzva_<doc>` lists the entries of that document (plus those without `doc`).
- `contradictions` – `[["title", "what the sources say; which value the text uses"]]`. `known_gaps` – strings.
- `checks` – `distances: [{layer: les|toky|vod_plochy|mokrady|biotopy|biotopy_natural, rank: 0, label: "9 m", docs: [bp]}]`
  (the stated distance must equal the measured one and appear in the text) and `must_contain: [{text, docs}]`
  (sentences that must be present, e.g. the verdict).
- `biotopes_max_dist_m` (default 150) limits `tab_biotopy` to natural biotopes within that distance plus whatever lies on the plot.
- `dreviny.stromy[].obvod`: give the plain number (`79`); the table prefixes "cca". Text values (`"nezměřeno"`) are printed as they are.
- `documents.<id>.abbr` (list of `[zkratka, význam]`) replaces the default abbreviation list, which is generic: override it
  with the abbreviations the text really uses. `authors` (list of lines) replaces the default author block, which prints
  `teren.person`; set it when the field worker is not the signing author. `title_lines` and `ident` replace the default
  title-page and identification lines. Captions: write them without a final full stop (the source is appended after "; ").
- `collect --okruh` = radius of protected interests (default 2 km, Natura 2000 10 km); `--vis-okruh` = visibility radius.

## kr-ratings.yaml (landscape-character documents)

      A1: {ref: "vzchu:0", rating: [zásadní, význačný, pozitivní, 3]}          # data feature, resolved from work/kr_candidates.md
      B1: {label: "Nejbližší obytné domy", ref: "kp:domy:0", rating: [doplňující, běžný, neutrální, 2]}
      C1: {label: "Silnice II/429", dist_m: 2400, dir: "J", rating: [...]}      # feature not in the data: give distance and direction
      A10: {label: "Zájmové území", ref: site, rating: [...]}
  `rating` = [význam (zásadní/spoluurčující/doplňující), cennost (jedinečný/význačný/běžný), projev (pozitivní/neutrální/negativní),
  míra vlivu 1–6 (1 pozitivní, 2 žádný, 3 slabý, 4 středně silný, 5 silný, 6 stírající)]. Prefix ids by
  characteristic: A natural, B cultural and historical, C visual/technical. Optional keys per feature:
  `base_existing: <grade>` (against the existing structure), `with_measures: <grade>` (after K1–Kn); give grades as 1–6. `ref` values: `vzchu:i`, `mzchu:i`, `evl:i`, `uses:i`,
  `pp:i`, `migrace:i`, `biotop:i`, `kp:<layer>:i`, `site`.

## What `analyze` produces (the data contract for chapter files)

`{{f.path}}` reads `work/facts.json`, `{{s.name}}` reads `work/snippets.json`. Filters: `|cz` (Czech number),
`|km` (metres to "1,2 km"/"340 m"), `|join`, `|len`, `|bullets`.

Facts (present when the input exists): `site{ku, parcely, vymera_m2, druhy}`, `klima{kod, nazev, teplota, srazky}`,
`bio{bioregion, biochora, ppv, fyto}`, `geomorf{...}`, `relief`, `vis` (visibility totals: relief/vegetation km² and
% of the circle), `vis_pasma`, `zonace`, `vzchu`, `mzchu`, `evl`, `po`, `pp`, `pstromy`, `obojz`, `migrace`, `uses`
(each with `dist_m`, `dir`), `none_within{jeskyne, vkp_reg, ...}` (True = nothing in the radius), `prox{footprint_m2,
radius_m, layers{biotopy, biotopy_natural, toky, vod_plochy, mokrady, les}}` (rows with `dist_m`, `dir`, `name`, `code`),
`biotopy_site`, `biotopy_natural`, `flora`, `fauna`, `stromy`, `occurrence`, `kr_znaky{n, by_rating, max_rating, calc}`,
`fusion_empty`, `case` (your `case.yaml` blocks). Read `facts.json` once to see the exact keys of this case.

Snippets (Markdown pipe tables, embed with a caption line above): `tab_parcely`, `tab_uses`, `tab_zajmy`, `tab_biotopy`,
`tab_flora`, `tab_fauna`, `tab_dreviny`, `tab_stromy`, `tab_objekty`, `tab_vyzva`, `tab_occurrence`,
`tab_occurrence_other`/`tab_occurrence_close`, `tab_relief`, `tab_vis_pasma`, `tab_znaky`, `tab_pohledy`. Figures: `lokalizace`,
`ortofoto`, `chranena_uzemi`, `viditelnost`, `biotopy`, `uses`, `pozemky`, `kultura` (own maps from `inputs/maps`), your photo/drawing keys.

## Chapter markup

Chapter files use a small Markdown subset (`build_docx.py`):

    # 1. Heading           ## 1.1 Heading        ### 1.1.1 Heading        (numbers are part of the text)
    Plain paragraph text. **bold**, *italic* (use *latin names*), [OVĚŘIT: what and who confirms] (yellow in the DOCX)
    - bullet item
    Tabulka: Caption text {#id}          the pipe table on the next lines gets this caption, numbered by appearance
    | header | header |
    |-|-|
    | cell | cell |
    {{s.tab_zajmy}}                      a ready-made table (put the "Tabulka:" caption line above it)
    Obrázek: viditelnost | optional own caption     figure from work/figures.json
    Fotky: foto1, foto2, foto3, foto4    two-column gallery of photographs with numbered captions
    see {tab:id} and {fig:key}           cross references, resolved to the numbers
    O1 – Název opatření. Text.          measure paragraph: letter+number, en dash, name, full stop (O for biology, K for landscape)

Heading numbers: the same numbering as the document type's outline. The title page, identification, table of
contents, abbreviations, author data, list of figures and list of tables are generated by `build`; do not write them.
A table's first column must not hold long text (columns never get narrower than the longest word, so long words
and narrow columns break the page layout).

## Cross references and table ids (build)

- `{tab:id}` and `{fig:key}` are replaced by the BARE NUMBER: write the word yourself, "Tabulka {tab:v-kriteria}", "Obrázek {fig:mapa}".
- A table id is the `{#id}` at the end of its `Tabulka:` caption; letters, digits, `_` and `-` are allowed. `check` fails on any `{#`, `{tab:` or `{fig:` left in the document.
- The list of abbreviations contains only default abbreviations that occur in the text; set `documents.<id>.abbr` (list of `[abbr, meaning]`) to replace it.
- If some parcels from the project documentation are not in RÚIAN (merged or renumbered), `collect` skips them, lists them in `inputs/geodata/podklady.md` and
  prints a warning; verify them in the cadastre and say so in `known_gaps`. The `[DOPLNIT …]` placeholders `collect` may write into `podklady.md` and
  `chranene_zajmy.md` must be resolved before text from those files goes into a chapter (`check` fails on them).

