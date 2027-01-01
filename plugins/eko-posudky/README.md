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
| Posudek ptáků a netopýrů (`pn`, 7 kapitol podle ukázky biologa) | vyzkoušeno na jednom případu (jedna březnová návštěva, bez terénních dat o netopýrech); osnova a obsah kapitol jsou z jedné ukázky, proto je biolog prohlíží pozorněji |

Z jednoho případu může vzniknout více dokumentů najednou (například biologické posouzení a krajinný ráz).

## Co plugin potřebuje od vás

- **Povinně:** popis záměru (projektová dokumentace nebo výkres) a parcely (katastrální území a čísla parcel).
- **Pokud existují:** výzva orgánu ochrany přírody, fotografie z terénu, terénní poznámky (data návštěv, nálezy druhů),
  export z NDOP (nebo jen přihlášení do ISOP – plugin si export stáhne sám přes `eko.py ndop`: otevře se okno a vy se při každém stažení přihlásíte sami, heslo plugin nikdy nevidí), půdorys nebo obrys stavby, dřívější verze posudku, export z jiného nástroje (například ATI Fusion).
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
`out/overeni.pdf` (místa k ověření: kde se v textu projeví, proč to nevíme, kde to zjistit a jak to čte čistý text; na konci oddíl „Dohledáno z veřejných zdrojů“ s adresou, datem
stažení a doslovnou citací). Dále `out/review-notes-<dokument>.md` s body `[OVĚŘIT]` a chybějícími podklady.

Co je veřejně na internetu, plugin dohledá a přečte sám (skill `dohledani-zdroju`): znění zákonů a vyhlášek z otevřených dat e-Sbírky (bez klíče, ukládá se do
`~/.eko-posudky/cache` a po 3 dnech se obnoví), parcely z RÚIAN, vrstvy AOPK a další. Kopie zdroje se uloží do případu (`inputs/sources/`) s adresou, časem a kontrolním součtem
a `check` ověří, že doslovná citace z `case.yaml → verified` v uložené kopii opravdu je a že každý citovaný § ZOPK v zákoně existuje. Na seznamu míst k ověření
zůstává jen to, co internet nezodpoví: buď je potřeba váš přístup (například přihlášení do ISOP/NDOP – označeno „Přístup“), nebo musí rozhodnout člověk („Člověk“).

Každý druh informace z internetu má svůj postup a příkaz (soupis je v `skills/dohledani-zdroju/zdroje.yaml`, včetně toho, co se opravdu spustilo a kde): `eko.py law` (zákony), `redlist` (Červené seznamy),
`sppk` (standardy péče AOPK), `zup` (platný územní plán z rejstříku NGÚP a jeho dokumenty), `usop` (nařízení krajů o chráněných územích a přírodních parcích), `pamatky` (památky z otevřených dat NPÚ),
`archiv` (letecké snímky od 1950 a staré mapy) a `probe` (živá kontrola, které servery na tomto počítači odpovídají). Weby, které se chrání proti robotům, plugin neobchází: řekne to a uvede, který soubor má uložit člověk.

## Omezení – co plugin nedělá

- Neprovádí terénní šetření; hodnotí jen to, co biolog zaznamenal. Jedna podzimní návštěva = chybějící jarní a letní
  sezóna je v posudku výslovně uvedena a vede k opatření (kontrolní průzkum).
- Nenahrazuje autorizovanou osobu: klasifikace znaků krajinného rázu, stupně vlivu a závěr jsou návrh.
- Znění zákonů plugin čte z otevřených dat e-Sbírky; že citovaný paragraf existuje, hlídá `check`, že je to ten správný pro dané tvrzení, posoudí autorizovaná osoba. Placené normy (ČSN) stáhnout nelze.
- Data případu (podklady klienta) do pluginu ani do gitu nepatří.

## Obsah

- `skills/posudek/` – postup a odborná pravidla (`SKILL.md` s neměnnými pravidly a fázemi, `references/` se čtou po fázích a podle typu dokumentu)
- `skills/dohledani-zdroju/` – kde a jak dohledat veřejné zdroje, jak je uložit a doložit, že byly přečteny
- `agents/posudek-reviewer.md` – nezávislý kontrolor: před předáním znovu přečte kapitoly proti datům (jen čte a hlásí, nic neupravuje)
- `scripts/eko.py` – jediný vstup pro všechny deterministické kroky (`doctor`, `profile`, `new-case`, `collect`, `ndop`,
  `proximity`, `analyze`, `build`, `check`, `law`, `fetch`, `find`, `sources`, `probe` a další; úplný výpis ukáže `eko.py` bez argumentů)
- `scripts/collect/` – sběr dat (AOPK, ČÚZK, ČHMÚ, GBIF), `analyze_base.py`, `build_docx.py`, `check.py`

## Odkud plugin bere data

Při sběru dat se plugin připojuje na veřejné servery, například AOPK (`gis.nature.cz`), ČÚZK (`ags.cuzk.gov.cz`),
ČHMÚ (`opendata.chmi.cz`), GBIF (`api.gbif.org`), e-Sbírku (`opendata.eselpoint.gov.cz`) a pokud je dostupná, geologickou mapu ČGS (`mapy.geology.cz`).
Úplný soupis 22 druhů zdrojů je v `skills/dohledani-zdroju/zdroje.yaml`, živou kontrolu dostupnosti dělá `eko.py probe`.
Podklady k případu (dokumenty klienta, fotografie) se nikam neodesílají a zůstávají ve vaší složce; do těchto služeb
jdou jen čísla parcel a souřadnice záměru. Při psaní kapitol je zpracovává Claude jako při každé práci s vašimi soubory.
