# Document types: chapters and what each must contain

The structures follow the ATI Fusion exports that the biologists already know. **ATI Fusion fills only the
geodata chapters; the expert chapters come out empty** – these are the chapters you write: impact assessment,
measures, conclusion, survey results, the chapters on the project and the authority's requirements. A document
that only reproduces the data chapters is not an assessment.

Which document? The authority's request names it. Frequent combinations: **BP** (biologické posouzení) always
for AOPK proceedings in CHKO/ZCHÚ; **KR** (krajinný ráz) when § 12 ZOPK applies (a structure in the landscape,
especially in CHKO, natural park, or visible from protected areas); **§ 67** (hodnocení vlivů zásahu,
"posudek § 67") for interventions assessed by an authorised person in the nature-protection procedure; **PN**
(ptáci a netopýři) for demolition/reconstruction of buildings. One case may need several; they share one analysis,
refer to each other (the KR cites measures of the BP and vice versa) and must not contradict each other.

The exact required headings of each type are in `outlines.yaml` (`new-case --docs` copies them into `case.yaml`).

Every document starts (generated, do not write): title page, identification, table of contents, abbreviations,
author data; it ends with lists of figures and tables. Each `outline` below is what `check` compares against.

## BP – Biologické posouzení (chapters A–D)  ~30–40 pages

