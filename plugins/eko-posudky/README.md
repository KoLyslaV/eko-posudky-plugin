# eko-posudky – plugin pro Claude Code

**Z podkladů biologa udělá kompletní koncept posudku ve Wordu.** Vy dodáte materiály k jednomu případu, plugin stáhne
veřejná geodata, změří vzdálenosti od záměru, napíše odborné kapitoly, sestaví DOCX (a PDF) a zkontroluje čísla
i strukturu. Výsledek je **koncept k revizi autorizovanou osobou**, nikoli hotový posudek: co plugin nedokázal zjistit,
je v textu označeno `[OVĚŘIT: …]` a vypsáno v samostatném seznamu.

## Jaké dokumenty vznikají

| Dokument | Stav ověření |
|---|---|
| Biologické posouzení (A–D: záměr, přírodní poměry, zjištěné druhy a biotopy, vlivy, opatření, závěr) | ověřeno na celém případu |
| Hodnocení vlivu na krajinný ráz (§ 12 ZOPK, metoda Vorel a kol. 2004, stupnice 1–6) | ověřeno na celém případu |
| Hodnocení podle § 67 zákona č. 114/1992 Sb. (11 kapitol) | zatím neověřeno na celém případu |
| Posudek ptáků a netopýrů | zatím neověřeno na celém případu |

Z jednoho případu může vzniknout více dokumentů najednou (například biologické posouzení a krajinný ráz).

## Co plugin potřebuje od vás

- **Povinně:** popis záměru (projektová dokumentace nebo výkres) a parcely (katastrální území a čísla parcel).
- **Pokud existují:** výzva orgánu ochrany přírody, fotografie z terénu, terénní poznámky (data návštěv, nálezy druhů),
  export z NDOP (nebo jen přihlášení do ISOP – plugin si export stáhne sám přes `eko.py ndop`, heslo ale nikdy nevidí), půdorys nebo obrys stavby, dřívější verze posudku, export z jiného nástroje (například ATI Fusion).
- **Údaje o zpracovateli** (jméno, kvalifikace, kontakt): plugin se zeptá jednou a uloží je na vašem počítači.

Čím víc terénních dat, tím konkrétnější závěry. Co chybí, plugin nedomýšlí, ale zapíše do seznamu k ověření.

## Instalace (Claude Code Desktop i terminál)

1. Počítač potřebuje **Python 3.10+** (na Windows z python.org, zaškrtněte „Add to PATH“) a doporučeně
   **LibreOffice** (kvůli PDF a číslům stran v obsahu; bez něj vznikne jen DOCX). Připojení k internetu je nutné.
2. V Claude Code zadejte:

       /plugin marketplace add kolyslav/eko-posudky-plugin
       /plugin install eko-posudky --marketplace kolyslav/eko-posudky-plugin

3. Restartujte relaci. Při prvním použití plugin sám vytvoří vlastní prostředí Pythonu v `~/.eko-posudky`
   (několik minut, jednorázově, potřeba je stáhnout knihovny z internetu).
4. Ověření: napište Claudovi „Spusť kontrolu prostředí pro posudky“ (příkaz `eko.py doctor`).

Aktualizace: `/plugin marketplace update eko-posudky` a `/plugin update eko-posudky@eko-posudky`.

## Použití

V prázdné složce (například `Posudky/`) napište: `/eko-posudky:posudek` a popište záměr, nebo uveďte složku
s podklady. Claude se zeptá jen na to, co v podkladech nenajde (parcely, výška stavby, požadované dokumenty,
vaše identifikační údaje – ty se uloží jednou). Případ vzniká ve složce `<případ>/` (podklady `inputs/`, pracovní
data `work/`, kapitoly `content/`, výstup `out/`).

Výstup: každý dokument ve třech verzích (PDF i DOCX):
- `out/<dokument>-s-rozpory.pdf` – rozpory mezi podklady jsou označeny přímo v textu jako `[OVĚŘIT: rozpor – …]` a žlutě jsou i ostatní místa k ověření;
- `out/<dokument>-bez-rozporu.pdf` – stejný text bez rozporů: stojí v něm jen ta varianta, která je podle zpracovatele pravděpodobnější (místa k ověření zůstávají označena);
- `out/<dokument>-cisty-text.pdf` – čistý text bez jakýchkoli značek; kde by prosté vypuštění značky nechalo neověřené tvrzení znít jako ověřené, je to řečeno obyčejnou větou („v podkladech není doloženo“).

K nim dva seznamy pro celý případ: `out/rozpory.pdf` (co říkají zdroje, kterou hodnotu text používá a proč, proč rozpor vznikl a jak ho vyřešit) a
`out/overeni.pdf` (místa k ověření: kde se v textu projeví, proč to nevíme, kde to zjistit a jak to čte čistý text). Dále `out/review-notes-<dokument>.md`
s body `[OVĚŘIT]` a chybějícími podklady.

## Omezení – co plugin nedělá

- Neprovádí terénní šetření; hodnotí jen to, co biolog zaznamenal. Jedna podzimní návštěva = chybějící jarní a letní
  sezóna je v posudku výslovně uvedena a vede k opatření (kontrolní průzkum).
- Nenahrazuje autorizovanou osobu: klasifikace znaků krajinného rázu, stupně vlivu a závěr jsou návrh.
- Čísla paragrafů zákona č. 114/1992 Sb. je nutné před podpisem ověřit v aktuálním znění (e-Sbírka z cloudu nejde).
- Data případu (podklady klienta) do pluginu ani do gitu nepatří.

## Obsah

- `skills/posudek/` – postup a odborná pravidla (`SKILL.md` s neměnnými pravidly a fázemi, `references/` se čtou po fázích a podle typu dokumentu)
- `agents/posudek-reviewer.md` – nezávislý kontrolor: před předáním znovu přečte kapitoly proti datům (jen čte a hlásí, nic neupravuje)
- `scripts/eko.py` – jediný vstup pro všechny deterministické kroky (`doctor`, `profile`, `new-case`, `collect`,
  `proximity`, `analyze`, `build`, `check`)
- `scripts/collect/` – sběr dat (AOPK, ČÚZK, ČHMÚ, GBIF), `analyze_base.py`, `build_docx.py`, `check.py`

## Odkud plugin bere data

Při sběru dat se plugin připojuje na veřejné servery: AOPK (`gis.nature.cz`), ČÚZK (`ags.cuzk.gov.cz`),
ČHMÚ (`opendata.chmi.cz`), GBIF (`api.gbif.org`) a pokud je dostupná, geologická mapa ČGS (`mapy.geology.cz`).
Podklady k případu (dokumenty klienta, fotografie) se nikam neodesílají a zůstávají ve vaší složce; do těchto služeb
jdou jen čísla parcel a souřadnice záměru. Při psaní kapitol je zpracovává Claude jako při každé práci s vašimi soubory.
