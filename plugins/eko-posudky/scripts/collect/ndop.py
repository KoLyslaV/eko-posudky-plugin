# -*- coding: utf-8 -*-
"""Výpis Nálezové databáze ochrany přírody (NDOP, AOPK ČR) pro katastrální území.

Spouští se přes `eko.py ndop <případ>`; sama o sobě:
  python3 ndop.py --ku "Název k. ú." [--ku "Jiné k. ú."] --od 2016 --out inputs/occurrence --profile ~/.eko-posudky/ndop-profile [--login]

Přihlášení (uživatelské jméno a heslo ISOP skript NIKDY neukládá ani nevypisuje):
  1. jednou `--login`: otevře se okno prohlížeče, uživatel se do ISOP přihlásí sám (zaškrtnout „Trvale přihlásit“);
     přihlášení zůstane v samostatném profilu prohlížeče (--profile). Další běhy jsou bez okna.
  2. bez dohledu: proměnné prostředí NDOP_USER a NDOP_PASS (účet ISOP); jen pro tento proces.
Bez přihlášení skript skončí s kódem 4 a posudek jde dál bez exportu (viz workflow.md).

Výstup do --out:
  ndop_vse.csv        všechny pozitivní nálezy (ID, druh, lokalizace, datum, autor, kategorie)
  ndop_vyznamne.csv   druhy s kategorií vyhl. 395/1992 (KO/SO/O) nebo Červeného seznamu
  ndop.md             tabulka významných druhů pro posudek + souhrn a nepůvodní druhy
Kategorie se zjišťují samostatnými dotazy NDOP pro každou kategorii (KO, SO, O, CR, EN, VU, NT).
Přístupová práva účtu určují, co NDOP vrátí (veřejný přístup neobsahuje zvláště chráněné druhy a vyšší kategorie ohrožení,
plný přístup mají autorizované osoby na základě smlouvy s AOPK ČR) – chybějící záznam tedy neznamená absenci druhu.
Licence dat: CC BY-SA 4.0, citovat podle Citačních pravidel ND OP.
Závislosti: playwright; prohlížeč Chrome nebo Edge (jinak se stáhne Chromium).
"""
import argparse
import csv
import json
import datetime as dt
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FIND = 'https://portal23.nature.cz/nd/find.php?akce=seznam&opener=&vztazne_id=0'
KAT = [('KO', 'rfKO'), ('SO', 'rfSO'), ('O', 'rfO'),
       ('CR', 'rfCcsCR'), ('EN', 'rfCcsEN'), ('VU', 'rfCcsVU'), ('NT', 'rfCcsNT')]
NEPUV = [('BL', 'rfBL'), ('GL', 'rfGL'), ('WL', 'rfWL')]


def _routes(page):
    vend = os.path.join(HERE, 'vendor')
    if not os.path.isdir(vend):       # jQuery z CDN je dostupné na běžné síti; lokální kopie jen pro sítě, které CDN blokují
        return
    page.route('**/code.jquery.com/jquery-1.12.4.min.js', lambda r: r.fulfill(
        content_type='application/javascript', path=os.path.join(vend, 'jquery-1.12.4.min.js')))
    page.route('**/code.jquery.com/ui/1.12.1/jquery-ui.min.js', lambda r: r.fulfill(
        content_type='application/javascript', path=os.path.join(vend, 'jquery-ui-1.12.1.min.js')))
    page.route('**/js.arcgis.com/**', lambda r: r.fulfill(content_type='application/javascript', body=''))


def _goto(page, url, n=4):
    for _ in range(n):
        try:
            page.goto(url, timeout=60000)
            if 'upstream request failed' not in page.content():
                return
        except Exception:
            pass
        page.wait_for_timeout(4000)
    raise RuntimeError('portál NDOP neodpovídá (%s); zkuste to později nebo vložte export ručně' % url)


LOGIN_URL = 'https://login.nature.cz/login.php?appid=59'


def logged_in(page):
    _goto(page, 'https://portal23.nature.cz/nd')
    return 'Nepřihlášený' not in page.inner_text('body')


def sso_refresh(page):
    """Přihlašovací stránka ISOP s platným přihlášením (cookie login.nature.cz) uživatele rovnou přesměruje zpět do portálu
    a vydá novou relaci portálu; bez toho by uložená relace portálu mohla být na serveru už neplatná."""
    _goto(page, LOGIN_URL)
    page.wait_for_timeout(6000)
    return 'login.nature.cz' not in page.url and logged_in(page)


