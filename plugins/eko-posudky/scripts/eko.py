#!/usr/bin/env python3
"""Launcher of the eko-posudky plugin: one entry point for every deterministic step of the workflow.

Runs with any Python 3.10+ (standard library only); the first call creates a private virtual environment in
~/.eko-posudky/venv (or $EKO_HOME/venv), installs requirements.txt there and re-executes itself inside it.

  eko.py doctor                                   check Python packages, LibreOffice, poppler, network hosts
  eko.py profile [--jmeno ... --adresa ... --ico ... --autorizace ...]   show / save the author's identity (reused by every case)
  eko.py new-case <case_dir> --name "<záměr>" [--docs bp,kr,par67,pn]   scaffold a case folder with case.yaml template
  eko.py collect <case_dir> --parcely "k.ú.: 1/1, st. 2" [--vyska 8.4] [--okruh 2000] [--krajina] [--gbif] [--typ pn]
  eko.py ndop <case_dir> [--ku "Název k. ú." ...] [--od 2016] [--login]   NDOP export of the user's own ISOP account -> inputs/occurrence/
  eko.py ndop-import <case_dir> <ndop.md>        NDOP summary table (Markdown) -> inputs/occurrence/ndop.csv
  eko.py georef <case_dir> --vertices | --image <situation.png> --anchors ... --polygon/--line ...   situation drawing -> footprint GeoJSON
  eko.py proximity <case_dir> [footprint.geojson] [radius_m]
  eko.py media <docx> <out_dir>                    extract photographs of an earlier document in order, with captions (media.json)
  eko.py analyze <case_dir>
  eko.py build <case_dir> [doc_id]               the three versions of the document (with marks / without contradictions / plain text) and the two lists
  eko.py check <case_dir> [doc_id]
  eko.py rozpory <case_dir>                      the list of contradictions only (out/rozpory.docx/pdf)
  eko.py overeni <case_dir>                      the list of points to verify only (out/overeni.docx/pdf)
  eko.py law <case_dir> <act>|--standard [--date YYYY-MM-DD] [--par 83a]   current wording of an act from the e-Sbírka open data (cached, refreshed after 3 days)
  eko.py fetch <case_dir> <url> --id <label>     store a public page / PDF in the case with address, time and checksum (evidence for `verified`)
  eko.py redlist <case_dir> "Latin name" ...    Red List category of species from the AOPK portal (stored, quotable)
  eko.py links <url> [--grep text]               hyperlinks of a page (find the PDF of a plan, standard or list)
  eko.py find <case_dir> <id> "<phrase>"         passages of a stored source containing the phrase (to quote verbatim)
  eko.py archiv <case_dir> [--pad 500]           archive orthophotos 1998-2023 of the site (ČÚZK), stored and listed as sources
  eko.py zup <case_dir> [--no-download]          zoning plan of the municipality: which plan is in force (NGÚP register), then its documents
  eko.py pamatky <case_dir>                      monuments, reserves, zones, protection zones of the municipality (NPÚ open data): catalogue numbers, addresses
  eko.py usop <case_dir>                         decrees of protected areas and nature parks near the site (regional gazette)
  eko.py sppk [list | <code> --case <case_dir> [--en] | refresh]   AOPK care standards: catalogue, fetch one by code (A01002), rebuild catalogue
  eko.py probe [--only id,id]                    live check of every public source on THIS computer (what answers, what is blocked)
  eko.py sources <case_dir>                      what is stored in the case; eko.py refresh = refresh cached acts older than 3 days
"""
import json
import os
import re
import shutil
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent          # plugin root
SCRIPTS = ROOT / "scripts"
HOME = Path(os.environ.get("EKO_HOME", Path.home() / ".eko-posudky"))
VENV = HOME / "venv"
PROFILE = HOME / "zpracovatel.yaml"
IN_VENV = Path(sys.prefix).resolve() == VENV.resolve()


