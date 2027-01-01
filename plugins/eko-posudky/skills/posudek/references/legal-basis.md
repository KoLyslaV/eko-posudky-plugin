# Legal basis used in the documents (to confirm before signature)

Provisions the finished documents rely on. **Where the wording comes from:** `eko.py law <case> --standard` (run by `collect`) stores the current wording of 114/1992, 395/1992, 189/2013, 289/1995 and 283/2021 from the e-Sbírka open data, with effective-from date and a list of later wordings already published (114/1992 and 289/1995 have one from 1. 1. 2027; a document dated 1. 1. 2027 or later cites that one). Read the provision there (`eko.py law <case> 114/1992 --par 56`), cite it, record it in `verified`; `check` fails when a cited § ZOPK does not exist in the stored wording. The table below only lists what the documents usually rely on and the numbering they used before: read each row again in the stored wording before you reuse it. Anything not stored (regulations of regions, ČSN, SPPK) follows skill `dohledani-zdroju`.

| Provision | Subject (as used in the documents) |
|---|---|
| § 3 odst. 1 písm. b) ZOPK | significant landscape elements by law: forests, peatlands, watercourses, ponds, lakes, floodplains |
| § 4 odst. 1, 2 ZOPK | protection of VKP and ÚSES; binding opinion of the nature-protection authority for interventions in a VKP |
| § 5 odst. 1 ZOPK | general protection of plants and animals against destruction and harm |
| § 5a ZOPK | protection of wild birds (nesting period, nests, disturbance); Directive 2009/147/ES |
| § 7, § 8, § 9 ZOPK | woody plants outside forest (protection; felling permit; replacement planting) – size thresholds are in the implementing decree (vyhl. 189/2013 Sb.: stem circumference 80 cm at 130 cm, shrub cover 40 m²) – confirm |
| § 12 odst. 1, 2, 3 ZOPK | landscape character: definition; consent of the authority to interventions that could reduce or change it; natural park |
| § 14, § 44 ZOPK | specially protected areas; CHKO (consent § 44 odst. 1 in CHKO) |
| § 45h, § 45i ZOPK | Natura 2000: assessment of impact on the subject of protection of an SCI/SPA |
| § 46 ZOPK | memorial trees and their protection zone |
| § 48–§ 51 ZOPK | specially protected species (general; plants; animals; minerals) – confirm exact numbering |
| § 56 ZOPK | exemptions for specially protected species |
| § 63 ZOPK | free landscape: fences and access (used in a chapter on fencing) |
| § 67 ZOPK | duty of the investor to have the effect of a serious intervention assessed ("hodnocení podle § 67") – read in the stored wording 2026-12 |
| § 45j ZOPK | authorisation (autorizace): the assessment under § 45i odst. 2 or § 67 may be done only by an authorised natural person – read in the stored wording 2026-12 |
| § 83a ZOPK | content of an application in proceedings on nature protection: project documentation and, where required, the assessment under § 45i or § 67 (stored wording 2026-12-01) |
| zák. 289/1995 Sb. (lesní zákon) § 14 odst. 2 | binding opinion of the forest authority also for plots within 30 m of the forest edge (stored wording of 2026-01-01; drawings may still show 50 m: flag them); read the later wordings in the stored text |
| vyhl. č. 320/2026 Sb. (in force 1. 1. 2027) | list of specially protected species and their category of protection I, II, III (§ 2); annex 1 = transitional list valid 1. 1. 2027 – 31. 12. 2028, annex 2 = full list from 1. 1. 2029 (§ 4). Repeals § 14 and annexes II and III of vyhl. 395/1992 Sb. |
| § 48 odst. 2, 3 ZOPK (from 1. 1. 2027) | categories of protection I (each individual, strictest), II (individuals protected, but not unintentional interventions of permitted construction or usual farming/forestry), III (local population and biotope, not individuals) |
| § 49, § 49a, § 49b, § 49c ZOPK (from 1. 1. 2027) | § 49 protection of biotope and local population (common to all categories); § 49a basic protection conditions of categories I and II (odst. 4: exemption for category II); § 49b and § 49c – read in the stored wording (§ 49c: European-significant species) |
| § 50, § 56 ZOPK (from 1. 1. 2027) | category III species; exemptions (new, single reasons for all species; a building authority decides on a permitted structure) – read in the stored wording |
| vyhl. 395/1992 Sb., annex III (until 31. 12. 2026) | categories KO, SO, O. Repealed from 1. 1. 2027; cite only for a document and a proceeding that the older law still governs, and say so |
| ČSN 83 9061; SPPK A01 002:2017 | protection of trees during construction; AOPK standard of tree care |
| SPPK B02 001:2014; SPPK E02 007:2022 | ponds/pools; protection of birds from glass collision (AOPK standards; confirm current catalogue numbers) |
| Vorel a kol. (2004) | method of assessing landscape character (Metodický postup posouzení vlivu záměru na krajinný ráz) |

**Species protection from 1. 1. 2027.** From that date the categories KO/SO/O no longer exist: a species is in category I, II or III of decree 320/2026 Sb., and the basic protection conditions are in § 49 to § 49c ZOPK. The new category is NOT a conversion of the old one (a species that was "silně ohrožený" may now be in category II or III), so take it from the NDOP filter (`rfZchdI/II/III`) or from the decree, never by renaming. `eko.py law <case> 320/2026` returns nothing yet (the e-Sbírka open data carry no text of the decree): read the decree on e-sbirka.gov.cz/sb/2026/320 or in the Collection of Laws PDF, `eko.py fetch` it on the user's computer if the host is reachable, otherwise write the category `[OVĚŘIT]`. **Which wording a document follows** (the date of the document or the date the proceeding started) is not settled by the decree, which has no transitional provision of its own in the parts read (§ 1 to § 4): for a document dated 1. 1. 2027 or later use I/II/III, and where the proceeding began earlier add `[OVĚŘIT: přechodná ustanovení zákona č. 215/2026 Sb. – řízení zahájené před 1. 1. 2027]` and put the question to the authorised person. The new text of the Act was read in the stored wording effective from 1. 1. 2027 (`eko.py law <case> 114/1992 --par 49a`); a summary from the Ministry of the Environment (mzp.gov.cz, "Zákon o ochraně přírody a krajiny – zvláštní druhová ochrana (od 1.1.2027)") agrees with it.

Red Lists: Grulich 2017 (vascular plants), Chobot & Němec 2017 (Červený seznam ohrožených druhů ČR: obratlovci) – citation form as used in the documents; verify the category of each species in the source.
A provision quoted only by the authority's request is cited as such ("podle výzvy") with `[OVĚŘIT]` until you have opened the source. A provision found only in an earlier draft or in a reference export
is `[OVĚŘIT]` without that attribution: open the source or leave it out.
Anything not in this list: search it, open the source, cite the exact provision and date, or write `[OVĚŘIT]`.