def accept_license(page):
    _goto(page, 'https://portal23.nature.cz/nd/find.php')
    if page.locator('#searchButton').count():           # licenční ujednání
        page.locator('#searchButton').click()
        page.wait_for_timeout(5000)


def login_with_password(page, user, pwd):
    _goto(page, LOGIN_URL)
    page.locator('input[type=text]:visible').first.fill(user)
    page.locator('input[type=password]:visible').first.fill(pwd)
    page.keyboard.press('Enter')
    page.wait_for_timeout(6000)
    if not logged_in(page):
        raise RuntimeError('Přihlášení do ISOP se nezdařilo')


def login_interactive(page, wait_s=300):
    """Okno prohlížeče je viditelné; uživatel zadá jméno a heslo přímo na stránce ISOP, skript jen čeká."""
    _goto(page, LOGIN_URL)
    print('Přihlaste se v otevřeném okně prohlížeče (nejlépe se zaškrtnutím „Trvale přihlásit“). Čekám až %d s ...' % wait_s, flush=True)
    for _ in range(wait_s // 3):
        page.wait_for_timeout(3000)
        try:
            if 'login.nature.cz' not in page.url:
                break
        except Exception:
            raise RuntimeError('Okno prohlížeče bylo zavřeno před přihlášením')
    if not logged_in(page):
        raise RuntimeError('Přihlášení do ISOP se nezdařilo nebo vypršel čas')


class LoginNeeded(RuntimeError):
    pass


def query(page, ku_list, od, checks=()):
    _goto(page, FIND)
    page.evaluate("()=>openModal('multiple')")
    for ku in ku_list:
        page.fill('#modalSearchInput', ku)
        page.locator('#modalSearchButton').click()
        page.wait_for_timeout(5000)
        hit = page.locator('#searchResultsList').get_by_text(re.compile('^' + re.escape(ku) + r' \['))
        if not hit.count():
            raise RuntimeError(f'Katastrální území „{ku}“ v NDOP nenalezeno')
        hit.first.click()
        page.wait_for_timeout(1000)
    page.evaluate("()=>{document.getElementById('aopkModal').style.display='none'}")
    page.fill('#rfDatumOd', f'1.1.{od}')
    page.select_option('select[name=pagesizeX]', '1000')
    names = [n for _, n in KAT + NEPUV]
    for name in names:                                   # NDOP si pamatuje poslední filtr
        loc = page.locator(f'input[name={name}]')
        if loc.count() and loc.is_checked():
            loc.uncheck()
    for name in checks:
        page.check(f'input[name={name}]')
    page.locator('#query').click()
    page.wait_for_timeout(12000)
    txt = page.inner_text('body')
    m = re.search(r'Zobrazen [\d.]+ - [\d.]+\. záznam ze ([\d\s ]+)', txt)
    total = int(re.sub(r'\D', '', m.group(1))) if m else 0
    rows = []
    for tr in page.query_selector_all('tr'):
        raw = [c.inner_text() for c in tr.query_selector_all('td')]
        td = [re.sub(r'\s+', ' ', c).strip() for c in raw]
        if len(td) >= 5:
            parts = [x.strip() for x in raw[4].split('\n') if x.strip()]
            td[4] = (parts[0] + '|' + ' '.join(parts[1:])) if parts else '|'
        if len(td) >= 9 and td[1].isdigit():
            rows.append(td)
    return total, rows


def _date(txt):
    """Datum nálezu z NDOP („d.m.rrrr“, někdy s časem) jako datum; text bez celého data je nejstarší."""
    m = re.match(r'\s*(\d{1,2})\.\s*(\d{1,2})\.\s*(\d{4})', txt or '')
    return dt.date(int(m.group(3)), int(m.group(2)), int(m.group(1))) if m else dt.date.min


def _last(nalezy):
    """Poslední nález podle data (ne podle textu: „4.3.2017“ je v textovém pořadí větší než „22.3.2025“)."""
    return max(nalezy, key=lambda n: _date(n['od']))


def parse(td):
    latin, _, cesky = td[4].partition('|')
    return {'id': td[1], 'latin': latin.strip(), 'cesky': cesky.strip(), 'lokalizace': td[5], 'od': td[6],
            'do': td[7], 'autor': td[8]}


def headless_ua(ctx):
    """Bezokenní prohlížeč se jinak hlásí jako „HeadlessChrome“; portál ho pak může brát jinak než okno."""
    try:
        pg = ctx.pages[0] if ctx.pages else ctx.new_page()
        ua = pg.evaluate('navigator.userAgent')
        if 'Headless' in ua:
            ctx.set_extra_http_headers({'User-Agent': ua.replace('HeadlessChrome', 'Chrome')})
            return True
    except Exception:
        pass
    return False


def restore_session(ctx, path):
    """Cookies bez data vypršení (session cookies) Chromium po zavření prohlížeče zahodí, proto se přihlášení ukládá zvlášť."""
    try:
        with open(path, encoding='utf-8') as f:
            cookies = json.load(f).get('cookies', [])
        if cookies:
            ctx.add_cookies(cookies)
        return len(cookies)
    except (OSError, ValueError) as e:
        print('NDOP: uložené přihlášení nelze načíst (%s)' % type(e).__name__)
        return 0


def save_session(ctx, path):
    """Uloží cookies přihlášení pro příští běh; soubor je stejně citlivý jako heslo k relaci – jen pro uživatele, nikdy do gitu ani do logu."""
    try:
        ctx.storage_state(path=path)
        os.chmod(path, 0o600)
    except Exception:
        pass


def launch(pw, profile, headless=True):
    """Trvalý profil prohlížeče: nainstalovaný Chrome, nebo Edge, jinak Chromium od Playwrightu (stáhne se jednou)."""
    base = {'user_data_dir': profile, 'headless': headless, 'viewport': {'width': 1500, 'height': 1100}}
    if os.environ.get('HTTPS_PROXY'):
        base['proxy'] = {'server': os.environ['HTTPS_PROXY']}
    exe = '/opt/pw-browsers/chromium'
    tries = [{'executable_path': exe}] if os.path.exists(exe) else [{'channel': 'chrome'}, {'channel': 'msedge'}, {}]
    last = None
    for extra in tries + [None]:
        if extra is None:                                   # nic nenalezeno: stáhnout Chromium a zkusit ještě jednou
            import subprocess
            print('Stahuji prohlížeč Chromium (jednorázově) ...', flush=True)
            subprocess.run([sys.executable, '-m', 'playwright', 'install', 'chromium'], check=False)
            extra = {}
        try:
            return pw.chromium.launch_persistent_context(**base, **extra)
        except Exception as e:                              # prohlížeč není nainstalován
            last = e
    raise RuntimeError('Nepodařilo se spustit prohlížeč: %s' % str(last)[:200])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--ku', action='append', required=True, help='název k. ú. přesně jako v NDOP')
    ap.add_argument('--od', type=int, default=dt.date.today().year - 10)
    ap.add_argument('--out', default='vystup_ndop')
    ap.add_argument('--profile', default=os.path.join(os.path.expanduser('~'), '.eko-posudky', 'ndop-profile'),
                    help='samostatný profil prohlížeče, kde zůstává přihlášení do ISOP')
    ap.add_argument('--login', action='store_true', help='otevřít okno a nechat uživatele přihlásit se (jednou)')
    a = ap.parse_args()
    user, pwd = os.environ.get('NDOP_USER'), os.environ.get('NDOP_PASS')
    os.makedirs(a.out, exist_ok=True)
    os.makedirs(a.profile, exist_ok=True)
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        sys.exit('Chybí balíček playwright (python -m pip install playwright); přes eko.py ndop se doinstaluje sám.')
    with sync_playwright() as pw:
        ctx = launch(pw, a.profile, headless=not a.login)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        _routes(page)
        state = a.profile.rstrip('/\\') + '-session.json'
        if headless_ua(ctx):
            pass
        n = restore_session(ctx, state)
        print('NDOP: obnoveno cookies z předchozího přihlášení: %d' % n, flush=True)
        try:
            if a.login:
                login_interactive(page)
            elif not logged_in(page) and not sso_refresh(page):
                if user and pwd:
                    login_with_password(page, user, pwd)
                else:
                    try:                                    # jen názvy domén a počty, nikdy hodnoty cookies
                        from collections import Counter
                        print('NDOP: diagnostika – adresa %s, cookies podle domén: %s' % (page.url.split('?')[0], dict(Counter(c['domain'] for c in ctx.cookies()))))
                    except Exception:
                        pass
                    ctx.close()
                    print('NDOP: nejsem přihlášena do ISOP. Spusťte jednou `eko.py ndop <případ> --login` a přihlaste se v okně, '
                          'nebo vložte export z portálu (Filtr nálezových dat → export) do inputs/occurrence/. Posudek může pokračovat bez něj.')
                    sys.exit(4)
            accept_license(page)
            save_session(ctx, state)
        except RuntimeError as e:
            ctx.close()
            print('NDOP:', e)
            sys.exit(5)
        total, rows = query(page, a.ku, a.od)
        print(f'NDOP: {total} pozitivních nálezů od {a.od} ({", ".join(a.ku)})')
        if total > len(rows):
            print(f'Pozn.: celkový výpis zobrazuje {len(rows)} z {total} záznamů (ndop_vse.csv je neúplný); významné druhy se berou z dotazů po kategoriích.')
        recs = [parse(r) for r in rows]
        kat, krec = {}, {}
        for k, name in KAT + NEPUV:
            tot_k, rr = query(page, a.ku, a.od, (name,))
            for r in rr:
                x = parse(r)
                kat.setdefault(x['latin'], set()).add(k)
                krec[x['id']] = x                      # nálezy z kategoriálních dotazů (nezávisle na limitu 1000)
            print(f'  {k}: {len({parse(r)["latin"] for r in rr})} druhů' + (f' (POZOR: {tot_k} záznamů, zobrazeno {len(rr)})' if tot_k > len(rr) else ''))
        ctx.close()
    with open(os.path.join(a.out, 'ndop_vse.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(recs[0].keys()) + ['kategorie'] if recs else ['id'])
        w.writeheader()
        for r in recs:
            w.writerow({**r, 'kategorie': ','.join(sorted(kat.get(r['latin'], [])))})
    vyz = {}
    for r in krec.values():
        k = kat.get(r['latin'], set()) - {'BL', 'GL', 'WL'}
        if k:
            v = vyz.setdefault(r['latin'], {'cesky': r['cesky'], 'kat': k, 'nalezy': []})
            v['nalezy'].append(r)
    with open(os.path.join(a.out, 'ndop_vyznamne.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['latin', 'cesky', 'kategorie', 'pocet', 'lokalizace', 'posledni', 'autori'])
        for lat, v in sorted(vyz.items()):
            w.writerow([lat, v['cesky'], ','.join(sorted(v['kat'])), len(v['nalezy']),
                        '; '.join(sorted({n['lokalizace'] for n in v['nalezy']}))[:300],
                        _last(v['nalezy'])['od'].split()[0], '; '.join(sorted({n['autor'] for n in v['nalezy']}))])
    dnes = dt.date.today().strftime('%-d. %-m. %Y')
    with open(os.path.join(a.out, 'ndop.md'), 'w', encoding='utf-8') as f:
        f.write(f'# NDOP – {", ".join(a.ku)}, {a.od}–{dt.date.today().year} (dotaz {dnes})\n\n')
        f.write(f'Pozitivních nálezů: {total}. Kategorie: vyhl. č. 395/1992 Sb. (KO/SO/O), Červený seznam (CR/EN/VU/NT).\n\n')
        f.write('| Druh | Kategorie | Nálezů | Lokalizace (NDOP) | Poslední nález, autor |\n|-|-|-|-|-|\n')
        for lat, v in sorted(vyz.items(), key=lambda x: (min('KSO'.find(k[0]) if k in ('KO', 'SO', 'O') else 9 for k in x[1]['kat']), x[0])):
            last = _last(v['nalezy'])
            lok = '; '.join(sorted({n['lokalizace'] for n in v['nalezy']}))
            f.write(f"| {v['cesky']} (*{lat}*) | {', '.join(sorted(v['kat']))} | {len(v['nalezy'])} | {lok[:160]} | {last['od']}, {last['autor']} |\n")
        nep = sorted({r['latin'] + ' – ' + r['cesky'] for r in krec.values() if kat.get(r['latin'], set()) & {'BL', 'GL', 'WL'}})
        if nep:
            f.write('\n**Nepůvodní druhy (černý/šedý/varovný seznam):** ' + '; '.join(nep) + '\n')
        f.write('\nZdroj: Nálezová databáze ochrany přírody, AOPK ČR (portal23.nature.cz/nd), dotaz ' + dnes +
                '. Lokalizace a vztah k záměru je nutné vyhodnotit (vzdálenost, biotop).\n')
    print('Hotovo:', a.out)


if __name__ == '__main__':
    main()
