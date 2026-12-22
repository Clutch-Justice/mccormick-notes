"""The CI guard, and the repository-wide rules that keep target runs off public runners."""
import ast

import pytest
import yaml

from mccormick import guard
from mccormick.runmeta import ROOT

EXPERIMENTS = sorted((ROOT / "experiments").glob("*.py"))
WORKFLOWS = sorted((ROOT / ".github/workflows").glob("*.y*ml"))


def first_statement_refuses(src: str) -> bool:
    main = [n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == "main"]
    if not main:
        return False
    body = [n for n in main[0].body if not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant))]
    c = body[0].value if body and isinstance(body[0], ast.Expr) else None
    return isinstance(c, ast.Call) and getattr(c.func, "id", getattr(c.func, "attr", "")) == "refuse_on_ci"


@pytest.mark.parametrize("var", ["CI", "GITHUB_ACTIONS"])
def test_refuses_on_ci(monkeypatch, var):
    monkeypatch.setenv(var, "true")
    with pytest.raises(RuntimeError):
        guard.refuse_on_ci("x")
    with pytest.raises(RuntimeError):
        guard.private_path("x.json")


def test_allowed_locally_and_private_path_checked(monkeypatch):
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    guard.refuse_on_ci("x")
    assert guard.private_path("x.json") == ROOT / "private" / "x.json"
    for bad in ["../results/x.json", ".", "/tmp/x"]:
        with pytest.raises(ValueError):
            guard.private_path(bad)


def test_static_check_detects_a_missing_guard():
    assert first_statement_refuses("def main():\n    '''doc'''\n    guard.refuse_on_ci('x')\n    go()")
    assert not first_statement_refuses("def main():\n    go()\n    refuse_on_ci('x')")


def test_every_target_script_refuses_first():
    for p in EXPERIMENTS:
        src = p.read_text()
        if p.name.startswith("target_"):
            assert first_statement_refuses(src), p.name
        else:
            assert "private_path" not in src, f"{p.name} writes private output, so it must be named target_*.py"


def test_workflows_only_on_run_branches_and_never_targets():
    assert WORKFLOWS
    for w in WORKFLOWS:
        text = w.read_text()
        on = yaml.safe_load(text)[True]          # YAML reads the key `on` as true
        assert set(on) == {"push"} and set(on["push"]) == {"branches"}, w.name
        assert all(b.startswith("run/") for b in on["push"]["branches"]), w.name
        assert "target_" not in text and "private/" not in text, w.name
        assert "GITHUB_ACTIONS:" not in text and "\nCI:" not in text and " CI:" not in text, w.name


def test_nothing_private_is_tracked():
    import subprocess
    out = subprocess.run(["git", "ls-files", "private", "sources/prior_ai"], cwd=ROOT, capture_output=True, text=True)
    assert out.stdout == ""
