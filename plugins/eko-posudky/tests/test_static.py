"""Static guards: things that broke (or would break) a release without any data being involved."""
import json
import py_compile
import re
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest
import yaml

import check_names
from conftest import PLUGIN, SCRIPTS

REPO_DOCS = PLUGIN.parent.parent / "docs" / "plugin-audit"
ALL_PY = sorted(SCRIPTS.rglob("*.py"))


@pytest.mark.parametrize("path", ALL_PY, ids=lambda p: p.relative_to(SCRIPTS).as_posix())
def test_script_compiles(path, tmp_path):
    py_compile.compile(str(path), cfile=str(tmp_path / "x.pyc"), doraise=True)


def test_no_undefined_names_in_scripts():
    """0.8.2 shipped a NameError in ndop.py that no run of the other commands could reveal."""
    bad = [(p.name, n, line) for p in ALL_PY for n, line in check_names.undefined(p)]
    assert not bad, bad


def test_check_names_finds_a_planted_undefined_name(tmp_path):
    f = tmp_path / "broken.py"
    f.write_text("import os\n\ndef f(x):\n    return x + missing_name + os.sep\n", encoding="utf-8")
    assert [n for n, _ in check_names.undefined(f)] == ["missing_name"]


def test_check_names_accepts_scoped_names(tmp_path):
    f = tmp_path / "ok.py"
    f.write_text(textwrap.dedent("""
        import re as regex
        def f(a, *args, **kw):
            try:
                pass
            except ValueError as e:
                return str(e), regex, args, kw, a
            for i, (j, k) in enumerate([]):
                print(i, j, k)
            return [c for c in 'ab']
    """), encoding="utf-8")
    assert check_names.undefined(f) == []


def test_plugin_manifest_is_valid():
    m = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    assert m["name"] == "eko-posudky"
    assert re.fullmatch(r"\d+\.\d+\.\d+", m["version"])
    assert m["license"]                      # the public mirror has no licence file yet: the field must say so explicitly


def test_data_files_parse():
    json.loads((PLUGIN / "data" / "sppk-catalog.json").read_text(encoding="utf-8"))
    for rel in ("skills/dohledani-zdroju/zdroje.yaml", "skills/posudek/references/outlines.yaml"):
        assert yaml.safe_load((PLUGIN / rel).read_text(encoding="utf-8")), rel


def test_case_template_scaffolds_valid_yaml():
    tpl = (PLUGIN / "skills/posudek/references/case.template.yaml").read_text(encoding="utf-8")
    cfg = yaml.safe_load(tpl.replace("__NAME__", "Test").replace("__ZPRACOVATEL__", "zpracovatel: {jmeno: x}"))
    for key in ("zamer", "rizeni", "teren", "documents", "contradictions", "verify", "known_gaps"):
        assert key in cfg


def test_outlines_have_unique_headings():
    types = yaml.safe_load((PLUGIN / "skills/posudek/references/outlines.yaml").read_text(encoding="utf-8"))
    assert {"bp", "kr", "par67"} <= set(types)
    for k, v in types.items():
        assert v["kind"] and v["outline"], k
        assert len(v["outline"]) == len(set(v["outline"])), f"duplicate heading in {k}"


def _eko_source():
    return (SCRIPTS / "eko.py").read_text(encoding="utf-8")


def test_every_documented_eko_command_is_dispatched():
    """The docstring of eko.py is what `eko.py` prints and what the prompts cite: each listed command needs a handler."""
    src = _eko_source()
    doc = src.split('"""')[1]
    documented = set(re.findall(r"^\s{2}eko\.py ([a-z0-9-]+)", doc, re.M))
    assert {"doctor", "new-case", "collect", "ndop", "analyze", "build", "check", "law", "probe"} <= documented
    body = src.split("def main():", 1)[1]
    missing = [c for c in documented if not re.search(rf'["\']{re.escape(c)}["\']', body)]
    assert not missing, f"documented but not dispatched: {missing}"


