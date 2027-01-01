#!/usr/bin/env python3
"""Sources: look something up on the internet, keep the copy in the case, and prove later that a claim was really read there.

The rule behind this module: what a public source can answer is not a point "to verify" for the user. The agent fetches
the source with this script (so the copy, the address, the time and a checksum are recorded in a manifest) and then
records what it read in `case.yaml → verified` with a verbatim quote. `check` opens the stored copy and looks for the
quote, so "verified" cannot be claimed without having fetched and read the source.

  sources.py law <case> <act> [--date YYYY-MM-DD] [--par 83a] [--id ID] [--refresh]
        current (or dated) wording of an act from the e-Sbírka open data (no key needed), cached in ~/.eko-posudky/cache
        and refreshed when older than 3 days; the copy is stored in the case as inputs/sources/<id>.txt
  sources.py law <case> --standard [--acts 114/1992,395/1992]   the acts every assessment may cite (114/1992, 395/1992, 189/2013, 289/1995, 283/2021); --acts narrows the list
  sources.py fetch <case> <url> --id ID [--title T]      any public web page / PDF / JSON; stores the raw file and a text copy
  sources.py redlist <case> "Latin name" ...            Red List category from the AOPK portal (stored as a source `redlist-<name>`)
  sources.py links <url> [--grep text]                  hyperlinks of a page (to find the PDF of a plan, standard or list)
  sources.py find <case> <id> "<phrase>"                 show the passages of a stored source that contain the phrase
  sources.py list <case>                                 what is stored (id, title, address, retrieved, checksum)
  sources.py refresh                                     refresh every cached act older than 3 days

case.yaml:
  verified:
    - id: zopk-83a                       # free label
      claim: "Obsah žádosti podle § 83a odst. 1 ZOPK"        # what the text of the document says because of this source
      source: zakon-114-1992               # id in the manifest
      quote: "údaje o přesném umístění a rozsahu záměru"      # verbatim from the stored text (diacritics/spacing ignored)
      where: "§ 83a odst. 1 písm. a)"      # optional
"""
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path

HOME = Path(os.environ.get("EKO_HOME", Path.home() / ".eko-posudky"))
CACHE = HOME / "cache" / "laws"
TTL = timedelta(days=3)
SPARQL = "https://opendata.eselpoint.gov.cz/sparql"
SK = "https://slovník.gov.cz/datový/sbírka/pojem/"
ELI = "https://opendata.eselpoint.gov.cz/esel-esb/eli/cz/sb/"
UA = "Mozilla/5.0 (X11; Linux x86_64; compatible; eko-posudky-plugin)"   # some state servers (ČÚZK geoportal) answer only browser-like agents
MIN_QUOTE = 25
MIN_SHORT_QUOTE = 8        # a quote shorter than MIN_QUOTE proves something only when it occurs exactly once in the stored text (e.g. the date in a decree heading)
# acts every assessment may cite (fetched together by `law <case> --standard`; collect does it too)
STANDARD = ["114/1992", "395/1992", "189/2013", "289/1995", "283/2021"]


# ---------------------------------------------------------------- helpers
def fold(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower())
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", s.replace("\u00a0", " ")).strip()


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class FetchError(SystemExit):
    """A readable one-line failure (the callers print it and exit 3); never a traceback."""