def vpython():
    return VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def ensure_env():
    """Create the venv and install the requirements once; re-run inside it."""
    stamp = VENV / ".requirements.stamp"
    req = ROOT / "requirements.txt"
    if not vpython().exists():
        print(f"[eko] creating Python environment in {VENV} (one-time, takes a few minutes) ...", flush=True)
        HOME.mkdir(parents=True, exist_ok=True)
        venv.EnvBuilder(with_pip=True, clear=False).create(VENV)
    if not stamp.exists() or stamp.read_text(encoding="utf-8") != req.read_text(encoding="utf-8"):
        print("[eko] installing Python packages ...", flush=True)
        subprocess.run([str(vpython()), "-m", "pip", "install", "-q", "-r", str(req)], check=True)
        stamp.write_text(req.read_text(encoding="utf-8"), encoding="utf-8")


def run_script(script, *args):
    """Run a pipeline script isolated (-I) in the venv; scripts add their own sibling folders to sys.path."""
    cmd = [str(vpython()), "-u", "-I", str(SCRIPTS / script), *map(str, args)]
    print(f"[eko] {script} ...", flush=True)
    return subprocess.run(cmd).returncode


def which_any(*names):
    return next((shutil.which(n) for n in names if shutil.which(n)), None)


def doctor():
    ok = True
    print(f"Python {sys.version.split()[0]}  (plugin {ROOT})")
    out = subprocess.run([str(vpython()), "-c",
                          "import docx,yaml,shapely,pyproj,numpy,PIL,matplotlib,shapefile,pyogrio;print('python packages: ok')"], capture_output=True, text=True)
    print(out.stdout.strip() or ("python packages: MISSING\n" + out.stderr[-300:]))
    ok &= out.returncode == 0
    for label, names, need in (("LibreOffice (PDF + page numbers in TOC)", ("soffice", "libreoffice"), "recommended"),
                               ("poppler pdftotext/pdftoppm (page numbers, drawings)", ("pdftotext",), "recommended")):
        p = which_any(*names)
        print(f"{label}: {p or 'not found – ' + need + '; the DOCX is still built, without PDF/cached page numbers'}")
    import urllib.request
    for host in ("https://ags.cuzk.gov.cz", "https://gis.nature.cz", "https://opendata.chmi.cz", "https://api.gbif.org", "https://mapy.geology.cz", "https://portal23.nature.cz", "https://login.nature.cz"):
        try:
            urllib.request.urlopen(urllib.request.Request(host, headers={"User-Agent": "eko-posudky"}), timeout=15)
            print(f"network {host}: ok")
        except Exception as e:  # any HTTP answer proves reachability; only transport errors count
            reachable = getattr(e, "code", None) is not None
            print(f"network {host}: {'ok (HTTP %s)' % e.code if reachable else 'NOT reachable – ' + str(e)[:80]}")
            ok &= reachable or "geology" in host or "nature.cz" in host and host.split("//")[1].split(".")[0] in ("portal23", "login")     # ČGS (geology) is often blocked; the chapter then carries [OVĚŘIT]
            if not reachable and host.split("//")[1].split(".")[0] in ("portal23", "login"):
                print("   -> not fatal: the NDOP export (eko.py ndop) cannot be downloaded from this network; supply an export file instead")
            if not reachable and "geology" in host:
                print("   -> not fatal: geology, hydrogeology and mineral-resource facts cannot be fetched and will be marked [OVĚŘIT] in the document")
    print(f"author profile: {'present (' + str(PROFILE) + ')' if PROFILE.exists() else 'missing – run: eko.py profile --jmeno "Jméno Příjmení" --adresa "Ulice 1, 100 00 Město" --ico 12345678 --autorizace "č. j. ..."'}")
    return 0 if ok else 1


