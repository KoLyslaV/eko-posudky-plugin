"""Source handling: act numbers, wording choice, stored evidence and the check of legal citations against the stored wording.

The e-Sbírka service is never called: the stored copies are written by the tests in the same format `eko.py law` produces.
"""
import hashlib
import json
import threading
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

import sources as s

LAW_TEXT = """[§ 5 odst. 1] Každý je povinen počínat si tak, aby nedocházelo k poškozování přírody a krajiny.
[§ 5 odst. 3] Zásahy do přírody lze provádět jen v nezbytném rozsahu.
[§ 12 odst. 1] Krajinný ráz, kterým je zejména přírodní, kulturní a historická charakteristika určitého místa, je chráněn před činností snižující jeho estetickou a přírodní hodnotu.
[§ 56] Výjimky ze zákazů u zvláště chráněných druhů rostlin a živočichů.
[§ 67 odst. 1] Zásah do zájmu chráněného zákonem vyžaduje závazné stanovisko orgánu ochrany přírody.
"""


def store(case, sid, text, *, kind="law", retrieved=None, effective="2026-01-01", future=()):
    d = case / "inputs" / "sources"
    d.mkdir(parents=True, exist_ok=True)
    f = d / f"{sid}.txt"
    f.write_text(text, encoding="utf-8")
    entry = {"id": sid, "kind": kind, "file": f.name, "text_file": f.name, "sha256": hashlib.sha256(f.read_bytes()).hexdigest(),
             "title": sid, "url": "https://example.test/" + sid, "effective_from": effective, "future_wordings": list(future),
             "retrieved_at": (retrieved or datetime.now(timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ")}
    s.save_entry(case, entry)
    return entry


# ------------------------------------------------------------------ act numbers and wordings
@pytest.mark.parametrize("ref,expected", [
    ("114/1992", (114, 1992)), ("zákon č. 114/1992 Sb.", (114, 1992)), ("sb/1992/114", (114, 1992)), ("SB / 2026 / 320", (320, 2026)),
    ("vyhláška č. 320/2026 Sb.", (320, 2026)),
])
def test_parse_act(ref, expected):
    assert s.parse_act(ref) == expected


def test_parse_act_rejects_garbage():
    with pytest.raises(SystemExit):
        s.parse_act("zákon o ochraně přírody")


def test_pick_wording_takes_the_one_in_force_on_the_date():
    items = [("2027-01-01", "", "new"), ("2024-01-01", "2026-12-31", "mid"), ("2010-01-01", "2023-12-31", "old")]
    assert s.pick_wording(items, "2026-06-01")[2] == "mid"
    assert s.pick_wording(items, "2027-01-01")[2] == "new"
    assert s.pick_wording(items, "2026-12-31")[2] == "mid"          # the last day of a wording belongs to it
    with pytest.raises(SystemExit):
        s.pick_wording(items, "2000-01-01")


def test_label_of_a_fragment_path():
    assert s.label("norma/cast_7/hlava_3/par_83a/odst_1/pism_a/frag_1") == "§ 83a odst. 1 písm. a)"
    assert s.label("norma/par_56") == "§ 56"
    assert s.label("norma/priloha_1/bod_3") == "příloha 1 bod 3"


def test_render_law_builds_labelled_lines():
    rows = [{"fz": {"value": "https://x/dokument/norma/par_5/odst_1"}, "txt": {"value": "<p>Každý   je <b>povinen</b>&nbsp;počínat si.</p>"}},
            {"fz": {"value": "https://x/dokument/norma/par_6"}, "txt": {"value": "  "}}]
    assert s.render_law(rows) == "[§ 5 odst. 1] Každý je povinen počínat si."      # empty fragments are dropped


# ------------------------------------------------------------------ HTML helpers
def test_html_to_text_drops_scripts_and_keeps_block_breaks():
    html = "<html><head><title>x</title><style>p{}</style></head><body><h1>Nadpis</h1><p>První  odstavec</p><script>var a=1;</script><ul><li>a</li><li>b</li></ul></body></html>"
    assert s.html_to_text(html) == "Nadpis\nPrvní odstavec\na\nb"


def test_link_list_resolves_and_deduplicates():
    page = '<a href="/a.pdf">Plán</a> <a href="/a.pdf">znovu</a> <a href="javascript:void(0)">x</a> <a href="mailto:a@b.cz">m</a> <a href="b.html"> Druhá\n stránka </a>'
    assert s.link_list(page, "https://example.test/dir/index.html") == [("Plán", "https://example.test/a.pdf"), ("Druhá stránka", "https://example.test/dir/b.html")]


def test_fold_ignores_case_diacritics_and_spacing():
    assert s.fold("Krajinný\u00a0ráz  ") == s.fold("krajinny RAZ") == "krajinny raz"


# ------------------------------------------------------------------ evidence of `verified` records
def verified(**kw):
    return {"id": "v1", "claim": "c", "source": "zakon-114-1992", "quote": "Zásahy do přírody lze provádět jen v nezbytném rozsahu", **kw}


def test_evidence_accepts_a_verbatim_quote(tmp_path):
    store(tmp_path, "zakon-114-1992", LAW_TEXT)
    assert s.check_evidence(tmp_path, {"verified": [verified()]}) == ([], [])


def test_evidence_ignores_case_and_diacritics_in_the_quote(tmp_path):
    store(tmp_path, "zakon-114-1992", LAW_TEXT)
    cfg = {"verified": [verified(quote="zasahy do prirody LZE provadet jen v nezbytnem rozsahu")]}
    assert s.check_evidence(tmp_path, cfg)[0] == []


@pytest.mark.parametrize("change,expected", [
    ({"quote": "Tohle tam vůbec nestojí a je to dost dlouhé"}, "not found"),
    ({"quote": "krátké"}, "too short"),
    ({"source": "neexistuje"}, "not in inputs/sources/manifest.json"),
    ({"claim": ""}, "missing claim"),
])
def test_evidence_problems(tmp_path, change, expected):
    store(tmp_path, "zakon-114-1992", LAW_TEXT)
    problems, _ = s.check_evidence(tmp_path, {"verified": [verified(**change)]})
    assert len(problems) == 1 and expected in problems[0]


def test_short_quote_must_be_unique_in_the_source(tmp_path):
    store(tmp_path, "zakon-114-1992", LAW_TEXT)
    assert "exactly once" in s.check_evidence(tmp_path, {"verified": [verified(quote="§ 5 odst.")]})[0][0]
    assert s.check_evidence(tmp_path, {"verified": [verified(quote="§ 56] Vý")]})[0] == []


def test_a_changed_stored_copy_is_detected(tmp_path):
    e = store(tmp_path, "zakon-114-1992", LAW_TEXT)
    (tmp_path / "inputs" / "sources" / e["file"]).write_text(LAW_TEXT + "\n[§ 99] doplněno později", encoding="utf-8")
    assert "checksum differs" in s.check_evidence(tmp_path, {"verified": [verified()]})[0][0]


def test_duplicate_ids_are_reported(tmp_path):
    store(tmp_path, "zakon-114-1992", LAW_TEXT)
    assert any("duplicate id" in p for p in s.check_evidence(tmp_path, {"verified": [verified(), verified()]})[0])


def test_old_law_copy_and_future_wordings_produce_notes(tmp_path):
    store(tmp_path, "zakon-114-1992", LAW_TEXT, retrieved=datetime.now(timezone.utc) - timedelta(days=10), future=["2029-01-01"])
    problems, notes = s.check_evidence(tmp_path, {"verified": [verified()]})
    assert problems == [] and any("refresh" in n for n in notes) and any("2029-01-01" in n for n in notes)


# ------------------------------------------------------------------ legal citations of the document
def test_existing_provisions_pass(tmp_path):
    store(tmp_path, "zakon-114-1992", LAW_TEXT)
    text = "Podle § 5 odst. 1 ZOPK a § 12 odst. 1 zákona ZOPK i § 56 ZOPK je třeba postupovat opatrně."
    assert s.check_citations(tmp_path, {}, text) == ([], [])


def test_a_made_up_paragraph_is_caught(tmp_path):
    store(tmp_path, "zakon-114-1992", LAW_TEXT)
    problems, _ = s.check_citations(tmp_path, {}, "Výjimku udělí orgán podle § 999 ZOPK a podle § 5 odst. 7 ZOPK.")
    assert len(problems) == 2
    assert any("§ 999 ZOPK" in p for p in problems) and any("§ 5 odst. 7 ZOPK" in p for p in problems)


def test_citations_without_any_stored_act_are_a_problem_unless_explained(tmp_path):
    assert "no wording of any act is stored" in s.check_citations(tmp_path, {}, "Viz § 5 ZOPK.")[0][0]
    problems, notes = s.check_citations(tmp_path, {"law_not_fetched": "e-Sbírka je z cloudu nedostupná"}, "Viz § 5 ZOPK.")
    assert problems == [] and "nedostupná" in notes[0]


def test_text_without_any_paragraph_needs_no_law(tmp_path):
    assert s.check_citations(tmp_path, {}, "Bez odkazů na zákon.") == ([], [])


def test_another_act_stored_but_not_zopk(tmp_path):
    store(tmp_path, "vyhlaska-320-2026", "[§ 1] text", effective="2027-01-01")
    problems, _ = s.check_citations(tmp_path, {}, "Viz § 5 ZOPK.")
    assert problems and "not stored" in problems[0]


def test_provision_that_a_published_later_wording_removes_gets_a_note(tmp_path):
    store(tmp_path, "zakon-114-1992", LAW_TEXT)
    store(tmp_path, "zakon-114-1992-od-2029-01-01", LAW_TEXT.replace("[§ 56]", "[§ 56a]"), effective="2029-01-01")
    problems, notes = s.check_citations(tmp_path, {}, "Výjimka podle § 56 ZOPK.")
    assert problems == [] and any("§ 56 ZOPK exists in the current wording but not" in n for n in notes)


# ------------------------------------------------------------------ http_get against a local server
class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/ok":
            body = json.dumps({"ua": self.headers.get("User-Agent"), "accept": self.headers.get("Accept")}).encode()
            self.send_response(200)
        elif self.path == "/bad":
            body = b"x"
            self.send_response(503)
        else:
            body = b"missing"
            self.send_response(404)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


@pytest.fixture
def server():
    srv = HTTPServer(("127.0.0.1", 0), _Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()


@pytest.fixture(autouse=True)
def _no_proxy(monkeypatch):
    for k in ("http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "all_proxy"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    monkeypatch.setattr(s, "_OPENER", s.urllib.request.build_opener(s._HttpsRedirect, s.urllib.request.ProxyHandler({})))


def test_http_get_sends_the_plugin_user_agent(server):
    body, headers = s.http_get(server + "/ok", accept="application/json")
    got = json.loads(body)
    assert got["ua"] == s.UA and got["accept"] == "application/json"


def test_http_get_turns_a_404_into_a_readable_one_line_failure(server):
    with pytest.raises(s.FetchError) as e:
        s.http_get(server + "/nope")
    assert "HTTP 404" in str(e.value.code) and "Traceback" not in str(e.value.code)


def test_http_get_lets_server_errors_through_for_retry(server):
    import urllib.error
    with pytest.raises(urllib.error.HTTPError):
        s.http_get(server + "/bad")


def test_http_get_reports_a_refused_connection_readably():
    with pytest.raises(s.FetchError) as e:
        s.http_get("http://127.0.0.1:9/x", timeout=3)
    assert "cannot connect" in str(e.value.code)


def test_redirect_to_plain_http_is_followed_over_https():
    h = s._HttpsRedirect()
    req = s.urllib.request.Request("https://obec.example/dok")
    new = h.redirect_request(req, None, 301, "Moved", {}, "http://obec.example/dok2")
    assert new.full_url == "https://obec.example/dok2"
