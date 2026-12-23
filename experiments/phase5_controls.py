"""Phase 5 controls: decoys and known answers for the simple-cipher test. Safe on CI: never solves the notes.

Modes: plan (cost and matrix), chunk (one matrix job), merge (power gate). Stages: "first" (done 2026-12-22), "lists"
(the replacement list decoys of amendment 1) and "rest" (more decoys for the pairs that passed)."""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
from joblib import Parallel, delayed

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mccormick import cipher as K, confirm as T, ledger  # noqa: E402
from mccormick.matrix import part_range  # noqa: E402
from mccormick.prereg import PLAN, check_lock  # noqa: E402
from mccormick.runmeta import ROOT, Run, load_config  # noqa: E402

DIR = ROOT / "results/phase5/controls"
MATRIX = ROOT / "configs/ci/phase5_matrix.json"


def units(plan, name, stage):
    if name == "answers":
        return range(4 * len(T.gate_files()))         # genre x (with reading errors, clean) x file
    a, b = plan["decoys"]["first_stage"], plan["decoys"]["total"]
    return range(a, b) if stage == "rest" else range(a)


def work(kind, name, i, seed):
    if name != "answers":
        if name in K.MATCHED_LISTS:
            seed = load_config(PLAN)["amendment_1"]["seed"]
        return round(T.decoy(kind, name, i, [seed, 1]), 6)
    n = len(T.gate_files())
    g, clean = T.GENRES[i // (2 * n)], (i // n) % 2 == 1
    r = T.known_answer(kind, g, i % n, not clean, [seed, 2, int(clean)])
    return {"genre": g, "misread": not clean, "file": i % n, "score": round(r["score"], 6), "ge_truth": r["ge_truth"]}


def pairs(plan, stage):
    gate = json.loads((ROOT / "results/phase4/solver_gate.json").read_text())["result"]["kinds"]
    kinds = [k for k in K.KINDS if gate[k]["passes"]]
    if stage == "first":
        return [(k, f) for k in kinds for f in plan["decoys"]["families"] + ["answers"]], gate
    if stage == "lists":
        return [(k, f) for k in kinds for f in K.MATCHED_LISTS], gate
    first = json.loads((DIR / "gate_lists.json").read_text())["result"]["power"]
    return [(k, f) for k in kinds for f in plan["decoys"]["families"]
            if first[k][f]["passes"] and all(first[k][r]["passes"] for r in plan["decision"]["required_families"])], gate


def usage():
    """(CPU-hours used on GitHub so far, CPU-seconds per solve by cipher kind), from the control pieces' own timings."""
    spent, sec, n = 0.0, {}, {}
    for f in (DIR / "chunks").glob("*.json"):
        d = json.loads(f.read_text())
        t, k = d["meta"]["wall_clock_seconds"] * d["config"]["run"]["matrix"]["workers"], d["result"]["kind"]
        spent += t / 3600
        sec[k], n[k] = sec.get(k, 0) + t, n.get(k, 0) + len(d["result"]["ids"])
    return spent, {k: sec[k] / n[k] for k in sec}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--mode", choices=["plan", "chunk", "merge"], required=True)
    p.add_argument("--stage", choices=["first", "lists", "rest"], required=True)
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--config", type=Path, required=True)
    p.add_argument("--kind")
    p.add_argument("--name")
    p.add_argument("--part", type=int, default=0)
    p.add_argument("--parts", type=int, default=1)
    p.add_argument("--n-jobs", type=int, default=3)
    args = p.parse_args()
    check_lock()
    plan = load_config(PLAN)
    if args.config.resolve() != PLAN or args.seed != plan["seeds"]["controls"]:
        raise SystemExit("use the locked plan and its control seed")
    if args.mode == "plan":
        if args.stage == "first":
            raise SystemExit("the first stage is done and is not repeated (amendment 1)")
        todo, _ = pairs(plan, args.stage)
        spent, speed = usage()
        m, jobs, cpu = plan["run"]["matrix"], [], 0.0
        for k, f in todo:
            c = len(units(plan, f, args.stage)) * speed[k] * m["safety"]
            cpu += c
            parts = max(1, math.ceil(c / m["workers"] / 3600 / m["max_job_hours"]))
            jobs += [{"stage": args.stage, "kind": k, "name": f, "part": q, "parts": parts} for q in range(parts)]
        cap = plan["run"]["max_total_cpu_hours"]
        print(f"{args.stage}: {len(jobs)} jobs, {cpu / 3600 / m['safety']:.1f} CPU-hours expected, {cpu / 3600:.1f} with margin; "
              f"already used {spent:.1f}; total with margin {spent + cpu / 3600:.1f} of {cap}")
        if spent + cpu / 3600 > plan["run"]["max_total_cpu_hours"] or len(jobs) > 256:
            raise SystemExit("over budget or over the 256-job limit")
        MATRIX.write_text(json.dumps({"include": jobs}) + "\n")
        return
    if args.mode == "chunk":
        out = DIR / "chunks" / f"{args.stage}_{args.kind}_{args.name}_{args.part}.json"
        with Run("phase5_controls", args, plan, out_path=out) as run:
            u = units(plan, args.name, args.stage)
            ids = [u[j] for j in part_range(len(u), args.part, args.parts)]
            T.model()
            rows = Parallel(args.n_jobs)(delayed(work)(args.kind, args.name, i, args.seed) for i in ids)
            run.result.update({"stage": args.stage, "kind": args.kind, "name": args.name, "ids": ids, "rows": rows,
                               "model_sha256": T.model().sha256})
        return
    with Run("phase5_power_gate", args, plan, out_path=DIR / f"gate_{args.stage}.json") as run:
        stages = ["first", "lists", "rest"][:{"first": 1, "lists": 2, "rest": 3}[args.stage]]
        data, metas = {}, set()
        for f in sorted((DIR / "chunks").glob("*.json")):
            d = json.loads(f.read_text())
            r, m = d["result"], d["meta"]
            if m["status"] == "error" or m["git"]["dirty"]:
                raise RuntimeError(f"{f.name} is not clean and complete")
            if r["stage"] in stages and r["name"] in plan["decoys"]["families"] + ["answers"]:
                metas.add((r["stage"], m["git"]["commit"], m["config_hash"], r["model_sha256"]))
                for i, x in zip(r["ids"], r["rows"]):
                    if i in data.setdefault((r["kind"], r["name"]), {}):
                        raise RuntimeError(f"{f.name}: unit {i} repeated")
                    data[(r["kind"], r["name"])][i] = x
        want = {"first": plan["amendment_1"]["first_stage_config_hash"]}      # later stages: the amended plan
        if len(metas) != len(stages) or len({m[3] for m in metas}) != 1 or \
                any(m[2] != want.get(m[0], run.meta["config_hash"]) for m in metas):
            raise RuntimeError("chunks come from different commits, plans or models")
        lev = T.level(plan, ledger.denominator(ledger.read_rows()) + len(K.KINDS))
        power, scores = {}, {}
        for k, name in sorted(data):
            n = (4 * len(T.gate_files())) if name == "answers" else \
                plan["decoys"]["first_stage" if (args.stage != "rest" or len(data[(k, name)]) == plan["decoys"]["first_stage"]) else "total"]
            if sorted(data[(k, name)]) != list(range(n)):
                raise RuntimeError(f"{k} {name}: units missing")
            scores.setdefault(k, {})[name] = [data[(k, name)][i] for i in range(n)]
        for k, by in scores.items():
            ans = {g: np.array([r["score"] for r in by["answers"] if r["genre"] == g and r["misread"]]) for g in T.GENRES}
            power[k] = {}
            for f in plan["decoys"]["families"]:
                full = len(by[f]) == plan["decoys"]["total"]
                use = lev if full else 1.5 / (len(by[f]) + 1)      # first stage: must beat every decoy
                power[k][f] = {**T.power(ans, np.array(by[f]), use, plan["power_gate"]["threshold"]), "decoys": len(by[f])}
                if args.stage == "rest" and not full:
                    power[k][f]["passes"] = False
        run.result.update({"level": lev, "power": power})
        (DIR / f"scores_{args.stage}.json").write_text(json.dumps(scores) + "\n")


if __name__ == "__main__":
    main()