def profile(argv):
    import yaml
    if argv and (argv[0] in ("-h", "--help") or len(argv) % 2 or not all(a.startswith("--") for a in argv[::2])):
        print('usage: eko.py profile [--jmeno "..."] [--adresa "..."] [--ico "..."] [--autorizace "..."]   (no arguments: show the saved profile)')
        return 0 if argv[0] in ("-h", "--help") else 2
    if argv:
        d = {}
        it = iter(argv)
        for k in it:
            d[k.lstrip("-")] = next(it)
        cur = yaml.safe_load(PROFILE.read_text(encoding="utf-8")) if PROFILE.exists() else {}
        cur.update(d)
        HOME.mkdir(parents=True, exist_ok=True)
        PROFILE.write_text(yaml.safe_dump(cur, allow_unicode=True), encoding="utf-8")
    print(PROFILE.read_text(encoding="utf-8") if PROFILE.exists() else "no profile yet (keys: jmeno, adresa, ico, autorizace)")
    return 0


def new_case(argv):
    import yaml
    if not argv or argv[0].startswith("-"):
        print('usage: eko.py new-case <case_dir> --name "<záměr>" [--docs bp,kr,par67]   (the case folder name must not start with "-")')
        return 2
    case = Path(argv[0])
    name = argv[argv.index("--name") + 1] if "--name" in argv else case.name
    for d in ("inputs/geodata", "inputs/kultura", "inputs/occurrence", "inputs/fusion", "inputs/photos", "inputs/pd", "work", "content", "out"):
        (case / d).mkdir(parents=True, exist_ok=True)
    tpl = (ROOT / "skills/posudek/references/case.template.yaml").read_text(encoding="utf-8")
    prof = yaml.safe_load(PROFILE.read_text(encoding="utf-8")) if PROFILE.exists() else {}
    tpl = tpl.replace("__NAME__", name)
    if prof:
        zp = yaml.safe_dump({"zpracovatel": {k: prof.get(k, "") for k in ("jmeno", "adresa", "ico", "autorizace")}}, allow_unicode=True)
        tpl = tpl.replace("__ZPRACOVATEL__", zp.rstrip())
    else:
        tpl = tpl.replace("__ZPRACOVATEL__", "zpracovatel: {jmeno: 'doplní autorizovaná osoba', adresa: '', ico: '', autorizace: 'doplní autorizovaná osoba'}   # no author profile on this computer: eko.py profile --jmeno ... (the documents are a draft for that person)")
    docs = argv[argv.index("--docs") + 1].split(",") if "--docs" in argv else []
    if docs:        # documents.<id> with the required outline of each type (bp, kr, par67)
        types = yaml.safe_load((ROOT / "skills/posudek/references/outlines.yaml").read_text(encoding="utf-8"))
        unknown = [d for d in docs if d not in types]
        if unknown:
            sys.exit(f"[eko] new-case: unknown document type {', '.join(unknown)}; available: {', '.join(types)} "
                     "(bp, kr, par67, pn)")
        block = {d: {"kind": types[d]["kind"], "subject": name, "short": f"{name} – {d.upper()}", "date": "", "status": "Pracovní verze k revizi autorizovanou osobou",
                     "outline": types[d]["outline"]} for d in docs}
        head, _, rest = tpl.partition("documents:")
        tail = rest.split("\nflora:", 1)[1]
        tpl = head + yaml.safe_dump({"documents": block}, allow_unicode=True, sort_keys=False, width=200) + "\nflora:" + tail
    if not (case / "case.yaml").exists():
        (case / "case.yaml").write_text(tpl, encoding="utf-8")
    print(f"case scaffold ready: {case}  (edit case.yaml; put the client's files under inputs/)")
    return 0