class _HttpsRedirect(urllib.request.HTTPRedirectHandler):
    """Some municipal sites redirect an https address to a plain http one; restricted networks only tunnel https, so follow it over https."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if newurl.startswith("http://"):
            newurl = "https://" + newurl[len("http://"):]
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_OPENER = urllib.request.build_opener(_HttpsRedirect)


def http_get(url: str, accept: str = "*/*", timeout: int = 120) -> tuple:
    req = urllib.request.Request(url, headers={"Accept": accept, "User-Agent": UA})
    host = urllib.parse.urlparse(url).netloc
    try:
        with _OPENER.open(req, timeout=timeout) as r:
            return r.read(), r.headers
    except urllib.error.HTTPError as ex:
        if ex.code >= 500:
            raise
        raise FetchError(f"[fetch] {host}: HTTP {ex.code} {ex.reason} - the page does not exist or refuses automated requests ({url[:120]})")
    except urllib.error.URLError as ex:
        why = str(ex.reason)
        hint = (" The network setting of this environment does not allow the host: ask the person to allow it (Claude cloud: environment network settings); "
                "on a normal computer check the connection and the address." if "403" in why or "Tunnel" in why else " Check the connection and the address.")
        raise FetchError(f"[fetch] {host}: cannot connect ({why}).{hint} Write what you tried into where_to_find; do not claim the source was read.")
    except TimeoutError:
        raise FetchError(f"[fetch] {host}: timed out after {timeout} s - try again later, or treat the point as unread")


def sparql(query: str) -> list:
    url = SPARQL + "?" + urllib.parse.urlencode({"query": query})
    body, _ = http_get(url, "application/sparql-results+json")
    return json.loads(body)["results"]["bindings"]


class _Text(HTMLParser):
    SKIP = {"script", "style", "noscript", "head"}
    BLOCK = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "table", "section", "article"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip += 1
        elif tag in self.BLOCK:
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP:
            self.skip = max(0, self.skip - 1)
        elif tag in self.BLOCK:
            self.out.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(data)


def html_to_text(raw: str) -> str:
    p = _Text()
    p.feed(raw)
    lines = (re.sub(r"[ \t\u00a0]+", " ", l).strip() for l in "".join(p.out).splitlines())
    return "\n".join(l for l in lines if l)


# ---------------------------------------------------------------- manifest
def manifest_path(case: Path) -> Path:
    return case / "inputs" / "sources" / "manifest.json"


def load_manifest(case: Path) -> list:
    p = manifest_path(case)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []


def save_entry(case: Path, entry: dict) -> None:
    items = [e for e in load_manifest(case) if e["id"] != entry["id"]] + [entry]
    p = manifest_path(case)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")


def text_of(case: Path, entry: dict) -> str:
    f = case / "inputs" / "sources" / (entry.get("text_file") or "")
    return f.read_text(encoding="utf-8") if entry.get("text_file") and f.exists() else ""


# ---------------------------------------------------------------- laws (e-Sbírka open data)
def parse_act(ref: str) -> tuple:
    """'114/1992', 'zákon č. 114/1992 Sb.', 'sb/1992/114' -> (number, year)."""
    m = re.search(r"(\d{4})\s*/\s*(\d+)", ref) if re.search(r"sb\s*/", ref, re.I) else None
    if m:
        return int(m.group(2)), int(m.group(1))
    m = re.search(r"(\d+)\s*/\s*(\d{4})", ref)
    if not m:
        sys.exit(f"law: cannot read the act number from '{ref}' (write e.g. 114/1992)")
    return int(m.group(1)), int(m.group(2))


def wordings(num: int, year: int) -> list:
    """[(effective from, effective to or '', uri)] of the consolidated wordings of the act, newest first."""
    act = f"{ELI}{year}/{num}"
    rows = sparql(f"""SELECT ?z ?od ?do WHERE {{ <{act}> <{SK}má-znění> ?z . ?z <{SK}účinnost-znění-od> ?od .
        OPTIONAL {{ ?z <{SK}účinnost-znění-do> ?do }} }}""")
    out = [(b["od"]["value"], b.get("do", {}).get("value", ""), b["z"]["value"]) for b in rows
           if re.match(r"\d{4}-\d\d-\d\d$", b["od"]["value"]) and not b["od"]["value"].startswith("0000")]
    if not out:
        sys.exit(f"law: act {num}/{year} Sb. not found in the e-Sbírka open data")
    return sorted(out, reverse=True)


def pick_wording(items: list, when: str) -> tuple:
    for od, do, uri in items:
        if od <= when and (not do or do >= when):
            return od, do, uri
    sys.exit(f"law: no wording effective on {when}")


def label(path: str) -> str:
    """norma/cast_7/hlava_3/par_83a/odst_1/pism_a/frag_1 -> '§ 83a odst. 1 písm. a)'"""
    parts = []
    for seg in path.split("/"):
        m = re.match(r"(par|odst|pism|bod|cl|priloha)_(.+)$", seg)
        if not m:
            continue
        kind, val = m.groups()
        parts.append({"par": f"§ {val}", "odst": f"odst. {val}", "pism": f"písm. {val})", "bod": f"bod {val}",
                      "cl": f"čl. {val}", "priloha": f"příloha {val}"}[kind])
    return " ".join(parts)


def read_fragments(uri: str) -> list:
    """All fragments of a wording. The endpoint cannot page past 10 000 rows with OFFSET and answers 500 for a page that is too heavy, so the
    pages are keyed on the order key of the last fragment read, and the page size is halved on a 500."""
    rows, last, size = [], "", 1000
    while True:
        flt = f'FILTER(STR(?ord) > "{last}")' if last else ""
        try:
            page = sparql(f"""SELECT ?fz ?ord ?txt WHERE {{ <{uri}> <{SK}má-fragment-znění> ?fz .
                ?fz <{SK}pořadí-fragmentu-znění-právního-aktu> ?ord ; <{SK}obsahuje-fragment> ?f .
                ?f <{SK}text-fragmentu> ?txt . {flt} }} ORDER BY ?ord LIMIT {size}""")
        except urllib.error.HTTPError as ex:
            if ex.code >= 500 and size > 50:
                size //= 2
                continue
            raise
        rows += page
        if len(page) < size:
            return rows
        last = page[-1]["ord"]["value"]


def render_law(rows: list) -> str:
    lines = []
    for b in rows:
        path = b["fz"]["value"].split("/dokument/", 1)[-1]
        txt = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", b["txt"]["value"]))).strip()
        if txt:
            lines.append(f"[{label(path) or path}] {txt}")
    return "\n".join(lines)


def get_law(num: int, year: int, when: str, refresh: bool = False) -> dict:
    """Cached text of the wording effective on `when`; refreshed when older than 3 days."""
    items = wordings(num, year)
    od, do, uri = pick_wording(items, when)
    CACHE.mkdir(parents=True, exist_ok=True)
    txt, meta = CACHE / f"{year}-{num}-{od}.txt", CACHE / f"{year}-{num}-{od}.json"
    fresh = False
    if txt.exists() and meta.exists() and not refresh:
        fresh = datetime.now(timezone.utc) - datetime.fromisoformat(json.loads(meta.read_text())["fetched_at"].replace("Z", "+00:00")) < TTL
    if not fresh:
        print(f"[law] reading {num}/{year} Sb., wording effective from {od} (e-Sbírka open data) ...", flush=True)
        text = render_law(read_fragments(uri))
        if len(text) < 500:
            sys.exit(f"law: the wording {od} of {num}/{year} came back (almost) empty: the e-Sbírka open data carry no text for it (seen with very new acts such as "
                     f"320/2026, whose annexes are tables). Read it on e-sbirka.gov.cz/sb/{year}/{num} or in the Collection of Laws PDF; "
                     f"`eko.py fetch <case> <pdf-url> --id <label>` stores a PDF; until it is read, what depends on it stays [OVĚŘIT]")
        txt.write_text(text, encoding="utf-8")
        meta.write_text(json.dumps({"fetched_at": now_iso(), "uri": uri, "od": od, "do": do}, ensure_ascii=False), encoding="utf-8")
    future = [o for o, _, _ in items if o > when]
    return {"text_file": txt, "from": od, "to": do, "uri": uri, "fetched_at": json.loads(meta.read_text())["fetched_at"],
            "future": sorted(future), "cached": fresh}


def cmd_law(case: Path, ref: str, when: str, par: str | None, sid: str | None, refresh: bool = False) -> int:
    num, year = parse_act(ref)
    info = get_law(num, year, when, refresh)
    default_id = f"zakon-{num}-{year}"
    sid = sid or (default_id if when == date.today().isoformat() else f"{default_id}-k-{when}")   # a dated wording never overwrites the current one
    dest = case / "inputs" / "sources" / f"{sid}.txt"
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(info["text_file"], dest)
    save_entry(case, {"id": sid, "kind": "law", "title": f"Zákon / předpis č. {num}/{year} Sb., znění účinné od {info['from']}"
                      + (f" do {info['to']}" if info["to"] else ""),
                      "url": info["uri"], "retrieved_at": info["fetched_at"], "file": dest.name, "text_file": dest.name,
                      "sha256": sha256(dest), "bytes": dest.stat().st_size, "effective_from": info["from"],
                      "effective_to": info["to"], "future_wordings": info["future"], "origin": "e-Sbírka otevřená data (opendata.eselpoint.gov.cz)"})
    print(f"[law] {sid}: {num}/{year} Sb., wording from {info['from']}" + (f" to {info['to']}" if info["to"] else " (current)")
          + f", {dest.stat().st_size // 1024} kB, {'cache' if info['cached'] else 'freshly read'} -> {dest}")
    if info["future"]:
        print(f"[law] NOTE: later wordings already published, effective from {', '.join(info['future'])} – name them in the document if they fall in the validity of the assessment")
    if par:
        want = "§ " + par.strip().lstrip("§ ").strip()
        for line in dest.read_text(encoding="utf-8").splitlines():
            lab = line[1:line.index("]")] if line.startswith("[") else ""
            if lab == want or lab.startswith(want + " "):
                print(line)
    return 0


def cmd_refresh() -> int:
    n = 0
    for meta in sorted(CACHE.glob("*.json")) if CACHE.exists() else []:
        year, num, od = meta.stem.split("-", 2)
        age = datetime.now(timezone.utc) - datetime.fromisoformat(json.loads(meta.read_text())["fetched_at"].replace("Z", "+00:00"))
        if age >= TTL:
            get_law(int(num), int(year), od, refresh=True)
            n += 1
    print(f"[refresh] {n} cached act(s) refreshed")
    return 0


# ---------------------------------------------------------------- any public page
def cmd_fetch(case: Path, url: str, sid: str, title: str | None) -> int:
    folder = case / "inputs" / "sources"
    folder.mkdir(parents=True, exist_ok=True)
    body, h = http_get(url, timeout=120)
    ctype = (h.get("Content-Type") or "").split(";")[0].strip().lower()
    ext = {"application/pdf": ".pdf", "text/html": ".html", "application/json": ".json", "text/xml": ".xml", "application/xml": ".xml",
           "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ".docx"}.get(ctype, ".bin")
    raw = folder / f"{sid}{ext}"
    raw.write_bytes(body)
    text_file = None
    if ext == ".pdf":
        t = folder / f"{sid}.txt"
        if shutil.which("pdftotext"):
            subprocess.run(["pdftotext", "-layout", str(raw), str(t)], check=False)
        if not (t.exists() and t.stat().st_size > 50):          # no poppler: pure-Python reader
            try:
                from pypdf import PdfReader
                t.write_text("\n".join((pg.extract_text() or "") for pg in PdfReader(str(raw)).pages), encoding="utf-8")
            except Exception as ex:
                print(f"[fetch] no text from the PDF ({ex}); a scanned PDF cannot be quoted - OCR it or treat the point as unread")
        text_file = t.name if t.exists() and t.stat().st_size > 50 else None
    elif ext == ".docx":
        t = folder / f"{sid}.txt"
        try:
            from docx import Document
            d = Document(str(raw))
            parts = [p.text for p in d.paragraphs] + [" | ".join(c.text for c in r.cells) for tb in d.tables for r in tb.rows]
            t.write_text("\n".join(parts), encoding="utf-8")
        except Exception as ex:
            print(f"[fetch] no text from the Word file ({ex})")
        text_file = t.name if t.exists() and t.stat().st_size > 50 else None
    elif ext in (".html", ".json", ".xml"):
        charset = re.search(r"charset=([\w-]+)", h.get("Content-Type") or "")
        s = body.decode(charset.group(1) if charset else "utf-8", errors="replace")
        t = folder / f"{sid}.txt"
        t.write_text(html_to_text(s) if ext == ".html" else s, encoding="utf-8")
        text_file = t.name
    save_entry(case, {"id": sid, "kind": "web", "title": title or url, "url": url, "retrieved_at": now_iso(), "file": raw.name,
                      "text_file": text_file, "sha256": sha256(raw), "bytes": len(body), "content_type": ctype})
    print(f"[fetch] {sid}: {len(body)//1024} kB {ctype}, text copy: {text_file or 'NONE (the quote check needs a text copy – scanned PDF? install poppler)'} -> {raw}")
    if text_file:       # what was really stored: the first lines, so a wrong document (a search hit for another area) is noticed at once
        head = " / ".join(l.strip() for l in (folder / text_file).read_text(encoding="utf-8", errors="replace").splitlines() if l.strip())[:220]
        print(f"[fetch] begins: {head}")
    return 0


class _Links(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links, self._href, self._text = [], None, []

    def handle_starttag(self, tag, attrs):
        if tag == "a" and dict(attrs).get("href"):
            self._href, self._text = dict(attrs)["href"], []

    def handle_data(self, data):
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self._href is not None:
            self.links.append((re.sub(r"\s+", " ", "".join(self._text)).strip(), self._href))
            self._href = None


def link_list(page: str, base: str) -> list:
    """[(text, absolute address)] of the hyperlinks of an HTML page, without duplicates."""
    p = _Links()
    p.feed(page)
    seen, out = set(), []
    for text, href in p.links:
        full = urllib.parse.urljoin(base, href)
        if full not in seen and not full.startswith(("javascript:", "mailto:")):
            seen.add(full)
            out.append((text, full))
    return out


def cmd_links(url: str, grep: str | None) -> int:
    """Hyperlinks of a page (text, absolute address), optionally filtered - to navigate a municipal or agency site without a browser."""
    body, h = http_get(url, timeout=120)
    charset = re.search(r"charset=([\w-]+)", h.get("Content-Type") or "")
    p = _Links()
    p.feed(body.decode(charset.group(1) if charset else "utf-8", errors="replace"))
    seen, n = set(), 0
    for text, href in p.links:
        full = urllib.parse.urljoin(url, href)
        if full in seen or full.startswith(("javascript:", "mailto:")):
            continue
        seen.add(full)
        if grep and fold(grep) not in fold(text + " " + full):
            continue
        print(f"{text[:90]:90s} {full}")
        n += 1
    print(f"[links] {n} link(s)")
    return 0 if n else 1


REDLIST = "https://portal23.nature.cz/redlist/v_cis_redlist.php?promka={q}&but_action=Vyhledat"


def cmd_redlist(case: Path, names: list) -> int:
    """Red List category of each species from the AOPK Red List portal (the 2017 national lists); the result page is stored as a source
    (`redlist-<name>`), so a `verified` record can quote the row: 'Euphorbia falcata | pryšec srpovitý | VU | Cévnaté rostliny'."""
    folder = case / "inputs" / "sources"
    folder.mkdir(parents=True, exist_ok=True)
    rc = 0
    for name in names:
        url = REDLIST.format(q=urllib.parse.quote_plus(name))
        body, _ = http_get(url, timeout=120)
        page = body.decode("utf-8", errors="replace")
        rows = []
        for tr in re.findall(r"<TR class=row[^>]*>(.*?)</TR>", page, re.S | re.I):
            cells = [html.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"<TD[^>]*>(.*?)</TD>", tr, re.S | re.I)]
            if len(cells) >= 5:
                rows.append(" | ".join(cells[1:5]))      # latin | czech | category | group
        sid = "redlist-" + re.sub(r"[^a-z0-9]+", "-", fold(name)).strip("-")
        if not rows and not ("promka" in page and "České jméno" in page):      # no rows AND no results table head: an error page or a changed layout, not an answer
            print(f"[redlist] {name}: the portal returned no result page (an error page or a changed layout); nothing stored. Try again later; "
                  "until then the Red List category stays [OVĚŘIT]")
            rc = 1
            continue
        # an EMPTY result page is stored as a dated statement, never as an empty file: "0 rows" says what the portal answered, and only that
        text = "\n".join(rows) if rows else (f"Portál Červených seznamů AOPK ČR odpověděl dne {now_iso()[:10]} na hledání „{name}“: 0 řádků "
                                              "(druh pod tímto zápisem v Červených seznamech nenalezen; jiný pravopis nebo synonymum nelze vyloučit).")
        txt = folder / f"{sid}.txt"
        txt.write_text(text, encoding="utf-8")
        save_entry(case, {"id": sid, "kind": "web", "title": f"Červené seznamy AOPK ČR – hledání „{name}“", "url": url, "retrieved_at": now_iso(),
                          "file": txt.name, "text_file": txt.name, "sha256": sha256(txt), "bytes": txt.stat().st_size, "content_type": "text/plain",
                          "origin": "result page of portal23.nature.cz/redlist reduced to its rows"})
        hit = [r for r in rows if fold(r).startswith(fold(name))]
        print(f"[redlist] {name}: " + ("; ".join(hit) if hit else ("rows: " + "; ".join(rows[:3]) if rows else "portal answered with 0 rows for this spelling (not found; a synonym or another spelling is possible, so write \"not found under this name\", not \"not threatened\")")) + f"  [{sid}]")
        # a species that is not on the Red Lists is an answer, not a failure: the exit code stays 0 (an unreachable portal raises FetchError)
    return rc


def cmd_find(case: Path, sid: str, phrase: str) -> int:
    e = next((x for x in load_manifest(case) if x["id"] == sid), None)
    if not e:
        sys.exit(f"find: no source '{sid}' in the manifest (see: list)")
    text = text_of(case, e)
    f = fold(phrase)
    hits = 0
    for line in text.splitlines():
        if f in fold(line):
            print(line[:400])
            hits += 1
    print(f"[find] {hits} line(s) in {sid}")
    return 0 if hits else 1


def cmd_remove(case: Path, sid: str) -> int:
    """Take a wrongly stored source out of the manifest (and move its files to inputs/sources/_removed/). A `verified` record that cites it fails `check`."""
    man = load_manifest(case)
    hit = [e for e in man if e["id"] == sid]
    if not hit:
        sys.exit(f"remove: no source '{sid}' in the manifest (see: eko.py sources <case>)")
    folder = case / "inputs" / "sources"
    (folder / "_removed").mkdir(exist_ok=True)
    for key in ("file", "text_file"):
        f = folder / str(hit[0].get(key) or "")
        if hit[0].get(key) and f.exists():
            f.rename(folder / "_removed" / f.name)
    manifest_path(case).write_text(json.dumps([e for e in man if e["id"] != sid], ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[remove] {sid} taken out of the manifest; files kept in inputs/sources/_removed/")
    return 0


def cmd_list(case: Path) -> int:
    for e in load_manifest(case):
        print(f"{e['id']:28s} {e['retrieved_at']}  {e['sha256'][:10]}  {e['title'][:70]}\n{'':28s} {e['url']}")
    return 0


# ---------------------------------------------------------------- evidence (used by check.py and overeni.py)
def verified_entries(cfg: dict) -> list:
    return [dict(v) for v in (cfg.get("verified") or []) if isinstance(v, dict)]


def check_evidence(case: Path, cfg: dict) -> tuple:
    """(problems, notes): every `verified` record must point to a stored, unchanged source that contains its quote."""
    problems, notes = [], []
    man = {e["id"]: e for e in load_manifest(case)}
    seen = set()
    for v in verified_entries(cfg):
        vid = str(v.get("id") or "?")
        if vid in seen:
            problems.append(f"verified '{vid}': duplicate id")
        seen.add(vid)
        miss = [k for k in ("id", "claim", "source", "quote") if not str(v.get(k) or "").strip()]
        if miss:
            problems.append(f"verified '{vid}': missing {', '.join(miss)}")
            continue
        e = man.get(str(v["source"]))
        if not e:
            problems.append(f"verified '{vid}': source '{v['source']}' is not in inputs/sources/manifest.json – fetch it with eko.py law / fetch first, do not claim a source you did not open")
            continue
        f = case / "inputs" / "sources" / e["file"]
        if not f.exists() or sha256(f) != e["sha256"]:
            problems.append(f"verified '{vid}': the stored copy of '{e['id']}' is missing or changed since it was fetched (checksum differs)")
            continue
        text = text_of(case, e)
        if not text:
            problems.append(f"verified '{vid}': '{e['id']}' has no text copy to look the quote up in")
            continue
        q = str(v["quote"])
        fq, ftext = fold(q), fold(text)
        if len(fq) < MIN_SHORT_QUOTE:
            problems.append(f"verified '{vid}': the quote is too short to prove anything (at least {MIN_SHORT_QUOTE} characters, and {MIN_QUOTE} unless it occurs once in the stored text)")
        elif fq not in ftext:
            problems.append(f"verified '{vid}': the quote was not found in '{e['id']}' – copy it verbatim from the stored text (eko.py find)")
        elif len(fq) < MIN_QUOTE and ftext.count(fq) != 1:
            problems.append(f"verified '{vid}': a quote under {MIN_QUOTE} characters has to occur exactly once in the stored text, '{e['id']}' has it {ftext.count(fq)} times – quote a longer passage")
        if e.get("kind") == "law":
            age = datetime.now(timezone.utc) - datetime.fromisoformat(e["retrieved_at"].replace("Z", "+00:00"))
            if age > TTL:
                notes.append(f"source '{e['id']}' (law) was read {age.days} days ago – refresh: eko.py law <case> <act>")
            if e.get("future_wordings"):
                notes.append(f"'{e['id']}': later wording(s) effective from {', '.join(e['future_wordings'])} already published – make sure the document says which wording it relies on")
    return problems, list(dict.fromkeys(notes))


CITE = re.compile(r"§\s*(\d+[a-z]?)((?:\s*odst\.\s*\d+)?)((?:\s*písm\.\s*[a-z]\))?)\s*(?:zákona\s+)?ZOPK")


def check_citations(case: Path, cfg: dict, text: str) -> tuple:
    """(problems, notes) for the legal citations of a document: with a citation of the nature-protection act in the text there has to be a
    stored wording of it, and every cited provision has to exist in that wording (a made-up paragraph number is caught here)."""
    cites = sorted({(m.group(1), re.sub(r"\s+", " ", m.group(2)).strip(), re.sub(r"\s+", " ", m.group(3)).strip()) for m in CITE.finditer(text)})
    if not cites and not re.search(r"§\s*\d", text):
        return [], []
    laws = [e for e in load_manifest(case) if e.get("kind") == "law"]
    zopk = next((e for e in laws if e["id"] == "zakon-114-1992"), None)
    if not laws:
        if str(cfg.get("law_not_fetched") or "").strip():
            return [], [f"no legal wording fetched: {cfg['law_not_fetched']}"]
        return ["the text cites provisions (§) but no wording of any act is stored in the case: run `eko.py law <case> --standard` "
                "(or `eko.py law <case> 114/1992`) and quote from it; if the host is unreachable, write the reason into case.yaml → law_not_fetched"], []
    problems, notes = [], []
    if cites and not zopk:
        problems.append("the text cites the nature-protection act (ZOPK) but its wording is not stored: run `eko.py law <case> 114/1992`")
    elif zopk:
        labels = set()
        for line in text_of(case, zopk).splitlines():
            if line.startswith("["):
                labels.add(line[1:line.index("]")])
        for par, odst, pism in cites:
            parts = [f"§ {par}"] + ([odst] if odst else []) + ([pism] if pism else [])
            lab = " ".join(parts)
            if not any(l == lab or l.startswith(lab + " ") for l in labels):
                problems.append(f"the text cites {lab} ZOPK, but that provision does not exist in the stored wording effective from {zopk.get('effective_from')} "
                                "(wrong number, repealed, or a different act) - look it up with `eko.py law <case> 114/1992 --par N`")
        for later in (e for e in laws if e["id"].startswith("zakon-114-1992-od-")):     # a cited provision that a published later wording removes or renumbers
            lab_later = {l[1:l.index("]")] for l in text_of(case, later).splitlines() if l.startswith("[")}
            for par, odst, pism in cites:
                lab = " ".join([f"§ {par}"] + ([odst] if odst else []) + ([pism] if pism else []))
                if any(l == lab or l.startswith(lab + " ") for l in labels) and not any(l == lab or l.startswith(lab + " ") for l in lab_later):
                    notes.append(f"{lab} ZOPK exists in the current wording but not in the wording effective from {later.get('effective_from')} - say so in the text")
    return problems, list(dict.fromkeys(notes))


def rows_for_list(case: Path, cfg: dict) -> list:
    """[(claim, where, source title, url, retrieved, quote)] of the verified records, for the list document."""
    man = {e["id"]: e for e in load_manifest(case)}
    out = []
    for v in verified_entries(cfg):
        e = man.get(str(v.get("source")), {})
        out.append((str(v.get("claim", "")), str(v.get("where", "")), e.get("title", "?"), e.get("url", ""),
                    str(e.get("retrieved_at", ""))[:10], str(v.get("quote", ""))))
    return out


def main(argv: list) -> int:
    if not argv:
        print(__doc__)
        return 2
    cmd, rest = argv[0], argv[1:]

    def opt(name, default=None):
        if name in rest:
            i = rest.index(name)
            val = rest[i + 1] if i + 1 < len(rest) else default
            del rest[i:i + 2]
            return val
        return default

    if cmd == "refresh":
        return cmd_refresh()
    if cmd == "law":
        when, par, sid = opt("--date", date.today().isoformat()), opt("--par"), opt("--id")
        refresh = "--refresh" in rest
        if refresh:
            rest.remove("--refresh")
        if "--standard" in rest:
            rest.remove("--standard")
            bad = 0
            acts = [x.strip() for x in (opt("--acts") or "").split(",") if x.strip()] or STANDARD
            for act in acts:
                try:
                    cmd_law(Path(rest[0]), act, when, None, None, refresh)
                    num_, year_ = parse_act(act)       # also the next published wording, when one exists: the assessment may fall under it
                    later = [o for o, _, _ in wordings(num_, year_) if o > when]
                    if later:
                        cmd_law(Path(rest[0]), act, min(later), None, f"zakon-{num_}-{year_}-od-{min(later)}", refresh)
                except SystemExit as ex:
                    print(f"[law] {act}: {ex}")
                    bad += 1
            return 3 if bad else 0
        return cmd_law(Path(rest[0]), rest[1], when, par, sid, refresh)
    if cmd == "fetch":
        sid, title = opt("--id"), opt("--title")
        if not sid:
            sys.exit("fetch: --id is required (a short label, e.g. uzemni-plan)")
        return cmd_fetch(Path(rest[0]), rest[1], sid, title)
    if cmd == "redlist":
        return cmd_redlist(Path(rest[0]), rest[1:])
    if cmd == "links":
        grep = opt("--grep")
        return cmd_links(rest[0], grep)
    if cmd == "find":
        return cmd_find(Path(rest[0]), rest[1], " ".join(rest[2:]))
    if cmd == "list":
        return cmd_list(Path(rest[0]))
    if cmd == "remove":
        return cmd_remove(Path(rest[0]), rest[1])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
