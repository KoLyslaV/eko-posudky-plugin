# KR: hodnocení vlivu na krajinný ráz (§ 12 ZOPK), about 25–30 pages

Method: a working procedure inspired by Vorel a kol. (2004); the six steps are this plugin's convention, the text of the method was not opened (say so in the methodology chapter and keep it `[OVĚŘIT]` until it is read): viewshed (dotčený krajinný prostor, DoKP), identification of features, classification (význam / cennost / projev), impact grade 1–6 per feature, impact on the legal criteria of § 12 odst. 1,
summary with conditions. The viewshed comes from relief (permanent barriers); vegetation and buildings are shown separately because screening can disappear. Checklists for the visual characteristic (V1–V15), heritage and value
indicators and the legal aspects are in `kr-criteria.md`. Headings: `outlines.yaml`, key `kr`.

| Chapter | Content requirements |
|---|---|
| **1. Úvod a cíle hodnocení** | Legal basis (§ 12 odst. 2 consent, § 12 odst. 1 definition), proceeding and request, what the document answers, relation to the BP, date of the data. Requirements of the authority (`tab_vyzva_<doc>`). |
| **2. Metodika** | The six steps, the 1–6 scale and its verbal meaning, the viewshed parameters (observer 1,7 m, ridge height, points, cell size, radius), the radii of potential visibility (the method sets them empirically for strong and distinct visibility; 3 km and 6 km are common practice: cite the source you use and mark the values `[OVĚŘIT]` unless you read them there; give no value for a weak zone), the rating rule below as a table, the **limits** (no field visit from the viewpoints, no visualisation, one data date) and the sentence that ratings are a proposal for the authorised person. |
| **3. Charakteristika záměru** | Dimensions that matter visually: heights (ridge, eaves), roof pitch, colours and materials, volumes and their arrangement, fencing, lighting, terrain works, felling, access, the existing structure to be removed (comparison base 1) and the empty plot (comparison base 2). |
| **4. Posuzované území** | 4.1 place and surroundings. 4.2 dotčený krajinný prostor and framework: 4.2.1 viewshed result (relief km² and % of the circle by distance band; with vegetation km²; the figure; dominants and trails in the visible area), 4.2.2 landscape-character area or place from the authority's preventive assessment (name it or `[OVĚŘIT]`), 4.2.3 natural characteristic (relief `tab_relief`, biotopes, water, forest), 4.2.4 protected areas in the affected space. |
| **5. Hodnocení** | 5.1 krajinný ráz: natural, cultural-historical and visual characteristic with presence indicators in the DoKP. 5.2 přírodní park (yes or no, why it matters). 5.3 cumulative visibility (wind turbines only: write "not applicable" with the reason). 5.4 analytical criteria of the visual characteristic (table of V1–V15 from `kr-criteria.md`: one finding and its source per row; items that need a field visit are marked). **5.5 identification and classification of features** (`tab_znaky`, `tab_pohledy`), the rating rule in words, counts per grade, a paragraph per characteristic (A, B, C) explaining the non-obvious ratings, and the **impact on the legal aspects** (table of the § 12 criteria: přírodní, kulturní a historické, estetické hodnoty, harmonické měřítko a vztahy, each with grade and reason). When the project replaces something, give the comparison against both bases. |
| **6. Opatření ke zmírnění** | `K1 – …` paragraphs: colours and materials, local stone, volume and position, planting and screening of the exposed directions, fencing, technical equipment and lighting, paving, evidence required before the permit (visualisations from the viewpoints). Cross-refer BP measures by number. |
| **7. Souhrn a závěr** | The viewshed numbers; what the project removes and what it adds; the table of impact on the legal criteria; the verdict with explicit conditions (a), (b), (c) under which it holds, the recommendation for or against consent, and the `[OVĚŘIT]` that the authorised person confirms after the field check. The threshold for "acceptable" (the highest grade that still allows a positive verdict) is set by the authorised person, not by the plugin: write any value as a working proposal with `[OVĚŘIT: práh přijatelnosti stanoví autorizovaná osoba]`, never as a rule (see `writing-rules.md`, point 7). |

## Rating rule (default; show it in chapter 2 as a table and apply it to every feature alike)

Visibility class of a feature = share of observer cells in the ±30° sector towards it (±150 m around its distance) from which the building is seen. `analyze` prints it as `reliéf / s porosty` and classifies the rounded values:
**✓ viditelné** (with vegetation ≥ 25 %), **◐ částečně** (vegetation ≥ 5 % or relief ≥ 25 %), **X mimo** (otherwise). The classes are conventions for sorting, not measurements; say so. Sampling is centred on the centre of the parcels'
bounding box and a feature at distance d is sampled at d + 100 m, so near features are indicative only.

| Grade | Applies when |
|---|---|
| 1 pozitivní | the project removes or replaces a disturbing feature (only against the existing-structure base) |
| 2 žádný | feature outside the visible area, or no change of its scene; features with negative manifestation that the project does not alter |
| 3 slabý | feature visible or partly visible, or works within 50 m, and the scene changes but the character, scale and function of the feature stay |
| 4 středně silný | the immediate scene of a feature of zásadní or spoluurčující significance changes visibly (close, fully visible, exposed direction), the feature remains legible |
| 5 silný | the project dominates the scene of the feature or the feature loses its dominant role |
| 6 stírající | the feature disappears or is covered |

Rate against **two bases** when the project replaces something: (1) the existing structure, (2) the empty plot after its removal (the stricter, safer one for the permit); give grades "bez opatření" and "s opatřeními K1–Kn". In `kr-ratings.yaml`
add `base_existing:` and `with_measures:` next to `rating:`; `tab_znaky` then gets the extra columns.

**Link to the BP.** The BP impact row for landscape character refers to the KR table and takes its grade from this mapping (state it in one sentence in both documents): KR 1–2 → BP 0; KR 3 → BP 1 mírný; KR 4 → BP 2 významný; KR 5–6 → BP 3 zásadní.
It is a convention of this plugin, not of the method; the authorised person may replace it.