def ndop(argv, quiet=False):
    """Download the NDOP export with the user's own ISOP login (browser profile kept in ~/.eko-posudky/ndop-profile).
    Exit codes: 0 ok, 4 not signed in (window closed or time ran out), 5 portal problem. Never fatal for the assessment."""
    import argparse
    ap = argparse.ArgumentParser(prog="eko.py ndop")
    ap.add_argument("case")
    ap.add_argument("--ku", action="append", help="cadastral area exactly as NDOP names it (default: those of the parcels in data.json)")
    ap.add_argument("--od", type=int, default=__import__("datetime").date.today().year - 10)
    ap.add_argument("--login", action="store_true", help="accepted for older commands; the window always opens and the user signs in to ISOP there")
    a = ap.parse_args(argv)
    case = Path(a.case)
    kus = a.ku
    if not kus:
        try:
            parc = (json.loads((case / "inputs/geodata/data.json").read_text(encoding="utf-8")) or {}).get("parcely") or []
            kus = sorted({p["ku"] for p in parc if p.get("ku")})
        except Exception:
            kus = []
    if not kus:
        print("[eko] ndop: no cadastral area known; run collect first or pass --ku \"Název k. ú.\"")
        return 2
    import urllib.request
    try:                                  # no point installing a browser driver when the portal cannot be reached from this network
        urllib.request.urlopen(urllib.request.Request("https://portal23.nature.cz/nd", headers={"User-Agent": "eko-posudky"}), timeout=20)
    except Exception as e:
        if getattr(e, "code", None) is None:
            print(f"[eko] ndop: the NDOP portal (portal23.nature.cz) cannot be reached from this network ({str(e)[:90]}). "
                  f"Download the export yourself (portal, Filtr nálezových dat → export; or run this command on a computer with access) and put the CSV files into "
                  f"{case / 'inputs' / 'occurrence'}; the assessment continues without it, occurrence data stay [OVĚŘIT] until then.")
            return 5
    try:
        import playwright  # noqa: F401
    except ImportError:
        print("[eko] installing playwright (one-time) ...", flush=True)
        if subprocess.run([str(vpython()), "-m", "pip", "install", "-q", "playwright>=1.40"]).returncode:
            print("[eko] ndop: playwright could not be installed; put an NDOP export into inputs/occurrence/ instead")
            return 5
    args = [x for k in kus for x in ("--ku", k)] + ["--od", a.od, "--out", case / "inputs" / "occurrence", "--profile", HOME / "ndop-profile"]
    rc = run_script("collect/ndop.py", *args)
    if rc == 0:
        print("[eko] ndop: export written to inputs/occurrence/ (ndop_vse.csv, ndop_vyznamne.csv, ndop.md); cite NDOP, AOPK ČR with the query date (CC BY-SA 4.0)")
    elif rc == 4:
        print("[eko] ndop: not signed in (the window was closed or the time ran out). To try again run  eko.py ndop <case>  and sign in in the window "
              "(the plugin never sees the password). Meanwhile continue without NDOP: use --gbif or mark occurrence data [OVĚŘIT].")
    else:
        print(f"[eko] ndop: failed (exit code {rc}); the assessment can continue without it ([OVĚŘIT] for occurrence data)")
    return rc


