# Phase 2: collect public data, live

`EKO` = `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/eko.py"`.

## Collect

    EKO collect <case> --parcely "Název k. ú.: 123/4, st. 56" [--parcely "Jiné k. ú.: 7/1"] \
        --vyska 8.4 --okruh 2000 [--krajina] --nazev "<záměr>"

Parcel notation is `k. ú.: číslo, číslo` (building plots `st. 1346`). The text comes from documents: pass it in single quotes and refuse anything containing `$`, a backtick, `\`, `;` or `|`. It writes `inputs/geodata/` (`data.json`, `podklady.md`, `chranene_zajmy.md` with ready-made paragraphs and the
list of protected interests, three maps, `zamer_parcely.geojson`), `work/proximity.json`, and with `--vyska` `inputs/kultura/` (visibility maps and masks); with `--krajina` also the relief and the
ZABAGED landscape features within 3 km (use it for landscape-character documents). `--okruh` is the radius for protected interests (default 2 km, Natura 2000 10 km), `--vis-okruh` the radius of the
visibility analysis (3000 m with `--krajina`, otherwise `--okruh`): state the radius you used.

Run `collect` once in the background and read the log until it ends (a log that has not grown for 15 minutes is shown to the user and noted in `known_gaps`; analysis never starts on a half-written `data.json`):

    cd <case> && nohup python3 "${CLAUDE_PLUGIN_ROOT}/scripts/eko.py" collect ... > work/collect.log 2>&1 &

Each stage prints a line; the last line is `[eko] collect finished …`. `WITH PROBLEMS: …` lists unavailable layers and skipped parcels (exit 0); a failed stage gives exit 3 and its cause is printed above.
Unavailable layers are listed in `inputs/geodata/podklady.md` and become `[OVĚŘIT]`; copy every listed problem into `known_gaps`. Parcels missing from RÚIAN (merged or renumbered since the
documentation) are skipped and listed: verify them in the cadastre and say so in `known_gaps`.
`collect` takes 10–15 minutes (the sources answer slowly; an assistant command is cut off after 10 minutes), which is why it runs in the background.

`podklady.md` and `chranene_zajmy.md` may hold `[DOPLNIT …]` placeholders: resolve each before text from those files goes into a chapter (`check` fails on them).

## Public sources read by procedure

`collect` also runs three procedures of the skill `dohledani-zdroju` (a miss is listed under "source not obtained", never a failed stage):
`usop` (decrees of nature parks and protected areas within 3 km, from the regional gazette), `zup` (the zoning plan in force for the municipality: register entry, then the plan documents) and, with `--krajina`, `archiv` (archive orthophotos of the site).
Read what they stored (`eko.py sources <case>`), then use it: a plan or decree that is stored is quoted with `find` and recorded in `verified`; one that is not (a decree older than the electronic gazette, a municipal site that refused) goes to `verify` with what was tried.
For measures look up the care standard with `eko.py sppk list` / `eko.py sppk <code> --case <case>` (e.g. A01002 protection of woody plants during construction). `eko.py probe` shows which sources answer on this computer.
In a landscape-character document view the archive orthophotos (`inputs/archiv/prehled.jpg`, the single years) and state what changed in the landscape from what you see; heritage elements come from `inputs/kultura/kultura.md` (distances, made by `collect`) and `inputs/kultura/pamatky.md` (the NPÚ list of monuments of the municipality, `eko.py pamatky`).

## Footprint and distances

If the real footprint of the works is smaller than the parcels (usual), draw it from the PD situation as GeoJSON in S-JTSK (EPSG:5514) into `inputs/geodata/zamer_obrys.geojson` and run
`EKO proximity <case> <case>/inputs/geodata/zamer_obrys.geojson`, so the distances in the text start at the real footprint. `proximity` measures the union of all features of the file
(several buildings, one footprint) against five layers only: natural biotopes, streams, water bodies, wetlands, forest. ÚSES, EVL and protected areas stay measured from the parcel boundary: say so in the text.
Visibility from `collect` uses the parcels, not the footprint; a landscape document says so.

**Georeferencing a situation drawing** (when no CAD/GIS file exists). View the drawing and pick 2–4 points whose S-JTSK coordinates you know (corners of the parcel polygon: `EKO georef <case> --vertices`
lists them as `v0..vN`; a building of known size gives the scale). Then

    EKO georef <case> --image <drawing.png> --anchors "px,py=v3; px,py=v7; px,py=-612345,-1054321" --polygon "px,py px,py ..." [--line "px,py ..."] [--buffer 2]

(repeat `--polygon` per building) writes `inputs/geodata/zamer_obrys.geojson` and `work/georef-check.png` (parcels projected back onto the drawing: green = RÚIAN parcels, blue = footprint, red = anchors; look at it).
Two anchors fit a similarity transform, three or more a least-squares affine; an RMS above 3 m means a wrong anchor. State the accuracy (about ±5 m) in the text and in `known_gaps`; never present it as surveyed.
Read `podklady.md` and `chranene_zajmy.md`: they show what the data say about protected areas, Natura 2000, ÚSES, VKP and biotopes.

## Occurrence data (NDOP, GBIF)

The plugin downloads the NDOP export itself when the user has an ISOP account: `EKO ndop <case>` (or `collect --ndop`). Cadastral areas come from the parcels; add neighbours with `--ku "Název k. ú."`.
The query by cadastral area, not by polygon, is the reference.

- **Sign-in.** The user signs in in the browser window at every download: `EKO ndop <case>` opens a window and they type their ISOP name and password there (tick "Trvale přihlásit"); the download then continues in the same run. A run without the window is not part of the procedure: after a sign-in it was sent back to the login page. The sign-in is kept in the separate browser profile
  `~/.eko-posudky/ndop-profile` and the cookie file `~/.eko-posudky/ndop-profile-session.json`, which is as sensitive as a password: never copy it into a case, log or git, and delete it to sign out.
  Invariant 9 applies: no password in the chat, none written down.
- **Exit codes.** 4 = not signed in (window closed or the 5 minutes ran out), 5 = portal unreachable or its form changed, 6 = a category filter did not apply; any other failure (for example a changed portal layout) is handled the same way. None stops the assessment: tell the user what is missing, continue with `--gbif` or mark occurrence data `[OVĚŘIT]`, and use any export file the user supplies
  (portal: Filtr nálezových dat → export; put the CSV into `inputs/occurrence/`).
- **Categories.** Since 1. 1. 2027 the portal filters species by protection category I/II/III (decree 320/2026 Sb.); the former KO/SO/O filters are gone. `ndop.py` checks that every filter exists and that a category query really narrowed the result; a changed form or a filter that did not apply ends the run with exit 5 or 6 and no export. Older exports carry KO/SO/O: `analyze` notes it in `gaps.md` and the two systems are never converted by hand.
- **What the export holds** depends on the account (public access hides specially protected species and higher Red-List categories; full access needs a contract with AOPK ČR): say which level was used, or that it is unknown.
  Licence CC BY-SA 4.0: cite "NDOP, AOPK ČR, dotaz <date of the query>".
- **Reading it.** Every CSV in `inputs/occurrence/` is read: a summary (`latin,cesky,kategorie,pocet,posledni`) and/or a record-level portal export (`id,latin,cesky,lokalizace,od,do,autor,kategorie`; aggregated per species, only taxa with a
  protection or Red-List category are kept, `records_total` is computed). Check the species list against the portal. An NDOP summary table in Markdown goes through `EKO ndop-import <case> <file.md>`
  (writes `inputs/occurrence/ndop.csv`; the total of records in its header line becomes `occurrence.records_total`).
- **GBIF.** Without an NDOP export add `--gbif` to `collect` (records within 1,5 km → `inputs/occurrence/gbif.csv`, then `occurrence.source: gbif`). GBIF includes herbarium specimens and citizen-science records that NDOP exports lack:
  treat them as indications, name the source, and check the Red-List category of each species you rely on in a source you opened.
