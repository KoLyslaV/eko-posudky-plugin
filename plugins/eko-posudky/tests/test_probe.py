"""`eko.py probe` classifies each public source as OK / CHANGED / BLOCKED / FAIL. Checked against a local server, not the real services."""
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
import yaml

import probe
from conftest import PLUGIN


class H(BaseHTTPRequestHandler):
    def do_GET(self):
        code, body = {"/ok": (200, b'{"layers": []}'), "/changed": (200, b"<html>new portal</html>"), "/forbidden": (403, b"no"),
                      "/gone": (404, b"no"), "/boom": (500, b"no")}.get(self.path, (404, b""))
        self.send_response(code)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


@pytest.fixture(scope="module")
def base():
    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()


@pytest.fixture(autouse=True)
def _no_proxy(monkeypatch):
    for k in ("http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "all_proxy"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")


def test_answer_with_the_expected_content_is_ok(base):
    assert probe.check("x", base + "/ok", "layers")["result"] == "OK"


def test_answer_without_the_expected_content_means_the_service_changed(base):
    assert probe.check("x", base + "/changed", "layers")["result"] == "CHANGED"


def test_no_expectation_accepts_any_200(base):
    assert probe.check("x", base + "/changed", "")["result"] == "OK"


@pytest.mark.parametrize("path,result", [("/forbidden", "BLOCKED"), ("/gone", "FAIL"), ("/boom", "FAIL")])
def test_http_errors(base, path, result):
    assert probe.check("x", base + path, "")["result"] == result


def test_refused_connection_is_a_failure_not_a_crash():
    assert probe.check("x", "http://127.0.0.1:9/", "", timeout=3)["result"] in ("FAIL", "BLOCKED")


def test_every_candidate_belongs_to_a_registered_source():
    """A source in zdroje.yaml that `probe` cannot test would silently read as 'not checked'; a probe for an unknown id is dead code."""
    reg = {s["id"] for s in yaml.safe_load((PLUGIN / "skills/dohledani-zdroju/zdroje.yaml").read_text(encoding="utf-8"))["sources"]}
    assert set(probe.CANDIDATES) <= reg, sorted(set(probe.CANDIDATES) - reg)
    for sid, cands in probe.CANDIDATES.items():
        assert cands and all(url.startswith("https://") for _, url, _ in cands), sid
