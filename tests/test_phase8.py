import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "experiments"), str(ROOT / "src")]
import phase8_error_rates as E  # noqa: E402
from mccormick import confirm as T  # noqa: E402


def test_unit_is_the_phase5_construction_at_its_error_rate():
    """At 5% it must give exactly what the locked code gives for the same seed."""
    a = E.unit("one_to_one", 0.05, "list", 3, 7)["score"]
    assert abs(a - T.known_answer("one_to_one", "list", 3, True, [7])["score"]) < 1e-5


def test_rerun_outcomes_follow_the_plan():
    import phase8_rerun as R
    old, new = {"passes": True, "share": .55}, {"passes": False, "share": .45, "threshold": .5}
    assert R.label(old, {**new, "passes": True}, .1) == "same"
    assert R.label(old, new, .1) == "close_call"
    assert R.label({**old, "share": .9}, new, .1) == "not_reproduced"
    fa = {"passes": False, "share": .99, "threshold": .5, "false_alarm": .3, "false_alarm_limit": .1}
    assert R.label({"passes": True, "share": .99, "false_alarm": .09}, fa, .03) == "not_reproduced"
    assert R.label({"passes": True, "share": .99, "false_alarm": .09}, {**fa, "false_alarm": .11}, .03) == "close_call"


def test_rerun_seeds_are_new_and_distinct():
    import phase8_rerun as R
    seeds = list(R.load_config(R.PLAN)["seeds"].values())
    used = {r["seed"] for r in __import__("csv").DictReader(open(ROOT / "registers/trial_ledger.csv")) if r["trial_id"] != "P8-RERUN"}
    assert len(set(seeds)) == len(seeds) and not {str(s) for s in seeds} & used
    assert len(R.originals()["p2"]) + len(R.originals()["p4"]) + len(R.originals()["p5"]) + len(R.originals()["p6"]) == 43


def _piece(d, name, task, ids, **over):
    import json
    meta = {"status": "complete", "git": {"dirty": False, "commit": "c"}, "config_hash": "h", "seed": 2027010201}
    meta.update({k: v for k, v in over.items() if k in meta})
    if "commit" in over:
        meta["git"] = {"dirty": over.get("dirty", False), "commit": over["commit"]}
    (d / name).write_text(json.dumps({"meta": meta, "result": {"task": task, "ids": ids, "rows": [0] * len(ids), "model_sha256": "m", "cpu_hours": 0}}))


def test_rerun_merge_refuses_bad_pieces(tmp_path, monkeypatch):
    import pytest
    import phase8_rerun as R
    cfg = R.load_config(R.PLAN)
    monkeypatch.setattr(R, "DIR", tmp_path)
    monkeypatch.setattr(R, "tasks", lambda cfg: {"a": 2, "b": 1})
    d = tmp_path / "chunks"
    d.mkdir()
    _piece(d, "a.json", "a", [0, 1]); _piece(d, "b.json", "b", [0])
    assert set(R.collect(cfg, "h")[0]) == {"a", "b"}
    for bad in ({"ids": [0]}, {"status": "error"}, {"commit": "other"}, {"commit": "c", "dirty": True}, {"config_hash": "x"}, {"seed": 1}):
        _piece(d, "a.json", "a", bad.get("ids", [0, 1]), **{k: v for k, v in bad.items() if k != "ids"})
        with pytest.raises(RuntimeError):
            R.collect(cfg, "h")
    _piece(d, "a.json", "a", [0, 1]); _piece(d, "a2.json", "a", [1])
    with pytest.raises(RuntimeError):
        R.collect(cfg, "h")


def test_rerun_gates_give_back_the_original_decisions():
    """The original solver-gate and Phase 5 rows, put through the re-run's own gate code, must give the original gates."""
    import json
    import phase8_rerun as R
    cfg, n = R.load_config(R.PLAN), len(R.T.gate_files())
    names = [x[0] for x in R.P.readings(R.P.load_plan())]
    ref = json.loads((ROOT / "results/phase2/controls/references.json").read_text())
    rows = {f"p2.{f}": [{"r": i, "reading": m, "ref": v[m]} for i, m in enumerate(names)] for f, v in ref.items()}
    rows["p2.power"] = [{"r": i, "file": str(i), "p": {f: 0.0 for f in R.F.SHUFFLES}} for i in range(R.tasks(cfg)["p2.power"])]
    for r in json.loads((ROOT / "results/phase4/solver_gate.json").read_text())["result"]["rows"]:
        rows.setdefault("p4." + r["kind"], [None] * (2 * n))[R.T.GENRES.index(r["genre"]) * n + r["i"]] = r
    for k, by in json.loads((ROOT / "results/phase5/controls/scores_lists.json").read_text()).items():
        for f, v in by.items():
            if f == "answers":
                rows[f"p5.{k}.answers"] = sorted((r for r in v if r["misread"]), key=lambda r: (R.T.GENRES.index(r["genre"]), r["file"]))
            else:
                rows[f"p5.{k}.{f}"] = v
    for s in R.B.STRENGTHS:
        rows[f"p6.{s}"] = [{"passes": True} if k in ("power", "gaps_ignored") else {"p": 1.0} for k, _, _ in R.C6.units()]
    new, old = R.gates(rows, cfg)[0], R.originals()
    for part in ("p4", "p5"):
        assert new[part].keys() == old[part].keys()
        for k, v in new[part].items():
            assert v["passes"] == old[part][k]["passes"] and abs(v["share"] - old[part][k]["share"]) < 1e-12, (part, k)


def test_repeat_compares_six_decisions_and_uses_new_seeds():
    import csv
    import json
    import target_phase8_repeat as X
    f5 = json.loads(X.FIRST5.read_text())["result"]["kinds"]
    f6 = json.loads(X.FIRST6.read_text())["result"]["kinds"]
    c = X.compare(f5, f5, f6, f6)
    assert (c["decisions"], c["same"], c["agrees"]) == (6, 6, True)
    other = {**f5, "columns": {**f5["columns"], "verdict": "NOT_SUPPORTED"}}
    c = X.compare(f5, other, f6, f6)
    assert (c["same"], c["agrees"], c["phase5"]["columns"]["same"]) == (5, False, False)
    seeds = [str(s) for s in X.load_config(X.PLAN8)["seeds"].values()]
    used = {r["seed"] for r in csv.DictReader(open(ROOT / "registers/trial_ledger.csv")) if not r["trial_id"].endswith("-R8")}
    assert len(set(seeds)) == len(seeds) and not set(seeds) & used


def test_repeat_rows_are_not_counted_trials():
    import csv
    from mccormick import ledger
    rows = list(csv.DictReader(open(ROOT / "registers/trial_ledger.csv")))
    ledger.validate(rows)
    assert ledger.denominator(rows) == 12
    assert all(r["counts_toward_denominator"] == "0" for r in rows if r["trial_id"].endswith("-R8"))
