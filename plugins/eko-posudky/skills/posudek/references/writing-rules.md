# Writing rules for the expert chapters

These rules come from three finished cases (two assessments with Fusion exports, one built from live data only) and
from the defects found in the biologists' earlier documents (copy-pasted boilerplate that was not adjusted, chapters
that contradict each other on dates, scope and verdict).

## Voice and form

- Czech, formal-expert, impersonal or "zpracovatel": "Zjištěn byl…", "Nelze vyloučit…", "Doporučujeme…". No marketing
  words, no "samozřejmě", no hedging stacked on hedging. One claim, one source.
- Paragraphs of 3–7 sentences, justified; lists only for enumerations that are lists (measures, requirements, reasons).
- Every chapter begins with its finding or its legal frame, not with a description of what the chapter will contain.
- Numbers: Czech format (`4 122 m²`, `1,5 km`, `24,8 %`), thin or no-break space between number and unit, distances
  as `12 m` / `1,2 km` with direction in words after it (`12 m západně`). Years and dates as `18. 7. 2026`.
- Latin names in *italics*, with the Czech name first; give the Red List/legal status at first mention
  (`skokan hnědý (*Rana temporaria*; VU; není zvláště chráněný)`).
- Cross-references with `{tab:id}`, `{fig:key}`; refer to chapters by number as in the outline.
- Each data paragraph ends with, or contains, its source (`AOPK ČR, dotaz 29. 12. 2026`, `NDOP, 11. 12. 2026`, `PD, výkres C03`).

## Evidence discipline (the part that makes the text trustworthy)

1. **Three registers, never mixed:** *zjištěno* (seen/measured in the field or in a document), *předpoklad* (inferred
   from habitat, NDOP, GBIF; the text says so), *nelze vyloučit* (absence not proven). The summary chapter reports
   each group of organisms in exactly these terms.
2. **Seasons.** State the dates and seasons of the field work. Groups needing another season (spring amphibians and
   birds, summer reptiles and invertebrates, night bats) are "not surveyed in their season" and lead to a measure
   (control survey) – and to the sentence on the exemption: needed only if the control survey finds a protected species.
3. **Distances** are measured and quoted with the reference ("od hranice pozemků" / "od obrysu stavby"). One value per
   fact across the whole document and across sister documents; `checks.distances` enforces the important ones.
4. **Contradictions** between sources (reference export vs. own query, PD vs. law, drawing vs. text, visit dates): choose the
   value with the better source, write the text with it, and put the conflict in `contradictions` – it reaches the
   biologist in the review notes, never the document: the text does not say "the export states …" and never names the other tool. Do not hide it and do not average it.
5. **Authority text** (request, decision conditions) is quoted or paraphrased exactly with its file number and date; a
   requirement is never "answered" by a chapter that does not contain the answer. If the original was not available
   but a later document quotes it, say so with `[OVĚŘIT: originál]`.
6. **Species claims:** protection category (KO/SO/O of decree 395/1992 Sb., annex III) and Red List category are
   verified in an opened source for every species the text rests on. Unverified → `[OVĚŘIT]`. Herbarium and
   citizen-science records are indications, named as such.
7. **Verdicts and ratings** are proposals for the authorised person; the text says so once, in the methodology or the
   limits paragraph, and the conclusion repeats the condition. Verdict = fact base + measures + remaining uncertainty.
8. **Do not invent**: investors, file numbers, dates, species, distances, standards, dimensions. If you need a value that
   is not in the inputs, the sentence becomes `[OVĚŘIT: …]` or is dropped.

## `[OVĚŘIT: …]` convention

`[OVĚŘIT: what exactly is uncertain; who or what can settle it]` – one point per bracket, specific enough that the
biologist can act without rereading the chapter (`[OVĚŘIT: požadavky proti originálu výzvy č. j. …]`). They are
highlighted in the DOCX and listed in `out/review-notes-*.md`. Typical count in a finished draft: 10–30. Fewer than
5 in a case with one field visit means something has been over-stated; more than 40 means inputs are missing and the
user should be told before the document is polished.

## Chapter patterns

- **Protected interest (B.3.x):** legal sentence → what the data show (name, code, distance, direction, share, source,
  date) → consequence for this project (touched / not / assumed) → pointer to the measure or chapter that handles it.
- **Group of organisms (B.4.2):** *Skupina.* finding → habitat suitability → NDOP/GBIF context → what is unknown →
  how it is handled (measure number).
- **Impact row:** fact → mechanism (what the works do) → duration/reversibility → grade without measures → measure(s) →
  grade with measures.
- **Measure:** `O7 – Name.` imperative sentences: what, when (date window), where, who checks, which requirement/impact it answers.
- **Conclusion:** factual bullets (what the site is, what the project touches, what was and was not found) → numbered
  reasons for consent → the exemption paragraph → one closing sentence with the verdict and its conditions.
- **KR rating paragraph:** per characteristic (A/B/C): which features are in the viewshed and at what distance; which
  carry grade ≥ 3 and why; the rule used; counts per grade; the effect of the two comparison bases.

## What a reader should find out within one page

Where the project is, what it changes, which protected interests are in play and how far they are, what was found,
what was not and why, what the biologist must still check, and what verdict follows under which conditions.

## Self-review before `build`

- Does every number in the text exist in facts or inputs? (grep a few distances.)
- Does every measure referenced exist, and does every impact row with grade ≥ 1 point to one?
- Does the verdict in the summary, impact table, D.3/conclusion and the abstract-like first page say the same thing?
- Is any generic sentence copied from another case still in? (names, dates, species, places of another project)
- Are the Fusion/earlier-document numbers that you did not reproduce explained in `contradictions`?
