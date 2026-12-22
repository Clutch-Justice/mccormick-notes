import json
from argparse import Namespace

import pytest

from mccormick import ledger, matrix, reporting
from mccormick.intervals import clopper_pearson, clusters
from mccormick.runmeta import ROOT, Run


def row(i, cipher="page1", ph="h", variant="v"):
    r = {k: f"{k}{i}" for k in ledger.FIELDS if k != "counts_toward_denominator"}
    r.update(cipher=cipher, parameters_hash=ph, transcription_variant=variant)
    return r


def test_ledger_counts_target_configurations_once_and_controls_never(tmp_path):
    p = tmp_path / "l.csv"
    p.write_text(",".join(ledger.FIELDS) + "\n")
    ledger.append([row(1), row(2), row(3, variant="w"), row(4, "page2"), row(5, "control:x"), row(6, "control:x")], p)
    rows = ledger.read_rows(p)
    assert [r["counts_toward_denominator"] for r in rows] == ["1", "0", "1", "1", "0", "0"]
    assert ledger.denominator(rows) == 3
    ledger.validate(rows)
    for bad in [row(1), row(7, "Z13"), {**row(8, "control:x"), "counts_toward_denominator": "1"}]:
        with pytest.raises(ValueError):
            ledger.append([bad], p)


def test_repository_ledger_is_valid():
    rows = ledger.read_rows()
    ledger.validate(rows)
    assert len({r["trial_id"] for r in rows}) == len(rows)


def test_run_metadata_has_no_local_folder_names(tmp_path):
    out = tmp_path / "r.json"
    with Run("t", Namespace(seed=1, config=ROOT / "configs/phase0/plan.yaml"), {}, out_path=out):
        pass
    m = json.loads(out.read_text())["meta"]
    assert m["config_file"] == "configs/phase0/plan.yaml" and m["status"] == "complete"


def test_streams_and_ranges():
    kinds = ["a", "b"]
    x = [matrix.rng_for(1, kinds, k, r).integers(1 << 60) for k in kinds for r in range(3)]
    assert len(set(x)) == 6
    assert x[0] == matrix.rng_for(1, kinds, "a", 0).integers(1 << 60)
    assert [i for p in range(4) for i in matrix.part_range(10, p, 4)] == list(range(10))
    with pytest.raises(ValueError):
        matrix.part_range(10, 4, 4)


def chunk(d, name, rs, commit="c", dirty=False, status="complete", seed=1, cfg="h"):
    (d / name).write_text(json.dumps({"meta": {"git": {"commit": commit, "dirty": dirty}, "seed": seed, "status": status,
                                               "config_hash": cfg}, "result": {"kind": "a", "rows": [{"r": r} for r in rs]}}))


@pytest.mark.parametrize("second,ok", [
    ({"rs": [2, 3]}, True), ({"rs": [3]}, False), ({"rs": [1, 2, 3]}, False), ({"rs": [2, 3, 4]}, False),
    ({"rs": [2, 3], "commit": "d"}, False), ({"rs": [2, 3], "dirty": True}, False), ({"rs": [2, 3], "seed": 2}, False),
    ({"rs": [2, 3], "status": "error"}, False), ({"rs": [2, 3], "cfg": "z"}, False)])
def test_merge_accepts_only_complete_same_commit_chunks(tmp_path, second, ok):
    chunk(tmp_path, "1.json", [0, 1])
    chunk(tmp_path, "2.json", **second)
    rows, problems, _ = matrix.merge(tmp_path.glob("*.json"), {"a": 4}, 1)
    assert (not problems) == ok
    if ok:
        assert [x["r"] for x in rows["a"]] == [0, 1, 2, 3]


def test_plan_sizes_jobs():
    p = matrix.plan({"a": 100}, {"a": 36.0}, workers=2, max_job_hours=0.25, safety=1.0)
    assert len(p["include"]) == 2 and p["cpu_hours"] == pytest.approx(1.0)


def test_intervals():
    lo, hi = clopper_pearson(5, 10, 0.95)
    assert lo == pytest.approx(0.18709, abs=1e-4) and hi == pytest.approx(0.81291, abs=1e-4)
    assert clusters([0, 10, 40], 32)[1] == 1


def test_report_refuses_typed_numbers_and_unknown_claims():
    c = {"P0-1": {"text": "97"}}
    assert reporting.render("Phase 0, H1 and `v2`: {P0-1} passed", c) == ("Phase 0, H1 and `v2`: 97 passed", ["P0-1"])
    with pytest.raises(ValueError):
        reporting.render("97 passed", c)
    with pytest.raises(KeyError):
        reporting.render("{P0-2}", c)
