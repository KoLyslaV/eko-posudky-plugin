# eko-posudky – plugin pro Claude Code

Z podkladů biologa (projektová dokumentace, výzva orgánu ochrany přírody, fotografie, terénní poznámky, NDOP,
případně exporty ATI Fusion) vytvoří **kompletní pracovní verzi posudku**: biologické posouzení (A–D), hodnocení vlivu
na krajinný ráz (§ 12 ZOPK) nebo hodnocení podle § 67. Postup: sběr veřejných geodat → analýza → napsání odborných
kapitol → DOCX/PDF → kontrola. Výsledek je koncept k revizi autorizovanou osobou, nikoli hotový posudek.

## Instalace (Claude Code Desktop i terminál)

1. Počítač potřebuje **Python 3.10+** a doporučeně **LibreOffice** (PDF a čísla stran v obsahu).
   Na Windows nainstalujte Python z python.org (zaškrtněte „Add to PATH“).
2. V Claude Code zadejte:

       /plugin marketplace add kolyslav/eko-posudky-plugin
       /plugin install eko-posudky@eko-posudky

   (repozitář je soukromý: musíte být přihlášeni v GitHubu účtem s přístupem.)
3. Restartujte relaci. Při prvním použití plugin sám vytvoří vlastní prostředí Pythonu v `~/.eko-posudky`
   (několik minut, jednorázově).
4. Ověření: napište Claudovi „Spusť kontrolu prostředí pro posudky“ (příkaz `eko.py doctor`).

Aktualizace: `/plugin marketplace update eko-posudky` a `/plugin update eko-posudky@eko-posudky`.

## Použití

V prázdné složce (například `Posudky/`) napište: `/eko-posudky:posudek` a popište záměr, nebo uveďte složku
s podklady. Claude se zeptá jen na to, co v podkladech nenajde (parcely, výška stavby, požadované dokumenty,
vaše identifikační údaje – ty se uloží jednou). Případ vzniká ve složce `<případ>/` (podklady `inputs/`, pracovní
data `work/`, kapitoly `content/`, výstup `out/`).

Výstup: `out/<dokument>.docx` (+ `.pdf`) a `out/review-notes-<dokument>.md` – seznam bodů `[OVĚŘIT]`, rozporů mezi
zdroji a chybějících podkladů, které musí vyřešit biolog.

## Co plugin nedělá

- Neprovádí terénní šetření; hodnotí jen to, co biolog zaznamenal. Jedna podzimní návštěva = chybějící jarní a letní
  sezóna je v posudku výslovně uvedena a vede k opatření (kontrolní průzkum).
- Nenahrazuje autorizovanou osobu: klasifikace znaků krajinného rázu, stupně vlivu a závěr jsou návrh.
- Čísla paragrafů zákona č. 114/1992 Sb. je nutné před podpisem ověřit v aktuálním znění (e-Sbírka z cloudu nejde).
- Data případu (podklady klienta) do pluginu ani do gitu nepatří.

## Obsah

- `skills/posudek/` – postup a odborná pravidla (SKILL.md, `references/`)
- `scripts/eko.py` – jediný vstup pro všechny deterministické kroky (`doctor`, `profile`, `new-case`, `collect`,
  `proximity`, `analyze`, `build`, `check`)
- `scripts/collect/` – sběr dat (AOPK, ČÚZK, ČHMÚ, GBIF), `analyze_base.py`, `build_docx.py`, `check.py`
