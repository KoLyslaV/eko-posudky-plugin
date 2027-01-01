# case.yaml: the keys and `kr-ratings.yaml`

The template with all keys is `case.template.yaml` (copied by `new-case`). This page explains the keys that are not obvious. What `analyze` produces from them and the markup of the
chapter files are in `chapter-markup.md`.

## Keys

- `analysis_date` – date of the live data queries (printed in source lines): today's date from the system clock (`date`), format `d. m. rrrr`.
- `zamer` – `nazev`, `objednatel`, `investor`, `projektant`, `popis`, `objekty` (table rows
  `[objekt, rozměry, výška, zastavěná plocha m², obestavěný prostor m³, poznámka]`). Title page and tables use these.
- `rizeni` – authority, kind of proceeding, request number/date. `teren` – who/when/which seasons, `photos`
  (`key: {file, caption, source}`; `file` is relative to `inputs/photos/`). Captions state what the picture shows
  and from where; no photograph is described that you have not looked at.
- `zpracovatel` – from the author profile.
- `documents` – one entry per document: `kind` (title-page label, e.g. "Biologické posouzení"), `subject`, `short`
  (running header), `date`, `status` (optional; yellow draft line on the title page, default "Pracovní verze k revizi autorizovanou osobou". The draft marker is a plugin constant that `check` looks for in every version, so leave the line out or keep this wording), `outline`
  (headings that must exist – `check` compares; copy from the document type), optional `ident` (list of
  `[label, value]` for the identification page; a custom list replaces the automatic "Autorizace" row, so add your own row if you want one), `abbr`, `authors`, `title_lines`.
- `flora`, `fauna` – species list rows `[český název, latinsky, status, poznámka]`; status is the protection category `I`/`II`/`III` (decree 320/2026 Sb., from 1. 1. 2027) or, in an older document, `KO`/`SO`/`O` (decree
  395/1992 Sb.; never converted), Red List category, `invazní`, or `-`. Only species that were OBSERVED. `dreviny.druhy` rows
  `[český název, latinsky, poznámka]`; `dreviny.stromy` rows `{c, druh, prumer, obvod, pozn}` (one per tree to be
  felled or protected; `obvod` is the circumference at 130 cm).
- `occurrence` – occurrence data block:

      occurrence:
        source: ndop | gbif          # required (no default): `analyze` stops without it. ndop: csv columns latin, cesky, kategorie, pocet, posledni
        glob: "*.csv"                # optional; default: every CSV in inputs/occurrence (summary and record-level files are merged)
        query_date: "<d. m. rrrr>"         # the day the NDOP query was run (file header or portal), not today by default
        area: "k. ú. A, k. ú. B, 2016–2026"
        records_total: <n>           # number of records the NDOP query reported
        src: "NDOP, AOPK ČR, dotaz ..."
        radius_m: 1500               # gbif: records within this distance count
        status: {"Thymelaea passerina": "EN (Grulich 2017)"}     # gbif: protection / Red List per taxon prefix, each verified
        cs: {"Thymelaea passerina": "lýkovec vonný"}               # gbif: Czech names
        relation:                    # the biologist's judgement per species the text discusses
          "Triturus cristatus": {fit: possible, relation: "one sentence: why the species could or could not use the plot"}
  `fit` is `yes`, `possible` or `no`. A protected NDOP species without a `relation` entry is reported as a gap.
- `fusion` – `{doc_id: "inputs/fusion/export.docx"}`: a reference export (invariant 7 in `SKILL.md`). It is parsed; its empty chapters are listed in
  `gaps.md` (these are the chapters you write). Its figures and numbers are not reused; `check` compares the headings of the export with the document.