def test_source_registry_commands_exist():
    """zdroje.yaml names the command for each source; a typo there sends the model to a command that does not exist."""
    reg = yaml.safe_load((PLUGIN / "skills/dohledani-zdroju/zdroje.yaml").read_text(encoding="utf-8"))["sources"]
    body = _eko_source().split("def main():", 1)[1]
    ids = [s["id"] for s in reg]
    assert len(ids) == len(set(ids)), "duplicate source id"
    for s in reg:
        for cmd in re.findall(r"eko\.py ([a-z0-9-]+)", str(s.get("command", ""))):
            assert re.search(rf'["\']{re.escape(cmd)}["\']', body), f"{s['id']}: unknown command {cmd}"
        assert isinstance(s.get("status", {}).get("live"), bool), f"{s['id']}: status.live must be true/false"


@pytest.mark.skipif(not (REPO_DOCS / "lint_prompts.py").exists(), reason="prompt lint lives in the private repo (docs/plugin-audit)")
def test_prompt_layer_lint_passes():
    r = subprocess.run([sys.executable, "-I", str(REPO_DOCS / "lint_prompts.py"), str(PLUGIN)], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout[-1500:] + r.stderr[-500:]


@pytest.mark.skipif(not (REPO_DOCS / "build_prompt_index.py").exists(), reason="prompt index lives in the private repo (docs/plugin-audit)")
def test_prompt_index_is_current():
    r = subprocess.run([sys.executable, "-I", str(REPO_DOCS / "build_prompt_index.py"), str(PLUGIN), "--check",
                        str(REPO_DOCS / "final-prompt-index.md"), "--schemas", str(REPO_DOCS / "final-schemas")], capture_output=True, text=True)
    assert r.returncode == 0, (r.stdout + r.stderr)[-1500:]


def test_new_case_scaffolds_pn_with_the_sample_outline(tmp_path):
    import eko
    import yaml
    case = tmp_path / "pn-case"
    assert eko.new_case([str(case), "--name", "Budova", "--docs", "pn"]) == 0
    cfg = yaml.safe_load((case / "case.yaml").read_text(encoding="utf-8"))
    assert cfg["documents"]["pn"]["outline"][0] == "1. Úvod, cíl posouzení"
    assert "4.3. Ochranná a kompenzační opatření" in cfg["documents"]["pn"]["outline"]


def test_default_abbreviations_match_whole_tokens_only():
    import re
    import build_docx
    body = "Komín a kompenzace; export z NDOP v PDF."      # "KO" sits inside nothing here, "PD" inside "PDF"
    used = [a for a, _ in build_docx.ABBR if re.search(r"(?<!\w)" + re.escape(a.split(",")[0].strip()) + r"(?!\w)", body)]
    assert "NDOP" in used and "PD" not in used and "KO, SO, O" not in used


def _collect_calls(tmp_path, monkeypatch, *extra):
    import eko
    calls = []
    monkeypatch.setattr(eko, "run_script", lambda *a: calls.append([str(x) for x in a]) or 0)
    rc = eko.collect([str(tmp_path), "--parcely", "Lhota: st. 1", *extra])
    return rc, calls


def test_collect_for_pn_skips_zoning_plan_monuments_and_tree_acts(tmp_path, monkeypatch):
    rc, calls = _collect_calls(tmp_path, monkeypatch, "--typ", "pn")
    names = [c[0] for c in calls]
    assert rc == 0
    assert "collect/posudek_data.py" in names and "collect/mapy.py" in names       # geodata and maps stay
    assert not any(c[:2] in (["playbooks.py", "zup"], ["playbooks.py", "pamatky"]) for c in calls)
    assert ["playbooks.py", "usop", str(tmp_path)] in calls                        # protected-area decrees stay: birds and bats need them
    laws = next(c for c in calls if c[0] == "sources.py")
    assert laws[-2:] == ["--acts", "114/1992,395/1992"]


def test_collect_without_type_keeps_every_stage(tmp_path, monkeypatch):
    rc, calls = _collect_calls(tmp_path, monkeypatch)
    assert rc == 0
    assert ["playbooks.py", "zup", str(tmp_path)] in calls and ["playbooks.py", "pamatky", str(tmp_path)] in calls
    assert next(c for c in calls if c[0] == "sources.py")[-1] == "--standard"
