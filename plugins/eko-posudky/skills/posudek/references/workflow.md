# Workflow in detail

`EKO` below = `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/eko.py"`. A case lives in the user's working folder
(for example `./posudky/<case>/`), never inside the plugin.

## 0. Setup (once per computer, then per case)

1. `EKO doctor` – Python packages, LibreOffice (PDF and page numbers in the table of contents), poppler, network
   hosts. Missing LibreOffice/poppler only means no PDF and a table of contents that Word must refresh (F9).
   Blocked hosts (typically `mapy.geology.cz`, `*.npu.cz`): note them; the affected chapters are marked
   `[OVĚŘIT]` (the layer could not be queried), never filled from another tool's export and never invented.
2. Author profile (identity printed on the identification page and in the data on the author, not on the title page): `EKO profile` shows it; if missing, ask the user for
   name, address, IČO and authorisation (number of the § 67 decision) and save it with
   `EKO profile --jmeno "..." --adresa "..." --ico "..." --autorizace "..."`. It is stored once in
   `~/.eko-posudky/zpracovatel.yaml` and copied into each new case.
3. `EKO new-case <folder> --name "<název záměru>" --docs bp,kr` (types: `bp`, `kr`, `par67`; see document-types.md)
   creates `case.yaml` with the required outline of each document, plus `inputs/`, `work/`, `content/`, `out/`.
   Ask the user to put (or point to) the client's files into `inputs/`: project documentation (PD) as PDF in
   `inputs/pd/`, photographs in `inputs/photos/`, ATI Fusion exports in `inputs/fusion/`, NDOP/GBIF exports in
   `inputs/occurrence/`, the authority's request and earlier decisions wherever they are (read them in place).

## 1. Intake – read everything, then fill `case.yaml`

Read every input file completely enough to extract: what is built (objects, dimensions, heights, areas,
parcels, roads, utilities, demolitions, felling, terrain works, lighting, fencing), the investor/designer/client,
the proceeding and the authority's exact requirements (a numbered list in the request – each becomes a row that
the document answers), earlier decisions of AOPK/KÚ with their file numbers and dates, field-work facts (who,
when, which seasons, what was seen, species lists, tree measurements, photo list and captions).
PDF text: `pdftotext -layout file.pdf -` if poppler exists, otherwise the Read tool on the PDF. Photographs:
view them to write a true caption; do not describe what you cannot see. Voice notes or field notes of the
biologist are the primary source for observations: transcribe species exactly as named and mark doubtful ones
with `?` in the Czech name.

Earlier drafts, studies and Fusion exports are sources of project facts, photographs and the authority's quoted
requirements – cite them as such (`podle dřívějšího konceptu`), never copy their wording. Photographs inside a Word
file: `EKO media <docx> <dir>` extracts them in order with the nearest captions; look at each one before you caption
it, and take dates only from captions or notes (Word images carry no EXIF).