| Chapter | Content requirements |
|---|---|
| **A. Úvod a cíle průzkumů** | The legal frame and the proceeding (authority, request number and date, stage). The aim: are protected species on the plot, can the project affect them, is an exemption (§ 56) needed. **Table of the authority's requirements → chapter that answers each** (`tab_vyzva`). Definitions: what "zájmové území" and "okolí" mean, which radius, measured from where. State the date the data refer to. Figure: location map. |
| **A.1 Charakteristika záměru** | What is built/demolished/felled: objects table (`tab_objekty`: dimensions, heights, built-up areas), roads, utilities, terrain works, lighting, fencing, construction period if known; status of earlier decisions with their file numbers; the site situation drawing as a figure. Justification of location from the nature-protection view (single variant? already disturbed land?). A list of the document's parts. Everything not in the PD is `[OVĚŘIT]`. |
| **B. Údaje o stavu přírody a krajiny** | (chapter heading only; no text) |
| **B.1 Charakteristika zájmového území** | k. ú., parcels (`tab_parcely`), land use, location in the landscape, present state of the plot (what stands/grows there, history of the disturbance), neighbours, access. Ortophoto figure. |
| **B.2 Přírodní poměry území** | Climate (`f.klima`), geomorphology, geology (ČGS; if the host is blocked write `[OVĚŘIT]`, do not take it from another tool's export), soils/hydrology (catchment, nearest stream and distance), biogeographic position (bioregion, biochore, potential vegetation, phytogeographic district), potential vs. actual vegetation. Source in each paragraph. |
| **B.3 Identification of protected interests** | One level-3 chapter per interest, each: the legal definition (one sentence with the paragraph), what the data says (name, distance, direction, share), **and the consequence for this project** (touched / not touched / assumed). Chapters: B.3.1 zvláště chráněná území; B.3.2 Natura 2000; B.3.3 VKP; B.3.4 ÚSES; B.3.5 migračně významná území; B.3.6 dřeviny rostoucí mimo les (felling permit, replacement planting, thresholds: tree circumference 80 cm at 130 cm, shrub cover 40 m² – confirm in legal-basis.md); B.3.7 památné stromy; B.3.8 krajinný ráz (refers to the KR document); B.3.9 přírodní park; B.3.10 jeskyně; B.3.11 zvláště chráněné nerosty; B.3.12 obecná ochrana (§ 5); B.3.13 ptáci (§ 5a); B.3.14 zákonem chráněné druhy rostlin a živočichů; B.3.15 rostliny dle NDOP; B.3.16 živočichové dle NDOP. B.3.1 opens with the overview table `tab_zajmy`; B.3.15/16 embed the occurrence table with the relation of each species to the plot and say what the query was and how it differs from other queries. A "nothing in the radius" interest still gets its sentence and the radius searched. |
| **B.4 Výsledky průzkumu** | B.4.1 plants: methods, dates, what was found, list (`tab_flora`), invasive species, biotope on the plot (`tab_biotopy`: AOPK mapping vs. what the biologist saw – disagree openly), trees (`tab_stromy`/`tab_dreviny`). B.4.2 animals: group by group (amphibians, reptiles, birds, mammals incl. bats, invertebrates), each with *finding → habitat assessment → assumption from NDOP/habitat → what remains unknown*. Never write "not present" for a group that was not surveyed in its season. Photographs of the plot (`Fotky:`). |
| **C. Shrnutí průzkumu** | Per group of organisms: protected species found / not found / cannot be excluded; ecological value of the plot (one paragraph with the reason). **C.1 Zhodnocení vlivu**: scale stated (e.g. 0 bez významného vlivu, 1 mírný, 2 významný, 3 zásadní), table "Zájem / Zdroj vlivu / Bez opatření / S opatřeními / Odůvodnění" with one row per protected interest from B.3 that is touched or in doubt (+ a row for the general protection and birds), each justified with the distance/fact and the measure(s) that reduce it; then the overall verdict sentence and the main uncertainty. |
| **D. Opatření** | **D.1 Dřeviny**: what is felled (species, sizes, area, `tab_stromy`), what is protected (ČSN 83 9061, SPPK A01 002:2017 – confirm), replacement planting/compensation, who must apply for the permit and with what data still to be measured. **D.2 Navržená opatření**: numbered `O1 – Name.` paragraphs (see below). **D.3 Závěr**: factual summary (bullets), reasons for consent (numbered), the § 56 statement (needed / not needed / decided by a named check), the closing verdict sentence. |
| Fotodokumentace; Použité zdroje | Photo gallery with captions (date, place, what is seen); sources: Právní předpisy, Literatura a podkladové materiály, Internetové zdroje, Projektová dokumentace a podklady, each with date of access. |

Outline for `check` (level 1–3 headings): `A. Úvod a cíle průzkumů`, `A.1 Charakteristika záměru`, `B. Údaje o stavu přírody a krajiny v dotčeném území`, `B.1 Charakteristika zájmového území`, `B.2 Přírodní poměry území`, `B.3 Identifikace chráněných zájmů`, `B.3.1` … `B.3.16` (names as above), `B.4 Výsledky průzkumu`, `B.4.1 Rostliny v zájmovém území`, `B.4.2 Živočichové v zájmovém území`, `C. Shrnutí průzkumu`, `C.1 Zhodnocení vlivu záměru na stávající biotu`, `D. Opatření k eliminaci vlivů na stávající biotu`, `D.1 Dřeviny: specifikace, ochrana a kompenzace`, `D.2 Navržená opatření`, `D.3 Závěr a důvody pro vydání souhlasu, popřípadě výjimky`, `Fotodokumentace lokality`, `Použité zdroje`.

## KR – Hodnocení vlivu na krajinný ráz (§ 12 ZOPK)  ~25–30 pages

Method: Vorel a kol. (2004) – six steps: viewshed (dotčený krajinný prostor, DoKP), identification of features,
classification (význam / cennost / projev), impact grade 1–6 per feature, impact on the legal criteria of § 12
odst. 1, summary with conditions. The viewshed is from relief (permanent barriers); vegetation and buildings are
shown separately because screening can disappear.

| Chapter | Content requirements |
|---|---|
| **1. Úvod a cíle hodnocení** | Legal basis (§ 12 odst. 2 consent, § 12 odst. 1 definition), proceeding and request, what the document answers, relation to the BP, date of data. Requirements of the authority (`tab_vyzva`). |
| **2. Metodika** | The six steps, the 1–6 scale and its verbal meaning, the viewshed parameters (observer 1,7 m, ridge height, points, cell size, radius), the radii of potential visibility (the method sets them empirically in two distances, strong and distinct visibility; 3 km and 6 km are common practice: cite the source you use and mark the values `[OVĚŘIT]` unless you have read them there; give no value for a weak zone), rule for rating, **limits** (no field visit from the viewpoints, no visualisation, one data date) and the sentence that ratings are a proposal for the authorised person. |
| **3. Charakteristika záměru** | Dimensions that matter visually: heights (ridge, eaves), roof pitch, colours and materials, volumes and their arrangement, fencing, lighting, terrain works, felling, access, the existing structure to be removed (comparison base 1) and the empty plot (comparison base 2). |
| **4. Posuzované území** | 4.1 place and surroundings; 4.2 dotčený krajinný prostor and framework: 4.2.1 viewshed result (relief km²/% of the circle, by distance band; with vegetation km²; the figure; dominants and trails in the visible area), 4.2.2 landscape-character area/place from the authority's preventive assessment (if CHKO has one; name it or `[OVĚŘIT]`), 4.2.3 natural characteristic (relief `tab_relief`, biotopes, water, forest), 4.2.4 protected areas in the affected space. |
| **5. Hodnocení** | 5.1 krajinný ráz: natural, cultural-historical and visual characteristic with presence indicators in the DoKP; 5.2 přírodní park (yes/no, why it matters); 5.3 cumulative visibility (only wind turbines: state "not applicable" with the reason); 5.4 analytical criteria of visual characteristic (table of the checklist V1–V15 from kr-criteria.md: limits of the scene, composition, recognisability, scale, relations – one finding and its source per row; "verify in the field" noted); **5.5 identification and classification of features** (`tab_znaky`, `tab_pohledy`), the rating rule stated in words, counts per grade, and a paragraph per characteristic (A, B, C) explaining the non-obvious ratings; **impact on the legal aspects** (table of the § 12 criteria: přírodní, kulturní a historické, estetické hodnoty, harmonické měřítko a vztahy, with grade and reason). Always give the comparison against both bases when the project replaces something. |
| **6. Opatření ke zmírnění** | `K1 – …` paragraphs: colours/materials, stone/local material, volume and position, planting and screening of the exposed directions, fencing, technical equipment and lighting, paving, evidence required before permit (visualisations from the viewpoints). Cross-refer BP measures by number. |
| **7. Souhrn a závěr** | The viewshed numbers; what the project removes and what it adds; the table of impact on the legal criteria; verdict with explicit conditions (a), (b), (c) under which it holds, the recommendation for or against consent, and the `[OVĚŘIT]` that the authorised person confirms ratings after the field check. |

### KR rating rule (default; state it in chapter 2 as a table and apply it to every feature the same way)

Visibility class of a feature = share of observer cells in the ±30° sector towards it (±150 m around its distance) from which the
building is seen; `analyze` prints it as `reliéf / s porosty` and classifies the rounded values: **✓ viditelné** (with
vegetation ≥ 25 %), **◐ částečně** (vegetation ≥ 5 % or relief ≥ 25 %), **X mimo** (otherwise). The classes are
conventions for sorting, not measurements – say so.

| Grade | Applies when |
|---|---|
| 1 pozitivní | the project removes or replaces a disturbing feature (only against the existing-structure base) |
| 2 žádný | feature outside the visible area, or no change of its scene; features with negative manifestation that the project does not alter |
| 3 slabý | feature visible/partly visible, or works within 50 m, and the scene changes but character, scale and function of the feature stay |
| 4 středně silný | the immediate scene of a feature of zásadní/spoluurčující significance changes visibly (close, fully visible, exposed direction), the feature remains legible |
| 5 silný | the project dominates the scene of the feature or the feature loses its dominant role |
| 6 stírající | the feature disappears or is covered |

Rate against **two bases** when the project replaces something: (1) the existing structure, (2) the empty plot after
its removal (the stricter, safer one for the permit); give grades "bez opatření" and "s opatřeními K1–Kn". In
`kr-ratings.yaml` add `base_existing:` (grade against the existing structure) and `with_measures:` (grade after
measures) next to `rating:`; `tab_znaky` then gets the extra columns. Map scales between documents in one sentence
(KR grade 3 slabý ≈ BP grade 1 mírný) and keep the BP impact row for landscape consistent with the KR result (the BP
refers to the KR table instead of grading independently). The checklists (visual characteristic V1–V15,
heritage and value indicators, the eight legal aspects of § 12) are in [kr-criteria.md](kr-criteria.md).

Outline for `check`: `1. Úvod a cíle hodnocení`, `2. Metodika hodnocení krajinného rázu`, `3. Charakteristika posuzovaného záměru`, `4. Posuzované území`, `4.1. Místo záměru a jeho okolí`, `4.2. Dotčený krajinný prostor a krajinný rámec`, `5. Hodnocení krajinného rázu`, `5.1. Krajinný ráz`, `5.2. Přírodní park`, `5.3. Kumulativní viditelnost větrných elektráren`, `5.4. Analytická kritéria vizuální charakteristiky krajiny`, `5.5. Identifikace a klasifikace znaků krajinného rázu a míra vlivu`, `6. Opatření ke zmírnění zásahu`, `7. Souhrn a závěr`, `Použité zdroje`.

## § 67 – Hodnocení vlivů zásahu na chráněné zájmy (11 chapters)  ~40–45 pages

For linear/technical interventions in open landscape (sewers, treatment plants, roads) where the authority asks for
an assessment by an authorised person (§ 67) with exact contents (project data, state of nature, impacts and their
significance, measures, compensation). Structure of the ATI Fusion export:

1 Úvod a cíle hodnocení · 2 Údaje o zásahu (2.1 location, 2.2 technical solution, 2.3 inputs and outputs, 2.4
variants, 2.5 schedule and operation) · 3 Stav přírody a krajiny (3.1 area, 3.2 natural conditions) · 4 Identifikace
dotčených zájmů (4.1 general protection: VKP, ÚSES, krajinný ráz, general protection, birds, woody plants, caves, natural
park; 4.2 ZCHÚ; 4.3 památné stromy; 4.4 Natura 2000; 4.5 protected species; 4.6 minerals) · 5 Termíny, obsah a rozsah
průzkumu (5.1 content by groups, 5.2 observation points) · 6 Výsledky terénních průzkumů · 7 Konzultace s orgány a
odborníky · 8 Hodnocení vlivů (8.1 methodology with the significance scale table, 8.2 sufficiency of data by phase,
8.3 evaluation of expected impacts – a table and one paragraph per interest, 8.4 synergic and cumulative, 8.5 ranking
of variants) · 9 Doporučení (9.1 prevention, 9.2 mitigation, 9.3 compensation, 9.4 monitoring, 9.5 comparison without/with
measures) · 10 Požadavky orgánu ochrany přírody (the authority's numbered requirements, quoted as received, each
answered) · 11 Závěr · Použité zdroje · Přílohy (maps, photographs, cultural characteristic of the 2 km circle, NDOP
extract, project drawings).
Content rule: with a single autumn visit the ornithological and chiropterological chapters (6) report what was
and was not possible, and the missing seasons become measures (control survey) – not conclusions of absence.

## PN – Posudek ptáků a netopýrů (buildings: demolition, reconstruction)

Chapters 1–7 of the earlier sample documents (project, survey, impact, measures, verdict). Not yet piloted with
this workflow: ask the user for a sample of the expected structure before writing, and apply the same rules.

## Impact table (BP C.1, § 67 8.3)

One row per interest. Columns: Zájem · Zdroj vlivu · Bez opatření · S opatřeními · Odůvodnění. The "bez opatření"
grade is what would happen if the works ran as the PD states; "s opatřeními" the residual after the listed measures.
The justification must name a fact (distance, area, season, species status) and a measure number. A grade above 1
after measures needs its own sentence in the verdict. Rows where the data show nothing in the radius are merged
into one line ("ostatní zájmy") rather than listed with grade 0 each.

## Grading scale and "cannot be excluded"

Scale (state it in the methodology/C.1): 0 bez významného vlivu · 1 mírný (temporary or reversible, removable by a
standard measure) · 2 významný (lasting loss or risk for a protected interest unless measures are met) · 3 zásadní
(irreversible loss of a protected interest or its habitat). For a protected species that cannot be excluded (not
surveyed in its season), grade "bez opatření" by the worst credible case (e.g. 3 for a specially protected amphibian
in a wet depression to be filled) and "s opatřeními" by the residual once the control survey and the intervention
regime are met (e.g. 1); the verdict then names the trigger (survey finds the species → exemption before work there).

## Measures: parameters and conflicts

Parameters seen in the finished cases (take them from the case's own documents where given; otherwise use these
as proposals and mark standards and AOPK conditions `[OVĚŘIT]`): clearing and demolition outside the bird nesting
period 1 Sep–28 Feb (otherwise only after an inspection that excludes nests); bat-safe felling of trees with
cavities 1 Sep–15 Nov, cut section lowered and left ≥ 24 h with the opening uncovered; no earthworks 1 Apr–31 Aug
without supervision; intervention in a wet spot only Sep–Oct after the spring control; control survey ≥ 3 visits Mar–May
including one night visit; root protection zone = drip line + 1,5 m, trunk boarding ≥ 2 m, roots ≤ 30 mm cut cleanly;
lighting ≤ 3000 K, fully shielded; glass over 2 m² made bird-safe; replacement pond depth 30–50 cm (max 80 cm),
slope ≤ 1 : 3, no fish. When two measures collide (winter clearing vs. hibernating amphibians in the root zone) separate
them by activity (above-ground clearing in winter; stump removal and earthworks outside hibernation, after the control)
and say so in the measure text.

## Measures: numbering, form, typical content

`O1 – Short name.` followed by what, when, who, how measured, and which interest/requirement it answers. Specific
and checkable (a date window, a distance, a number of visits), never "dbát na ochranu přírody". Number
continuously O1…On; every measure is used in the impact table and the conclusion; the KR continues with K1…Kn.
Typical set (adapt to the data; delete what does not apply, add what the case needs):
felling and clearing window outside the bird nesting period (1 Sep – 28 Feb, with checks outside it) and bat-safe
felling of trees with cavities · protection of retained trees (ČSN 83 9061, SPPK A01 002:2017) · regime for
sensitive spots (wet depression, meadow, stream) · replacement pond/planting/compensation · earthworks and demolition
timing and inspection of rubble heaps/structures for reptiles, amphibians, nests, bats · bird-collision protection of
glass over 2 m² · lighting (fully shielded, warm ≤ 3000 K, no illumination of facades/greenery) · fencing off meadows,
ÚSES, forest edge and stream from the site with a surveyed line · invasive species handling (soil, cutting dates,
reseeding) · water protection during construction (spills, sediment, concrete milk) · spring control survey before
any intervention in a spot where protected species cannot be excluded (number of visits and months, at least one
night visit for amphibians) · planting of native species at the end · ecological supervision during preparation and
earthworks (qualified person, diary, stop rule, reporting to AOPK) · topsoil handling and recultivation for open
land. Source numbers of standards and conditions of AOPK exactly as in the inputs; unverified → `[OVĚŘIT]`.

## Verdicts

Typical BP verdict: the project is acceptable ("mírný vliv, akceptovatelný") **under the measures**, an exemption
under § 56 is not needed **because** no specially protected species was found and the measures prevent harm to
those that cannot be excluded, **unless** the control survey finds one (then apply before working on that spot).
State that logic explicitly every time: the verdict, its condition, its trigger. Never write a verdict the
measures do not support; if the data are insufficient for a verdict, write what is needed to reach one.
