# Impacts, measures and verdicts (BP chapters C.1 and D, § 67 chapters 8 and 9, KR chapter 6)

Plan these three before you write any chapter (`analyse-write.md`): the list of interests, the grade of each, the measures that follow, and the verdict they support.

## Impact table (BP C.1, § 67 8.3)

One row per interest. Columns: Zájem · Zdroj vlivu · Bez opatření · S opatřeními · Odůvodnění. "Bez opatření" is what would happen if the works ran as the PD states; "s opatřeními" is the residual after the listed measures.
The justification names a fact (distance, area, season, species status) and a measure number. A grade above 1 after measures gets its own sentence in the verdict. Interests with nothing in the radius are merged into one line
("ostatní zájmy"). The landscape-character row refers to the KR table (mapping in `types/kr.md`) and does not grade independently.

## Grading scale and "cannot be excluded"

State the scale in the methodology or in C.1: 0 bez významného vlivu · 1 mírný (temporary or reversible, removable by a standard measure) · 2 významný (lasting loss or risk for a protected interest unless measures are met) ·
3 zásadní (irreversible loss of a protected interest or its habitat).

For a protected species that cannot be excluded (not surveyed in its season), grade "bez opatření" by the worst credible case (for example 3 for a specially protected amphibian in a wet depression that is to be filled) and
"s opatřeními" by the residual once the control survey and the intervention regime are met (for example 1). The verdict then names the trigger: a survey that finds the species leads to an exemption before work on that spot.

## Measures: form

`O1 – Short name.` followed by what, when, where, who checks, and which impact or requirement it answers. Specific and checkable (a date window, a distance, a number of visits); "dbát na ochranu přírody" is not a measure. Number continuously O1…On;
every measure appears in the impact table and the conclusion; the KR continues with K1…Kn. Take the measures from the case: the list below is a menu, and each measure stays only if the data call for it.

Menu: felling and clearing window outside the bird nesting period, and bat-safe felling of trees with cavities · protection of retained trees (ČSN 83 9061, SPPK A01 002:2017) · regime for sensitive spots (wet depression, meadow, stream) ·
replacement pond, planting, compensation · timing of earthworks and demolition, with inspection of rubble heaps and structures for reptiles, amphibians, nests and bats · bird-collision protection of glass over 2 m² ·
lighting (fully shielded, warm, no illumination of façades and greenery) · fencing off meadows, ÚSES, forest edge and stream with a surveyed line · handling of invasive species (soil, cutting dates, reseeding) ·
water protection during construction (spills, sediment, concrete milk) · spring control survey before any intervention in a spot where protected species cannot be excluded (visits, months, at least one night visit for amphibians) ·
planting of native species at the end · ecological supervision during preparation and earthworks (qualified person, diary, stop rule, reporting to AOPK) · topsoil handling and recultivation for open land.
Numbers of standards and conditions of AOPK are copied exactly as the inputs give them; unverified ones are `[OVĚŘIT]`. A parameter taken from a care standard (SPPK) is written only after `eko.py sppk <code> --case <case>` stored the standard, with a `verified` record whose `quote` is the sentence of the standard the value comes from (limits and units exactly: a threshold such as "up to 30 mm" must not be turned around); a standard you cite from memory is `[OVĚŘIT]`. Call a standard by the name of the catalogue (`A01 002`, not `01 002`). `check` lists standards cited without a record.

## Measure parameters seen in earlier cases

Proposals, not rules: each value carries `[OVĚŘIT: zdroj parametru]` unless the case's own documents or a standard you opened give it. Clearing and demolition outside the bird nesting period 1 Sep–28 Feb (otherwise only after an inspection that excludes nests) ·
bat-safe felling of trees with cavities 1 Sep–15 Nov, the cut section lowered and left ≥ 24 h with the opening uncovered · no earthworks 1 Apr–31 Aug without supervision · intervention in a wet spot only Sep–Oct after the spring control ·
control survey ≥ 3 visits Mar–May including one night visit · root protection zone = drip line + 1,5 m, trunk boarding ≥ 2 m, roots ≤ 30 mm cut cleanly · lighting ≤ 3000 K, fully shielded · glass over 2 m² made bird-safe ·
replacement pond depth 30–50 cm (maximum 80 cm), slope ≤ 1 : 3, no fish.

When two measures collide (winter clearing against hibernating amphibians in the root zone), separate them by activity (above-ground clearing in winter; stump removal and earthworks outside hibernation and after the control) and say so in the measure text.

## Verdict

State three things every time: the verdict, its condition, its trigger. Three outcomes exist; write the one the data support:

- **acceptable under measures:** "mírný vliv, akceptovatelný" with the measures; an exemption under § 56 is not needed because no specially protected species was found and the measures prevent harm to those that cannot be excluded, unless the control survey finds one (then apply before working on that spot);
- **acceptable only after further survey or documents:** name what is needed and which result decides;
- **cannot be assessed:** the data are insufficient for a verdict; write what is needed to reach one.

Never write a verdict the measures do not support. Reasons for consent are listed only under the first outcome; under the others list the reasons that prevent or postpone it.
