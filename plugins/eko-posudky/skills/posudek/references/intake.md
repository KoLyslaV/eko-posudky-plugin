# Phases 0–1: setup and intake

`EKO` = `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/eko.py"`. A case lives in the user's working folder (default `./posudky/<case>/`, or beside the
user's files), never inside the plugin. Inputs are read in place; copy into `inputs/` only what the build needs (photographs, maps, drawings).

## 0. Setup

1. `EKO doctor`, once per computer: Python packages, LibreOffice, poppler, network hosts. Missing LibreOffice or poppler means a DOCX without PDF
   and a table of contents that Word refreshes with F9. A blocked host (typically `mapy.geology.cz`, `*.npu.cz`) is noted; the facts that depend on
   it become `[OVĚŘIT]` and are never taken from another tool's export.
2. Author profile: `EKO profile` shows it. If it is missing, ask for name, address, IČO and authorisation (number of the § 67 decision) and save it with
   `EKO profile --jmeno "..." --adresa "..." --ico "..." --autorizace "..."` (stored once in `~/.eko-posudky/zpracovatel.yaml`, copied into each case;
   printed on the identification page and the author page, not on the title page).
3. `EKO new-case <folder> --name "<název záměru>" --docs bp,kr` (ids: `bp`, `kr`, `par67`). It creates `case.yaml` with the outline of each document, plus
   `inputs/ work/ content/ out/`. Project documentation (PD) PDFs belong in `inputs/pd/`, photographs in `inputs/photos/`, reference exports in `inputs/fusion/`,
   NDOP/GBIF files in `inputs/occurrence/`; the authority's request and earlier decisions are read where they lie.

## 1. Intake: read everything, then fill `case.yaml`

**What the folder may lack.** Before the first phase finishes, tell the user in one or two sentences what is missing and what it costs:

- no authority's request → chapter 10 (requirements and where they are answered) stays `[OVĚŘIT]` and the numbered requirements are unknown; ask for the letter once, then continue;
- no PD → dimensions, route, outfall, fencing, lighting, felling are `[OVĚŘIT: PD]`, never guessed;
- no field notes or visits → no species is a finding; say so in chapters B.4 and C and make the survey a measure;
- no web tools (WebSearch/WebFetch) → legal text and Red-List categories you cannot open stay `[OVĚŘIT]` and are listed for the biologist;
- no NDOP export → `EKO ndop <case>`; a browser window opens and the user signs in there at every download (tell them before you run it); exit 4 means they did not (window closed or time ran out): offer to run `EKO ndop <case>` again; otherwise use `--gbif` or `[OVĚŘIT]` (details in `collect.md`);
- no LibreOffice → DOCX without PDF and without table-of-contents page numbers.

**What to extract.** Read every input file well enough to take out (a file you cannot read, such as audio, a DWG or a scan without text, goes to `known_gaps` with its name; never report it as read or infer content from its name): what is built, demolished or felled (objects, dimensions, heights, areas, parcels, roads, utilities, terrain works,
lighting, fencing); investor, designer, client; the proceeding; the authority's exact numbered requirements (each becomes a row the document answers); earlier decisions of AOPK or the
building authority with file numbers and dates; field-work facts (who, when, which seasons, what was seen, species lists, tree measurements, photo list and captions).
PDF text: `pdftotext -layout file.pdf -` if poppler exists, otherwise the Read tool on the PDF. Look at every photograph before you caption it and describe only what you see; a species you
recognise in a photograph is `[OVĚŘIT]` until the biologist's notes name it. Dates come from captions and notes (Word images carry no EXIF).
Voice notes and field notes are the primary source for observations: transcribe species as named and mark doubtful ones with `?` after the Czech name.
Look at the situation drawing and the orthophoto for wet spots, ponds or features that no data layer holds.

**Earlier drafts and reference exports** supply project facts, photographs and the authority's quoted requirements; cite an earlier draft as `podle dřívějšího konceptu` only for facts you traced to a primary
document in it, and keep `[OVĚŘIT: originál]` where the original is missing. Never copy their wording. `EKO media <docx> <dir>` extracts the photographs of a Word file in order with their nearest captions.

**Compare sources while you read** (visit dates, investor name, distances, heights, areas, protection zones, numbers in the authority's request versus the drawings). Each disagreement between primary
documents becomes a `contradictions` entry (with the value you will use, why it is more probable, the cause and who can settle it) and an inline `[OVĚŘIT: rozpor – A vs B]` where the text uses the value (invariant 2). Numbers of a reference export (NDOP query, ÚSES distance,
forest edge, visibility, field dates, investor name) are compared with your own data: the document carries your own measurement and its primary source; the difference is a `known_gaps` line without the tool's name and value (invariant 2); a number you cannot re-measure is left out and the sentence says what is still to be measured (`[OVĚŘIT: změřit z <primární zdroj>]`).

**Writing `case.yaml`.** Follow `case-yaml.md`; change it with the Edit tool, one block at a time (a script that rewrites the whole file drops the comments and the sources noted in them). Enter each fact once with its source in a comment or the text field. Unknown stays empty
and becomes a line in `known_gaps`. Decide the documents from the authority's request ("biologické posouzení", "hodnocení vlivu na krajinný ráz", "hodnocení podle § 67"); one case can hold several documents that share one analysis.
Fill the title-page and identification fields (`objednatel`, `investor`, `projektant`, `teren.person`): a blank prints as a blank.

**Linear works** (sewer, water main, cable): give `collect` the parcels of the whole route, leave out `--vyska` unless a tall structure exists, draw the route as a LineString in `zamer_obrys.geojson`
(see `collect.md`, georeferencing) and check wet spots and biotopes along the line.

## Pitfalls seen on real cases

- A reference export's NDOP query returned 0 records where a query by cadastral area returned thousands: run both, explain the difference, never write "no records" because one query was empty.
- Distance from a parcel boundary overstates the risk when the footprint is a corner of a large parcel and understates it when the PD footprint was guessed: name the reference.
- The protective belt of a forest differs between drawings (50 m) and the law (§ 14 odst. 2 of 289/1995 Sb. says 30 m in the stored wording): quote the stored wording and its date, flag the drawing.
- Field-visit dates differ between sources, photo captions and the biologist's notes: use the photo-documented dates and flag the difference.
- A felling permit needs the stem circumference at 130 cm; a measured diameter is converted (π·d) and marked "cca" (the table adds "cca" itself: enter the plain number).
- The authority's requirements are a checklist: put them in `vyzva_pozadavky` so a table maps each requirement to the chapter that answers it.

File names from macOS or Word exports are often in decomposed Unicode (NFD): a name typed with its visible diacritics then "does not exist". Use a shell glob (`*.docx`) or list the folder with `python3 -c 'import os;print(os.listdir("."))'` and copy the names from there.