- `documents.<id>.process_note` (or `document.process_note`) – replaces the sentence on the "Údaje o zpracovateli" page about how the draft came about (marked and clean versions only). Default: generated from the sources the case really has (geodata, NDOP only with an NDOP export, GBIF, proximity, visibility).
- `documents.<id>.theme` (or `document.theme`) – visual theme applied after the build: `herbar` (default), `zapisnik`, `mapa` or `none`.
- `drawings` – PDF pages from the PD turned into figures. `figures` – any other image under `inputs/`.
- `kr` – `height_m` (ridge height used for visibility), `viewpoints` (rows `{id, label, ref: <feature id>, type}`).
- `parcely_role` – what the PD does on each parcel (column in `tab_parcely`).
- `vyzva_pozadavky` – `[{txt: "requirement as worded by the authority", kap: "chapter that answers it", doc: bp}]`; `doc` optional.
  `tab_vyzva` lists all; `tab_vyzva_<doc>` lists the entries of that document (plus those without `doc`).
- `contradictions` – one mapping per conflict between sources: `title`, `sources` (what each source says, with its place), `used` (the value the text uses), `why_used` (why it is the more probable one),
  `cause` (why the conflict arose), `resolve` (whom to ask and where to find the information: authority, designer, client, OLH, e-Sbírka, cadastre), optional `docs` (documents whose text uses either value; default all, `[]` = none)
  and optional `not_in_text` (strings the version without marks must not contain, e.g. the rejected value). The short form `[title, sources, [docs]]` still reads but lacks the fields the list needs, so `check` fails on it.
  `check` requires, in every document the entry concerns, an inline `[OVĚŘIT: rozpor – A vs B]` that shares a word or number with the title (one marker per entry; when two entries share a common word, add `marker: "<substring of its mark>"` and only that decides), and no rejected value in the version without marks.
  `build` writes the three versions and `out/rozpory.docx/.pdf` from these entries. `known_gaps` – strings.
- `verify` – one mapping per point to verify (every `[OVĚŘIT: reason]` mark that is not a contradiction): `title`, `match` (substrings of the marks it covers, case and diacritics ignored; the entry with the longest `match` string found in a mark owns it, so a generic entry cannot swallow a specific one),
  `why_unknown` (why we do not know it), `where_to_find` (whom to ask, which register or document), `in_plain` (how the plain version words it: the limit stated in ordinary words, or "the sentence stands true without the mark"),
  optional `docs`, `plain_contains` (strings the plain version must contain, i.e. the words by which it states the limit; `check` fails when `in_plain` describes a sentence that is not there), `not_in_plain` (strings the plain version must not contain, e.g. a guessed value) and `needs_access` (an access only the user can give, e.g. the ISOP/NDOP sign-in: the list then shows the point as kind "Přístup" with what the plugin needs from them; without it the point is kind "Člověk"). `where_to_find` also says what the plugin already tried. Group marks that share a cause into one entry (about 15–25 entries for 50–70 marks). A mark without an entry, a bare `[OVĚŘIT]` and an incomplete entry fail `check`;
  marks beginning `doplnit` (identification data) are covered by a built-in entry. `build` writes `out/overeni.docx/.pdf` from these entries.
- `verified` – what the plugin read in a public source (skill `dohledani-zdroju`): `id`, `claim` (what the text says because of it), `source` (an id of `inputs/sources/manifest.json`, written by `eko.py law` / `fetch`), `quote` (verbatim from the stored text, at least 25 characters; a shorter quote of at least 8 characters is accepted only when it occurs exactly once in the stored text, e.g. the date of a decree), optional `where`. `check` fails on a source that is not in the manifest, a stored copy whose checksum changed, or a quote not found in it, and on a `§ … ZOPK` citation that does not exist in the stored wording of the act; `out/overeni` ends with these records. `law_not_fetched: "<reason>"` replaces the stored wording only when the host was unreachable.
- `checks` – `distances: [{layer: les|toky|vod_plochy|mokrady|biotopy|biotopy_natural, rank: 0, label: "9 m", docs: [bp]}]` (`rank` counts the features of the layer from the nearest, 0-based, **including those on the plot itself at 0 m**; read the list in `work/facts.json` → `prox.layers.<layer>` before choosing it)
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
  `dir` (direction of a feature in words or letters) selects the sector in which the visibility of that feature is sampled; a missing or wrong `dir` silently gives a wrong class, and `–` samples a disc around the site.
  Features not listed in `kr_candidates.md` (the main road, monuments, dominants, streams, forest edge, memorial trees) are given as `label/dist_m/dir` with values from a source you name in the same line.
