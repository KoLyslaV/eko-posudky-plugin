---
name: dohledani-zdroju
description: "Dohledá na internetu a skutečně přečte veřejný zdroj, který posudek potřebuje (aktuální znění zákona nebo vyhlášky, kategorie ochrany druhu, předmět ochrany EVL, územní plán obce, standardy péče AOPK, údaje o parcelách), uloží kopii s adresou, datem a kontrolním součtem a zapíše doslovnou citaci do case.yaml → verified, kterou kontrola ověří. Ne pro údaje, které veřejně na internetu nejsou (terénní zjištění, názor orgánu, ČSN normy za licenci)."
when_to_use: "Použij, kdykoli bys chtěla do posudku napsat [OVĚŘIT] u věci, která má být veřejně dohledatelná: „znění § …“, „aktuální vyhláška“, „kategorie ochrany druhu“, „co říká územní plán“, „je lokalita v EVL“, „parametry opatření podle standardu AOPK“, „dohledej to na internetu a přečti“; také při zadání „zjisti znění zákona k datu …“."
argument-hint: "[co zjistit | cesta k případu]"
allowed-tools: Bash(python3 *) Bash(python *) Bash(pdftotext *) Read Write Edit Glob Grep WebSearch WebFetch
---

# Dohledání zdrojů (find it, read it, prove it)

A public source is never a point "to verify" for the user. You fetch it, read it, and record what you read so that the check can
repeat the reading. Talk to the user in Czech with full diacritics; code and file names are English.

    python3 "${CLAUDE_PLUGIN_ROOT}/scripts/eko.py" <command> ...

## The three kinds of unknown

Decide for every unknown, in this order:

1. **A public source answers it** → find it, store it, read it, quote it (steps below). It does not go to `verify`. The document states the fact as established, cited to the source and date.
2. **Only the user's own access answers it** (the ISOP/NDOP sign-in, a licence, a login) → ask for exactly that access, once, in the hand-over message, saying what it unlocks and the command to run (`eko.py ndop <case> --login`). Meanwhile the point stays in `verify` with `needs_access: "<what the plugin needs from you>"`. Never ask for a password in the chat.
3. **Only a person can answer it** (a field observation, an authority's unpublished view, a decision, a paid norm) → `verify` with whom to ask, how (e-mail, data box, phone) and what to send.

Write in `where_to_find` what you tried ("Zkoušeno: e-Sbírka otevřená data, územní plán obce – nenalezeno"), so nobody repeats it.

## Find, store, read, prove

0. **Check what you stored.** `fetch` prints the first words of the stored text: if they are not the document you meant (a search hit for another area), remove it at once with `eko.py sources <case> --remove <id>` (the files go to `inputs/sources/_removed/`) and never cite it. A decree found for a protected area must name that area in its title.
1. **Fetch with the scripts, not from memory.** `eko.py law <case> <act>` (laws, decrees), `eko.py redlist <case> "Latin name"` (Red List category), `eko.py fetch <case> <url> --id <label>` (`--id` is required; any public page or PDF; `eko.py links <url> --grep <text>` lists a page's downloads, WebSearch finds the page).
   The script stores the copy in `inputs/sources/` and writes address, time and SHA-256 to `manifest.json`. A page you only saw through a search snippet is not read.
2. **Read the part you rely on.** `eko.py find <case> <id> "<phrase>"` prints the passages; for a law `eko.py law <case> <act> --par 83a` prints the paragraph. Read the surrounding provision, not only the hit (an exemption may sit in the next paragraph).
3. **Record it** in `case.yaml → verified`: `id`, `claim` (what the text says because of it), `source` (the manifest id), `quote` (verbatim, at least 25 characters, from the stored text), optional `where`.
   `check` fails when the source is not in the manifest, the stored copy changed, or the quote is not in it. A quote you cannot find is a claim you did not read: go back to the source or write the point into `verify`.
4. **Claim no more than the quote shows.** The text may use a source only for what the quoted passage says: one letter of a paragraph does not support the whole paragraph, a page that lists a method does not support a description of its content, a Red List row supports its category and its group (Cévnaté rostliny, Obratlovci, Bezobratlí …: cite the list of that group; the edition year is in the volume PDF `…/publik_syst/files/rl_cevnate2017.pdf`, `rl_obratlovci2017.pdf`, `rl_bezobratli2017.pdf`, fetch it when you need to cite it). Record one `verified` entry per use if the passages differ. The independent reviewer checks this.
5. **Say which wording you rely on.** Acts are amended: the manifest records the effective-from date and lists later wordings already published (`future_wordings`). When one falls into the validity of the assessment, the text names both.

## What is checked live, and where

`eko.py probe` asks every source of `zdroje.yaml` a small real question on the computer it runs on and prints OK / BLOCKED / CHANGED / FAIL: run it first when a source misbehaves, and after a change of network. `zdroje.yaml` is the inventory (what an assessment takes from the internet, which command, which host, what was run live and where, what stays with a person). A source is "done" only when a real run worked; a described procedure that nobody ran is listed as not done.

## Where each kind of source is

| Need | Where | How | Status (2026-12-30) |
|---|---|---|---|
| Acts and decrees in the current or a dated wording (114/1992, 395/1992 annex II–IV species, 189/2013, 289/1995, 283/2021, 318/2013 list of EVL and their subjects) | e-Sbírka open data `opendata.eselpoint.gov.cz` (SPARQL), no key | `eko.py law <case> <act> [--date] [--par]`; `--standard` = the five common acts (collect does it); cache `~/.eko-posudky/cache`, refreshed after 3 days; `eko.py refresh` | works, tested live. `--date YYYY-MM-DD` stores that wording as `zakon-<n>-<year>-k-<date>`; `--standard` also stores the next published wording (`…-od-<date>`), and `check` notes a cited § that the later wording drops |
| The e-Sbírka REST API `api.e-sbirka.gov.cz` | needs an API key (a registration form sent by data box, decided in about 10 working days) | not used; the open data above carry the same wording | key not held |
| Parcels: number, area, land type, land use, geometry | RÚIAN (ČÚZK), already in `collect`; INSPIRE cadastral parcels WFS `services.cuzk.cz/wfs/inspire-cp-wfs.asp` (geometry only) | `eko.py collect` | works. Parcels missing in RÚIAN are merged or renumbered since the documentation: say so, do not invent |
| Ownership, encumbrances (not needed for an assessment) | the cadastre viewer `nahlizenidokn.cuzk.gov.cz` is a form for people with a bot check | not automated | not used |
| Protected areas, habitats, Natura 2000 geometry, ÚSES | AOPK layers `gis.nature.cz` | `eko.py collect` | works |
| Which species are specially protected and in which category | annex II–IV of 395/1992 in the stored law text | `eko.py find <case> zakon-395-1992 "<latin name>"` | works; a species absent from the annex is not specially protected under it |
| Red List category of a species (2017 national lists) | AOPK Red List portal `portal23.nature.cz/redlist` (species search); the volumes `…/publik_syst/files/rl_cevnate2017.pdf`, `rl_obratlovci2017.pdf` | `eko.py redlist <case> "Latin name" …` stores the result row as a source (`redlist-<name>`); quote the row in `verified`. Not listed = not on the list; say that, do not guess a category | works, tested (four species of a real case) |
| Subject of protection of a European site | decree 318/2013 (stored via `law`), AOPK site page | `eko.py law <case> 318/2013`, `eko.py find <case> zakon-318-2013 "<site name>"` | works |
| Care standards SPPK (what a measure should look like) | AOPK `aopk.gov.cz/web/cz/platne-standardy` (the list builds itself in the browser, so the plugin ships a catalogue of the 39 current standards, `data/sppk-catalog.json`) | `eko.py sppk list`; `eko.py sppk A01002 --case <case>` (Czech edition; `--en` English) stores the PDF as `sppk-a01002` and `find` searches it; `eko.py sppk refresh` rebuilds the catalogue | works, tested (A01 002 English, A02 005 Czech; refresh) |
| Zoning plan (územní plán) of the municipality | the register of the national portal `uzemniplanovani.gov.cz` (which plan is in force, its dates, the cadastral areas it covers, the address of the documentation) and the municipality's own site for the PDFs | `eko.py zup <case>` stores the register part; it then opens the documentation address and, when that fails or is protected, ordered fallback: the municipality's own site (`www.<name>.cz`, or `--web <page>`): finds the "územní plán" page and stores the text PDFs (drawings are only listed). Tested live on one municipality (its own site page "územní plán", consolidated wording after change no. 1, text PDF with searchable text). Some documents (e.g. the odůvodnění of a change) may exist only on the hosting site of the municipality. The NGÚP detail page has no second link and the metadata catalogue `metakatalog.uzemniplanovani.gov.cz` holds dataset metadata, not municipal PDFs (its API timed out). Some municipal sites (hosting sites on the Vismo CMS) refuse robots with a "protection against automated requests" page: do NOT work around it, `zup` says so; the person saves the **textová část/výrok** and **odůvodnění** PDFs in a browser and you store them with `eko.py fetch <case> file:///path/x.pdf --id zup-<name> --title "…"`, then `find` for ÚSES, biocentrum, biokoridor, VKP, the plot's zone. The zone of a parcel is NOT available from an open service: the NGÚP map service `mapy.gov.cz/server/rest/services/UPD` requires a token, and the downloadable vector data exist only for plans made in the unified standard (since 2024) | tested live; PDFs from a site that blocks robots are not fetched (a person saves them); never write "ÚP ověřen" without a `verified` record whose quote comes from the plan |
| Decree of a nature park or other regional regulation | Sbírka právních předpisů územních samosprávných celků `sbirkapp.gov.cz` (regional decrees since the electronic gazette); `eko.py law` for acts of the Collection of Laws | `eko.py usop <case>`: for every nature park and protected area within 3 km it searches the gazette by the stem of the name and stores the decree (PDF/Word with text copy). A national reserve or monument (NPR, NPP) is declared by a decree of the Ministry of the Environment in the Collection of Laws: `usop` says so; find the number by web search and store it with `eko.py law <case> <number>/<year>` (tested: the decree of a national nature monument, 8 kB, conditions quotable). A park set up before the electronic gazette (e.g. a nature park set up by a district office decree in 1996) is reported as "not in the gazette": a person asks the regional office | works live (a regional regulation of a small nature monument found and read); old decrees need a person |
| Monuments (NPÚ) | NPÚ open data of the Central List of Cultural Monuments (CSV, CC BY 4.0, monthly) `pamatkovykatalog.cz/opendata/npu_opendata_{KP,PR,PZ,OP}.csv`: catalogue number, name, address, municipality, cadastral area, register number (no coordinates). The catalogue web pages are a browser application with no public JSON API | `eko.py pamatky <case>` (selects by municipality and cadastral area, stores `inputs/kultura/pamatky.md` as source `pamatky-uskp`); distance to the site comes from `collect` (`kultura.py`, NPÚ geoportal) | works, tested live (a municipality with 2 monuments, none in the cadastral area of the site). Cite the data as „datový podklad: Národní památkový ústav, www.pamatkovykatalog.cz, datum aktualizace …, licence CC BY 4.0“ |
| Older imagery and old maps | ČÚZK archive orthophoto WMS (1998–2023); CENIA historical orthophoto of the 1950s, II. and III. military survey (WMS `gis.cenia.cz/mapcache/…`, CC BY 4.0) | `eko.py archiv <case>` stores one frame per year plus `1950s.jpg` (with the photo year from the CENIA WFS), `mapa-2vm.jpg`, `mapa-3vm.jpg` | works, tested live. Stabilní katastr and the 1930s–40s: no open service; scans are ordered from ÚAZK (`uazk.cuzk.gov.cz/badatelna`), the geoportal archive app needs a generated token: write them as not viewed |
| Method of the landscape-character assessment | MŽP, Metodický pokyn k § 12 odst. 4 ZOPK (Věstník MŽP 9/2017), `mzp.gov.cz`; AOPK page `aopk.gov.cz/krajinny-raz` (Míchal et al. 1999) | `eko.py fetch <case> <url> --id mzp-pokyn-12-4-zopk` then `find` | works live. The 2004 Vorel et al. method has no stable official PDF: cite the author's copy or put it to the biologist |
| Geology, soils | ČGS `mapy.geology.cz` (GEOČR50 rock, hydrogeological regions, deposits) | `eko.py collect` | works on a normal computer, tested live (rock type, hydrogeological region); blocked from the Claude cloud |
| Occurrences (NDOP) | the user's ISOP sign-in | `eko.py ndop <case> --login` once, then `ndop` | kind 2: needs the user's access. Public access hides records of protected species; full access is by contract with AOPK for authorised persons |
| ČSN norms | the standards agency (paid) | cannot be fetched | kind 3: the biologist checks with the licence |

When a host is refused ("host not in allowlist", HTTP 403 from a proxy), do not retry other routes in a loop: say which host, what it serves, and ask the user to allow it (in the Claude cloud: environment network settings).
If a fetch fails because the network is down, write the reason into `case.yaml → law_not_fetched` or the point into `verify`, never a source you did not open.

## Done when

- every public fact in the text has a `verified` record or is a measured/collected value with its source in `podklady.md`;
- `eko.py check` passes (it reads the stored sources, so this is the proof);
- the hand-over message lists separately: what you found yourself (count), what needs the user's access (which, exactly), what needs a person (whom).