def collect(argv):
    import argparse
    ap = argparse.ArgumentParser(prog="eko.py collect")
    ap.add_argument("case")
    ap.add_argument("--parcely", action="append", required=True, help='"k.ú.: 926/2, st. 1346" (repeatable)')
    ap.add_argument("--vyska", type=float, help="height of the structure in m (enables visibility analysis)")
    ap.add_argument("--okruh", type=int, default=2000)
    ap.add_argument("--okruh-natura", type=int, default=10000)
    ap.add_argument("--vis-okruh", type=int, help="radius of the visibility analysis in m (default: --okruh, 3000 with --krajina)")
    ap.add_argument("--krajina", action="store_true", help="also relief and ZABAGED features within 3 km (landscape-character documents)")
    ap.add_argument("--gbif", action="store_true", help="download GBIF records within 1.5 km into inputs/occurrence/gbif.csv (no NDOP account)")
    ap.add_argument("--ndop", action="store_true", help="also download the NDOP export: opens a browser window where the user signs in to ISOP (never blocks collect)")
    ap.add_argument("--nazev", default="")
    ap.add_argument("--typ", choices=["bp", "kr", "par67", "pn"], help="document type: pn (birds and bats) skips the zoning plan, monuments and the tree/landscape acts, which it does not use (saves minutes on a slow network)")
    a = ap.parse_args(argv)
    case = Path(a.case)
    pn = a.typ == "pn"
    geo, kul = case / "inputs" / "geodata", case / "inputs" / "kultura"
    pc = [x for p in a.parcely for x in ("--parcely", p)]
    rc = run_script("collect/posudek_data.py", *pc, "--okruh", a.okruh, "--okruh-natura", a.okruh_natura, "--nazev", a.nazev, "--out", geo)
    if rc:
        print("[eko] collect FAILED in the main geodata step (posudek_data.py): nothing else was run. Check the parcel numbers and the network (eko.py doctor).")
        return rc
    problems = []
    try:                                   # layers that could not be fetched are recorded by the data step; say it here, in plain words
        chyby = (json.loads((geo / "data.json").read_text(encoding="utf-8")) or {}).get("chyby") or {}
    except Exception:
        chyby = {}
    try:
        miss = (json.loads((geo / "data.json").read_text(encoding="utf-8")) or {}).get("nenalezene_parcely") or []
    except Exception:
        miss = []
    if miss:
        print(f"[eko] WARNING: {len(miss)} parcel(s) are not in RÚIAN (merged or renumbered since the documentation?) and were skipped: {'; '.join(miss)}. "
              "The analysis uses the remaining parcels; draw the footprint from the situation drawing (eko.py georef) and verify the parcels in the cadastre.")
        problems.append("parcels not found: " + str(len(miss)))
    if chyby:
        print(f"[eko] WARNING: {len(chyby)} data layer(s) were not available: {', '.join(sorted(chyby))}. "
              "Facts from them will be marked [OVĚŘIT] in the document (see inputs/geodata/podklady.md, section 'Nedostupné vrstvy'). "
              "Typical cause: a network that blocks the server (mapy.geology.cz = geology).")
        problems.append("layers " + ", ".join(sorted(chyby)))
    footprint = geo / "zamer_parcely.geojson"

    def stage(name, *args):
        r = run_script(*args)
        if r:
            print(f"[eko] WARNING: stage '{name}' failed (exit code {r}); see the messages above")
            problems.append(f"stage {name}")
        return r
    stage("proximity", "proximity.py", footprint, case / "work" / "proximity.json")
    if a.vyska:
        stage("visibility", "collect/viditelnost.py", *pc, "--vyska", a.vyska, "--okruh", a.vis_okruh or (max(a.okruh, 3000) if a.krajina else a.okruh), "--out", kul)
    stage("maps", "collect/mapy.py", *pc, "--okruh", (max(a.okruh, 3000) if a.krajina else a.okruh), "--out", case / "inputs" / "maps", "--sady", "biotopy,uses,pozemky,kultura",
          "--datum", (lambda d: f"{d.day}. {d.month}. {d.year}")(__import__("datetime").date.today()))
    stage("laws", "sources.py", "law", case, "--standard", *(("--acts", "114/1992,395/1992") if pn else ()))     # current wording of the acts the text will cite; a failure is reported, not fatal

    def source(name, *args):                # public sources read by procedure (see skills/dohledani-zdroju): a miss is a gap to report, not a failed stage
        if run_script("playbooks.py", *args):
            problems.append(f"source not obtained: {name}")
    source("decrees of protected areas and nature parks", "usop", case)
    if not pn:
        source("zoning plan", "zup", case)
        source("monuments (NPÚ open data)", "pamatky", case)
    if a.krajina:
        source("archive orthophotos", "archiv", case)
    if a.gbif:
        stage("gbif", "collect/gbif.py", footprint, case / "inputs" / "occurrence" / "gbif.csv")
    if a.ndop:
        r = ndop([str(case)], quiet=True)
        if r:
            problems.append("ndop not downloaded")
    if a.krajina:
        stage("relief", "collect/relief.py", "--parcely", ";".join(a.parcely), "--okruh", 1000, "--out", geo)
        stage("landscape features", "collect/krajina_prvky.py", footprint, geo / "krajina_prvky.json")
    print("[eko] collect finished" + (f" WITH PROBLEMS: {'; '.join(problems)}" if problems else " without problems") +
          ". Next: georeference the situation drawing if the footprint is known (eko.py georef), then eko.py proximity and analyze.")
    return 3 if any(x.startswith("stage") for x in problems) else 0


