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

1. **Fetch with the scripts, not from memory.** `eko.py law <case> <act>` (laws, decrees), `eko.py redlist <case> "Latin name"` (Red List category), `eko.py fetch <case> <url> --id <label>` (`--id` is required; any public page or PDF; `eko.py links <url> --grep <text>` lists a page's downloads, WebSearch finds the page).
   The script stores the copy in `inputs/sources/` and writes address, time and SHA-256 to `manifest.json`. A page you only saw through a search snippet is not read.
2. **Read the part you rely on.** `eko.py find <case> <id> "<phrase>"` prints the passages; for a law `eko.py law <case> <act> --par 83a` prints the paragraph. Read the surrounding provision, not only the hit (an exemption may sit in the next paragraph).
3. **Record it** in `case.yaml → verified`: `id`, `claim` (what the text says because of it), `source` (the manifest id), `quote` (verbatim, at least 25 characters, from the stored text), optional `where`.
   `check` fails when the source is not in the manifest, the stored copy changed, or the quote is not in it. A quote you cannot find is a claim you did not read: go back to the source or write the point into `verify`.
4. **Claim no more than the quote shows.** The text may use a source only for what the quoted passage says: one letter of a paragraph does not support the whole paragraph, a page that lists a method does not support a description of its content, a Red List row supports its category and its group (Cévnaté rostliny, Obratlovci, Bezobratlí …: cite the list of that group; the edition year is in the volume PDF `…/publik_syst/files/rl_cevnate2017.pdf`, `rl_obratlovci2017.pdf`, `rl_bezobratli2017.pdf`, fetch it when you need to cite it). Record one `verified` entry per use if the passages differ. The independent reviewer checks this.
5. **Say which wording you rely on.** Acts are amended: the manifest records the effective-from date and lists later wordings already published (`future_wordings`). When one falls into the validity of the assessment, the text names both.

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
| Care standards SPPK (what a measure should look like) | AOPK `aopk.gov.cz` (the list page `https://aopk.gov.cz/platne-standardy` builds its list in the browser, so find the PDF with WebSearch restricted to aopk.gov.cz) | `eko.py fetch <case> <pdf url> --id sppk-…`, then `find`. Known address: SPPK A01 002 (protection of woody plants during development, English edition) `https://aopk.gov.cz/documents/20121/1199516/01002_PROTECTION+OF+WOODY.pdf/ea456af0-ff4b-a242-b60d-f577515ec2f9` | works, tested (PDF stored and searched) |
| Zoning plan (územní plán) of the municipality | the municipality's or the building office's web page; the national portal `uzemniplanovani.gov.cz` (public part is still being filled) | find the page with WebSearch, `eko.py links <page> --grep "plán"` to list its downloads, `eko.py fetch` the PDF of the **výrok** and the **odůvodnění** (both), then `find` for ÚSES, biocentre, biocorridor, VKP, the plot's zone. Municipal sites are thousands of different hosts: works on a computer without a host allowlist, not in a restricted cloud | procedure built, NOT tested on a real plan (none found for the test case); never write "ÚP ověřen" without a `verified` record whose quote comes from the plan |
| Decree of a nature park or other regional regulation | regional gazette; e-Sbírka | `eko.py law` when it is in the open data, otherwise `fetch` | to test per case |
| Monuments (NPÚ) | Památkový katalog `pamatkovykatalog.cz` (a browser application; its server refuses automated requests from the cloud) and the NPÚ portal `iispp.npu.cz` | try `eko.py fetch` of the catalogue page of the municipality from the user's computer; the geoportal download is for registered users | NOT working from the cloud (blocked); untested on a user's computer: `verify` kind 3 until it is |
| Geology, soils | ČGS `mapy.geology.cz`; soil layers | `eko.py collect` | ČGS is blocked from some networks; the build says so and the point goes to `verify` |
| Occurrences (NDOP) | the user's ISOP sign-in | `eko.py ndop <case> --login` once, then `ndop` | kind 2: needs the user's access. Public access hides records of protected species; full access is by contract with AOPK for authorised persons |
| ČSN norms | the standards agency (paid) | cannot be fetched | kind 3: the biologist checks with the licence |

When a host is refused ("host not in allowlist", HTTP 403 from a proxy), do not retry other routes in a loop: say which host, what it serves, and ask the user to allow it (in the Claude cloud: environment network settings).
If a fetch fails because the network is down, write the reason into `case.yaml → law_not_fetched` or the point into `verify`, never a source you did not open.

## Done when

- every public fact in the text has a `verified` record or is a measured/collected value with its source in `podklady.md`;
- `eko.py check` passes (it reads the stored sources, so this is the proof);
- the hand-over message lists separately: what you found yourself (count), what needs the user's access (which, exactly), what needs a person (whom).