Write `case.yaml` following [case-yaml.md](case-yaml.md) (edit it with the Edit tool; re-dumping it with a YAML
library loses the template's comments). Enter each fact once, with its source in a comment or
in the text field. Unknown stays empty and becomes a line in `known_gaps`. Decide the documents (see
[document-types.md](document-types.md)): the authority's request names them ("biologické posouzení", "hodnocení vlivu
na krajinný ráz", "hodnocení podle § 67"). One case can hold several documents that share one analysis.

Compare the numbers of an ATI Fusion export with your own data (NDOP query, ÚSES distance, forest edge, visibility,
field dates, investor name): its filled chapters are not reused as text, figures or numbers. The document carries your own measurement
and its primary source; the difference goes to `contradictions` (review notes only). A number you cannot re-measure is left out or
marked `[OVĚŘIT]`.
Compare sources while you read (dates of the visit, investor name, distances, heights, areas, protection
zones, the numbers in the authority's request versus the drawings): every disagreement goes to `contradictions`.

## 2. Collect – public data, live

    EKO collect <case> --parcely "Název k. ú.: 123/4, st. 56" [--parcely "Jiné k. ú.: 7/1"] \
        --vyska 8.4 --okruh 2000 [--krajina] --nazev "<záměr>"

Parcel notation is `k.ú.: číslo, číslo` (building plots `st. 1346`). It writes `inputs/geodata/` (data.json,
podklady.md and chranene_zajmy.md with ready-made paragraphs and the protected-interests list, three maps,
zamer_parcely.geojson), `work/proximity.json`, `inputs/kultura/` (visibility maps and masks, with `--vyska`) and
with `--krajina` the relief and ZABAGED landscape features within 3 km (use it for landscape-character documents).
The queries take several minutes (geodata ~1 min, visibility/relief/landscape features ~10 more); run them once,
in the background (`nohup python3 ... collect ... > work/collect.log 2>&1 &`) and poll `inputs/geodata/` and the log
(each stage prints a line). The last line is `[eko] collect finished …`; `WITH PROBLEMS: …` lists unavailable layers, skipped parcels or failed stages, and only a failed stage gives exit code 3 (the cause is printed above; unavailable layers are listed in `inputs/geodata/podklady.md` and become `[OVĚŘIT]`); fix the cause or continue and say so. `--okruh` is the radius for protected interests, `--vis-okruh` the radius of the
visibility analysis (default 3000 m with `--krajina`, otherwise `--okruh`); state the radius you used. If the real footprint of the works is smaller than the
parcels (usual), draw it from the PD situation as GeoJSON in S-JTSK (EPSG:5514) into
`inputs/geodata/zamer_obrys.geojson` and run `EKO proximity <case> <case>/inputs/geodata/zamer_obrys.geojson`
so that the distances in the text are measured from the real footprint. `proximity` measures the union of all
features of the file (several buildings = one footprint) but only five layers (natural biotopes, streams, water bodies,
wetlands, forest); ÚSES, EVL and protected areas stay measured from the parcel boundary – say so in the text.
Georeferencing a situation drawing (when no CAD/GIS file exists): view the drawing and pick 2–4 points whose real
S-JTSK coordinates you know (corners of the parcel polygon: `EKO georef <case> --vertices` lists them as `v0..vN`; a
building of known size gives scale). Then
`EKO georef <case> --image <drawing.png> --anchors "px,py=v3; px,py=v7; px,py=-612345,-1054321" --polygon "px,py px,py ..." [--line "px,py ..."] [--buffer 2]`
(repeat `--polygon` per building) writes `inputs/geodata/zamer_obrys.geojson` and `work/georef-check.png` (parcels projected back onto the
drawing – look at it; green = RÚIAN parcels, blue = footprint, red = anchors). Two anchors fit a similarity transform, three or more a least-squares
affine; the printed RMS above 3 m means a wrong anchor. State the accuracy (about ±5 m) in the text and in `known_gaps`; never present it as surveyed.
Read `podklady.md` and
`chranene_zajmy.md`: they show what the data says about protected areas, Natura 2000, ÚSES, VKP, biotopes.

Occurrence data, NDOP: the plugin downloads the export itself when the user has an ISOP account: `EKO ndop <case>` (or `collect --ndop`).
The cadastral areas come from the parcels; add neighbouring ones with `--ku "Název k. ú."` (the query by cadastral area, not by polygon, is the
reference). The user signs in ONCE: `EKO ndop <case> --login` opens a browser window, they type their ISOP name and password there themselves
(tick "Trvale přihlásit"); the sign-in stays in a separate browser profile `~/.eko-posudky/ndop-profile` plus the session cookie file `~/.eko-posudky/ndop-profile-session.json` (mode 600, as sensitive as a password: never copy it into a case, a log or git; delete it to sign out). **Never ask for, accept in the chat or write
down a password**; the plugin never sees it. Exit code 4 = not signed in, 5 = portal unreachable: this never stops the assessment – tell the user
what is missing, continue with `--gbif` or mark occurrence data `[OVĚŘIT]`, and use any export file the user supplies. What the export contains depends on the
account (public access hides specially protected species and higher Red-List categories; full access needs a contract with AOPK ČR), so say which
level was used or that it is unknown. Data licence CC BY-SA 4.0: cite "NDOP, AOPK ČR, dotaz <date>". Live-tested on the owner's computer on 2026-12-29 (login window, 847 records for one cadastral area, all category queries); if the portal layout changed and the step fails, use the manual export (Filtr nálezových dat → export). Every CSV in `inputs/occurrence/` is read: a summary (`latin,cesky,kategorie,pocet,posledni`) and/or a record-level portal export (`id,latin,cesky,lokalizace,od,do,autor,kategorie`; aggregated per species, only taxa with a protection/Red-List category are kept, `records_total` is computed). Check the species list against the portal. If the user has an NDOP summary table (Markdown, one row per species)
run `EKO ndop-import <case> <file.md>` (writes `inputs/occurrence/ndop.csv`; the total of records is in the file's
header line → `occurrence.records_total`). Without an NDOP export add `--gbif` to `collect` (records within 1,5 km →
`inputs/occurrence/gbif.csv`, then `occurrence.source: gbif`). GBIF includes
herbarium specimens and citizen-science records that NDOP exports lack: treat them as indications, name the
source, and check the Red List status of each species you rely on in a source you opened.

## 3. Analyse

    EKO analyze <case>

Read `work/gaps.md`, `work/facts.json` (skim the keys), `work/snippets.json` (the tables you will embed) and, for
landscape documents, `work/kr_candidates.md`. Then resolve what is resolvable:
- empty or stale `occurrence.relation` entries (each protected species the data names needs the biologist's
  relation to the site: fits the habitat on the plot yes/possible/no, and one sentence why),
- landscape features: choose from `kr_candidates.md` and write `kr-ratings.yaml` (see case-yaml.md),
- anything the generic step does not produce (a special table, a tree specification for the felling permit,
  a comparison of variants): put it in `<case>/analyze_extra.py` with
  `def extend(case, cfg, facts, snippets, figures, gaps)`; it appends to the same three outputs.
Re-run `analyze` after every change of `case.yaml`. Inspect the maps and the visibility figure (open the PNGs).

## 4. Synthesise – write the chapters

One Markdown file per top-level chapter in `content/<doc_id>/`, named `01-…md`, `02-…md` (alphabetical order is
document order). Follow the chapter list and the content requirements of the document type in
[document-types.md](document-types.md), the style in [writing-rules.md](writing-rules.md), the markup in
[case-yaml.md](case-yaml.md#chapter-markup). Write chapter by chapter; after each chapter reread it against the
facts. Impacts, measures and the verdict are written last of the biology chapters but planned first: decide the
list of interests and the measure list from the data before writing any prose, so that every impact row points to
a measure and every measure answers an impact or a requirement of the authority.

## 5. Build and check

    EKO build <case> <doc_id>      # content -> out/<doc_id>.docx (+ .pdf, TOC page numbers cached)
    EKO check <case> <doc_id>      # structure, placeholders, measures, declared distances -> out/review-notes-<doc_id>.md

Fix every hard failure. Then look at the PDF (convert pages with `pdftoppm -r 60 -png`): title page, a page with a
wide table (columns must not break words), a page with a figure, the measures chapter, the last page. Fix layout
problems in the content (shorter table cells, smaller figure keys) rather than by hand-editing the DOCX.

## 6. Hand over

Copy the final DOCX/PDF and the review notes to where the user wants them (default `out/`). Tell the user, in
Czech: documents and page counts, the verdicts (with the conditions they depend on), the number of `[OVĚŘIT]`
points and the three to five that matter most, contradictions between sources, the missing inputs that would
change the result most (typically: spring/summer survey, PD for the permit, visualisations), and that the
paragraph numbers must be confirmed in the current wording of the law.

## Typical pitfalls (seen on real cases)

- ATI Fusion's NDOP query can return 0 records while a query by cadastral area returns thousands: use both,
  explain the difference, never write "no records" because one query was empty.
- Distances from the parcel boundary overstate the risk to a neighbouring meadow when the footprint is a corner
  of a large parcel; and understate it when the PD footprint was guessed. State the reference.
- The protective belt of a forest and the distance to the forest edge differ between legislation years and
  between drawings and law (30 m vs 50 m); quote the rule and the date, flag the drawing.
- Field-visit dates differ between Fusion, photo metadata and the biologist's notes: use the photo-documented
  dates and flag it.
- A felling permit needs the stem circumference at 130 cm; a measured diameter is converted (π·d) and marked "cca".
- Authority requirements are a checklist: put them in `vyzva_pozadavky` so that a table maps each requirement to
  the chapter that answers it.
