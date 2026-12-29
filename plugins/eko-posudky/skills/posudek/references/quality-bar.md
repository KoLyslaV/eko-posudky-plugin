# Quality bar and acceptance

A finished draft is comparable to the reference documents when all of the following hold. Check them before
handing over; report any that fail.

## Structural (what `check` verifies)

- Every chapter of the document type's outline exists, none is empty, no unresolved placeholder (`{{`, `{fig:`, `{tab:`).
- Every measure referenced (O…/K…) is defined, numbered without gaps; distances quoted in the text equal the measured ones.
- Images present; table of contents and lists carry page numbers (needs LibreOffice) or the build says why not.

## Substantive (you verify by reading)

| Criterion | BP | KR | § 67 |
|---|---|---|---|
| Pages (guide, not a target) | 30–40 | 25–30 | 40–45 |
| Chapters that the reference exports leave empty are written | all | all | all |
| No mention of the competitor tool, its figures or its numbers as a source (`check.py` fails) | yes | yes | yes |
| Impact table with grades before/after measures, each justified | yes | legal-criteria table | yes (table 8.3 + text per interest) |
| Measures specific and checkable | 10–15 | 6–10 | 10–14 |
| Verdict with condition and trigger (exemption logic) | yes | yes (two comparison bases) | yes |
| Authority's requirements answered row by row | yes | yes | yes (chapter 10) |
| Seasons surveyed vs. missing stated; control survey as measure | yes | – | yes |
| Contradictions between sources flagged | yes | yes | yes |
| Photographs/figures captioned with source and date | yes | yes | yes |
| `[OVĚŘIT]` points | 10–30 | 5–15 | 10–30 |

`[OVĚŘIT]` points differ in weight. **Blockers** change the verdict or the legal basis (missing PD, original authority
request, protected species not excluded, unconfirmed § numbers in the verdict, unclear investor); **routine** ones are
captions, authors of photographs, standard numbers. With no PD and no original request 40+ points are unavoidable:
list the blockers first in the hand-over message. `check` reports distinct points and occurrences separately.

## What an expert reviewer will look for (and the reference cases got right)

- Distances measured from the footprint of the works, the reference stated.
- The nearest *natural* biotope and *protected species record* named with distance and the measure that protects it.
- The data difference explained when two queries disagree (e.g. NDOP by polygon vs. by cadastral area).
- The comparison with the existing structure and with the empty plot in the landscape document, both reported.
- Legal changes noted (forest protective belt, exemption grounds from 2027), with `[OVĚŘIT]`.
- No chapter text from another case (names, species, dates, places).

## Hand-over message (Czech, short)

1. Outcome: documents built (names, pages), verdicts and their conditions.
2. What needs the biologist: the three to five most important `[OVĚŘIT]` points and every contradiction.
3. What is missing that would change the result most (field seasons, PD for permit, visualisations, blocked data hosts).
4. What was checked (`check` result, pages viewed), and that paragraph numbers need confirmation in e-Sbírka.
5. Where the files are.