def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__)
        return 0
    cmd, args = sys.argv[1], sys.argv[2:]
    if not IN_VENV:
        ensure_env()
        return subprocess.run([str(vpython()), str(Path(__file__).resolve()), *sys.argv[1:]], env={**os.environ, "PYTHONUTF8": "1"}).returncode
    os.environ.setdefault("PYTHONUTF8", "1")
    if cmd == "doctor":
        return doctor()
    if cmd == "profile":
        return profile(args)
    if cmd == "new-case":
        return new_case(args)
    if cmd == "collect":
        return collect(args)
    if cmd == "proximity":
        if not args or args[0].startswith("-"):
            print("usage: eko.py proximity <case_dir> [footprint.geojson] [radius_m] [--name <name>]   (all features of the file are measured as one footprint; --name stores an extra measurement as work/proximity_<name>.json)")
            return 2
        args = list(args)
        name = None
        if "--name" in args:      # a named extra measurement (a sub-footprint, a route): work/proximity_<name>.json; `analyze` keeps using work/proximity.json, `check` knows the values
            i = args.index("--name")
            name = re.sub(r"[^A-Za-z0-9_-]+", "-", args[i + 1]) if i + 1 < len(args) else None
            del args[i:i + 2]
        case = Path(args[0])
        fp = Path(args[1]) if len(args) > 1 else case / "inputs/geodata/zamer_parcely.geojson"
        return run_script("proximity.py", fp, case / "work" / (f"proximity_{name}.json" if name else "proximity.json"), *(args[2:3] or []))
    if cmd == "georef":
        return run_script("georef.py", *args)
    if cmd == "ndop":
        return ndop(args)
    if cmd == "ndop-import":      # eko.py ndop-import <case_dir> <ndop.md>
        return run_script("collect/ndop_import.py", args[1], Path(args[0]) / "inputs" / "occurrence" / "ndop.csv")
    if cmd == "media":
        if not args:
            print("usage: eko.py media <file.docx> <out_dir>   (extract the pictures of a DOCX)")
            return 2
        return run_script("collect/docx_media.py", *args)
    if cmd == "analyze":
        return run_script("analyze_base.py", args[0])
    if cmd == "rozpory":        # eko.py rozpory <case_dir>: the list of contradictions only (build also writes it)
        return run_script("contradictions.py", *args)
    if cmd == "overeni":        # eko.py overeni <case_dir>: the list of points to verify only (build also writes it)
        return run_script("overeni.py", *args)
    if cmd in ("law", "fetch", "find", "refresh", "links", "redlist"):
        return run_script("sources.py", cmd, *args)
    if cmd in ("archiv", "zup", "usop", "sppk", "pamatky"):
        return run_script("playbooks.py", cmd, *args)
    if cmd == "probe":
        return run_script("probe.py", *args)
    if cmd == "sources":
        if "--remove" in args:      # eko.py sources <case> --remove <id>
            return run_script("sources.py", "remove", args[0], args[args.index("--remove") + 1])
        return run_script("sources.py", "list", *args)
    if cmd == "build" and args:      # build always re-runs analyze first: facts.json and the snippets then match the current case.yaml (a stale one put old values into the tables)
        rc = run_script("analyze_base.py", args[0])
        if rc:
            return rc
        counter = Path(args[0]) / "work" / "build-count.json"      # build-check cycles are limited to three (build-handover.md): count them so `check` can say which one this is
        try:
            n_build = json.loads(counter.read_text(encoding="utf-8")).get("n", 0) + 1
        except (OSError, ValueError):
            n_build = 1
        counter.write_text(json.dumps({"n": n_build}), encoding="utf-8")
    if cmd in ("build", "check"):
        return run_script({"build": "build_docx.py", "check": "check.py"}[cmd], *args)
    print(f"unknown command {cmd}\n{__doc__}")
    return 2


if __name__ == "__main__":
    sys.exit(main())
