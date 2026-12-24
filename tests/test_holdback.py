"""Added after the Phase 8 review: mistakes the earlier tests would have missed. The notes are never solved or scored here;
every function that would do so is replaced before the target scripts' main() is called."""
import ast
import contextlib
import json
import sys
from types import SimpleNamespace

import numpy as np
import pytest

from mccormick import abbrev as B, confirm as T
from mccormick.runmeta import ROOT, load_config

sys.path.insert(0, str(ROOT / "experiments"))


@pytest.fixture
def stage(monkeypatch, tmp_path):
    """Replace everything around main() and return what it holds back, publishes and logs."""
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    out = SimpleNamespace(held=[], logged=[], public=tmp_path / "public.json")

    @contextlib.contextmanager
    def fake_run(*a, **k):
        yield SimpleNamespace(meta={"git": {"dirty": False, "commit": "x"}}, result={})

    def prepare(M):
        monkeypatch.setattr(M, "PUBLIC", out.public)
        monkeypatch.setattr(M, "private_path", lambda rel: tmp_path / rel.replace("/", "_"))
        monkeypatch.setattr(M, "Run", fake_run)
        monkeypatch.setattr(M, "Parallel", lambda n: lambda jobs: [f(*a, **k) for f, a, k in jobs])
        monkeypatch.setattr(M.R, "hold", lambda rel, payload: out.held.append(rel))
        monkeypatch.setattr(M.R, "permit", lambda *a: None)
        monkeypatch.setattr(M.ledger, "append", out.logged.append)
        monkeypatch.setattr(M.ledger, "denominator", lambda rows: 6)      # as it stood before the Phase 5 run
    out.prepare = prepare
    return out


@pytest.mark.parametrize("score,held", [(-1000.0, True), (-3000.0, False)])
def test_phase5_publishes_only_when_nothing_is_held(stage, monkeypatch, score, held):
    import target_phase5_confirm as M
    monkeypatch.setattr(T, "reading", lambda k, i, s: {"score": score, "plain": "X"})
    monkeypatch.setattr(T, "setup", lambda: (None, None, None, [0, 1]))
    monkeypatch.setattr(T, "model", lambda: None)
    stage.prepare(M)
    monkeypatch.setattr(M.R, "check_lock", lambda: None)
    plan = load_config(M.R.PLAN)
    monkeypatch.setattr(sys, "argv", ["x", "--seed", str(plan["seeds"]["notes"]), "--config", str(M.R.PLAN)])
    M.main()
    assert stage.public.exists() is not held and bool(stage.logged) is not held
    assert ("phase5/held_ledger_rows.json" in stage.held) is held


@pytest.mark.parametrize("p,held", [(1e-6, True), (0.4, False)])
def test_phase6_publishes_only_when_nothing_is_held(stage, monkeypatch, p, held):
    import target_phase6_abbreviated as M
    monkeypatch.setattr(M, "reading", lambda s, i, seed: {"p": dict.fromkeys(B.NULLS, p), "share_fit": .5,
                                                          "bits_per_fitting_group": 3.0, "share_fit_shuffles": .5})
    monkeypatch.setattr(B, "setup", lambda: (None, None, None, None, [0, 1]))
    monkeypatch.setattr(B, "check_locks", lambda: None)
    stage.prepare(M)
    plan = load_config(B.PLAN6)
    monkeypatch.setattr(sys, "argv", ["x", "--seed", str(plan["seeds"]["notes"]), "--config", str(B.PLAN6)])
    M.main()
    assert stage.public.exists() is not held and bool(stage.logged) is not held
    assert bool(stage.held) is held


def test_phase2_verdict_direction():
    from target_phase2_compare import verdict
    assert verdict([.0001, .0002], .001) == "distinguishable"
    assert verdict([.5, .2], .001) == "not_distinguishable"
    assert verdict([.0001, .5], .001) == "depends_on_reading"


def test_abbreviated_english_scores_high_and_exchanged_letters_do_not():
    rng = np.random.default_rng(5)
    g = B.known_answer("light", "running", T.gate_files()[0], 0, rng)
    t = B.table("light")
    assert max(B.test(g, t, 200, 100, [1])["p"].values()) < 0.02
    assert max(B.test(g.with_letters(B.exchange(g.x, "relabel", rng)), t, 200, 100, [1])["p"].values()) > 0.02


def test_only_the_phase5_target_script_can_solve_the_notes():
    """confirm.reading() has no guard of its own and is locked, so no other script may call it."""
    for p in (ROOT / "experiments").glob("*.py"):
        if p.name == "target_phase5_confirm.py":
            continue
        if p.name == "target_phase8_repeat.py":      # the Phase 8 repeat: allowed only with every guard the first run had
            src = p.read_text()
            assert all(x in src for x in ("B.check_locks()", 'R.permit(k, "CONFIRMATORY", plan5)', "R.hold(", "R.public(",
                                          "already repeated")), p.name
            continue
        for n in ast.walk(ast.parse(p.read_text())):
            assert not (isinstance(n, ast.Attribute) and n.attr == "reading"), p.name


def test_published_files_hold_no_number_lists():
    """The release filter is locked and lets number lists through; none may be in what was published."""
    def lists(x):
        return isinstance(x, list) or (isinstance(x, dict) and any(map(lists, x.values())))
    for f in ("phase5/confirmatory.json", "phase6/exploratory.json", "phase8/repeat.json"):
        assert not lists(json.loads((ROOT / "results" / f).read_text())["result"]), f
