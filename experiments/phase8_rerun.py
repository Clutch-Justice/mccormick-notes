"""Phase 8 re-run, step 1: decoys, gates and true ciphers again with new seeds (configs/phase8/rerun.yaml). Safe on CI: never
solves, scores or measures the notes.

Modes: plan (cost and matrix), chunk (one matrix job), merge (gates and comparison), sample (Mac), parity (Mac against GitHub)."""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
from joblib import Parallel, delayed

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase2_controls as C2  # noqa: E402
import phase5_controls as C5  # noqa: E402
import phase6_controls as C6  # noqa: E402
from mccormick import abbrev as B, cipher as K, confirm as T, families as F, phase2 as P  # noqa: E402
from mccormick.guard import on_ci  # noqa: E402
from mccormick.intervals import clopper_pearson  # noqa: E402
from mccormick.matrix import part_range  # noqa: E402
from mccormick.runmeta import ROOT, Run, load_config, sha256_file  # noqa: E402
from mccormick.structure import measure  # noqa: E402

PLAN = ROOT / "configs/phase8/rerun.yaml"
DIR = ROOT / "results/phase8/rerun"
MATRIX = ROOT / "configs/ci/phase8_matrix.json"


def load(p):
    return json.loads((ROOT / p).read_text())


def tasks(cfg):
    """{task: number of units}"""
    n = len(T.gate_files())
    fam = load_config(T.PLAN)["decoys"]["families"]
    return {**{f"p2.{k}": v for k, v in C2.replicates(P.load_plan()).items()},
            **{f"p4.{k}": 2 * n for k in K.KINDS},
            **{f"p5.{k}.{f}": cfg["decoys_p5"] for k in K.KINDS for f in fam},
            **{f"p5.{k}.answers": 2 * n for k in K.KINDS},
            **{f"p6.{s}": len(C6.units()) for s in B.STRENGTHS}}


def work(task, u, seeds):
    part, name, *rest = task.split(".")
    if part == "p2":
        plan = P.load_plan()
        return C2.unit(plan, seeds["p2_power" if name == "power" else "p2"], name, u, plan["test"]["replicates"])[0]
    if part == "p6":
        return B.gate_unit(name, *C6.units()[u], C6.files(), seeds["p6"])
    n = len(T.gate_files())
    if part == "p5" and rest[0] != "answers":
        return round(T.decoy(name, rest[0], u, [seeds["p5"], 1]), 6)
    g, i = T.GENRES[u // n], u % n
    r = T.known_answer(name, g, i, i % 2 == 1, [seeds["p4"]]) if part == "p4" else T.known_answer(name, g, i, True, [seeds["p5"], 2])
    return {"genre": g, "file": i, "score": round(r["score"], 6), "ge_truth": r["ge_truth"]}


# ---------------------------------------------------------------- size

def speeds():
    """CPU-seconds per unit on GitHub, from the first runs' own timings."""
    _, solve = C5.usage()
    pilot = load("results/phase2/controls/pilot.json")["result"]
    slow = load("results/phase2/controls/gate.json")["result"]["cpu_seconds"] / 3600 / pilot["cpu_hours_expected"]
    out = {f"p2.{k}": v * max(1.0, slow) for k, v in pilot["cpu_seconds_per_unit"].items()}
    for k in K.KINDS:
        out[f"p4.{k}"] = out[f"p5.{k}"] = solve[k]
    for s in B.STRENGTHS:
        ds = [json.loads(f.read_text()) for f in (C6.DIR / "chunks").glob(f"{s}_*.json")]
        out[f"p6.{s}"] = sum(d["meta"]["wall_clock_seconds"] * d["config"]["run"]["jobs_workers"] for d in ds) / sum(len(d["result"]["ids"]) for d in ds)
    return out


def plan_mode(cfg):
    sp, m, jobs, cpu = speeds(), cfg["run"]["matrix"], [], {}
    for t, n in tasks(cfg).items():
        c = n * (sp[t] if t in sp else sp[t.rsplit(".", 1)[0]]) * m["safety"]
        cpu[t[:2]] = cpu.get(t[:2], 0) + c / 3600
        parts = max(1, math.ceil(c / m["workers"] / 3600 / m["max_job_hours"]))
        jobs += [{"task": t, "part": q, "parts": parts} for q in range(parts)]
    tot = sum(cpu.values())
    print({k: round(v / m["safety"], 1) for k, v in cpu.items()})
    print(f"{len(jobs)} jobs, {tot / m['safety']:.0f} CPU-hours expected, {tot:.0f} with margin, cap {cfg['run']['max_cpu_hours']}")
    if tot > cfg["run"]["max_cpu_hours"] or len(jobs) > 256:
        raise SystemExit("over budget or over the 256-job limit")
    MATRIX.write_text(json.dumps({"include": jobs}) + "\n")


# ---------------------------------------------------------------- merge

def collect(cfg, config_hash):
    """Every unit exactly once, from clean, complete pieces of one commit, plan, model and seed set. Keeps each piece's hash."""
    got, commits, models, pieces = {t: {} for t in tasks(cfg)}, set(), set(), {}
    for f in sorted((DIR / "chunks").glob("*.json")):
        d = json.loads(f.read_text())
        m, r = d["meta"], d["result"]
        if m["status"] != "complete" or m["git"]["dirty"] or m["config_hash"] != config_hash or m["seed"] != cfg["seeds"]["p2"]:
            raise RuntimeError(f"{f.name} is not clean, complete and from this plan")
        commits.add(m["git"]["commit"])
        models.add(r["model_sha256"])
        pieces[f.name] = sha256_file(f)
        for i, x in zip(r["ids"], r["rows"], strict=True):
            if i in got[r["task"]]:
                raise RuntimeError(f"{f.name}: unit {i} repeated")
            got[r["task"]][i] = x
    bad = [t for t, n in tasks(cfg).items() if sorted(got[t]) != list(range(n))]
    if bad or len(commits) != 1 or len(models) != 1:
        raise RuntimeError(f"units missing in {bad[:5]}, or pieces from {len(commits)} commits and {len(models)} models")
    return {t: [v[i] for i in sorted(v)] for t, v in got.items()}, commits.pop(), models.pop(), pieces


def gates(rows, cfg):
    """{part: {name: {passes, share, threshold}}} by the original rules, plus the true-cipher scores."""
    out, plan2 = {"p2": {}, "p4": {}, "p5": {}, "p6": {}}, P.load_plan()
    alpha, pg = P.threshold(plan2), plan2["power_gate"]
    for f in F.SHUFFLES:
        g = C2.pooled(rows["p2.power"], lambda x: x["p"][f] <= alpha)
        out["p2"][f] = {"share": g["rate"], "ci95": g["ci95"], "threshold": pg["threshold"]}
    L = P.layout(dict(P.readings(plan2))["reconciled"])
    rng = np.random.default_rng([cfg["seeds"]["p2_shuffles"]])
    M = measure(np.stack([F.shuffle("C3", L.code, L.page, rng) for _ in range(pg["positives_per_kind"])]), L)
    for f in C2.IMITATIONS:
        ref = next(x["ref"] for x in rows[f"p2.{f}"] if x["reading"] == "reconciled")
        g = C2.rate([P.test(v, ref)["p"] <= alpha for v in M])
        out["p2"][f] = {"share": g["rate"], "ci95": g["ci95"], "threshold": pg["threshold"]}
    answers, thr4 = {}, load_config(T.SOLVER)["gate"]["threshold"]
    plan5 = load_config(T.PLAN)
    for k in K.KINDS:
        by = {g: [r["ge_truth"] for r in rows[f"p4.{k}"] if r["genre"] == g] for g in T.GENRES}
        worst = min(by.values(), key=np.mean)
        out["p4"][k] = {"share": float(np.mean(worst)), "ci95": list(clopper_pearson(sum(worst), len(worst), 0.95)), "threshold": thr4}
        answers[k] = {g: np.array([r["score"] for r in rows[f"p5.{k}.answers"] if r["genre"] == g]) for g in T.GENRES}
        for f in plan5["decoys"]["families"]:
            d = np.array(rows[f"p5.{k}.{f}"])
            w = T.power(answers[k], d, 1.5 / (len(d) + 1), plan5["power_gate"]["threshold"])
            out["p5"][f"{k}.{f}"] = {"share": w["share"], "by_genre": w["by_genre"], "threshold": plan5["power_gate"]["threshold"]}
    q = load_config(B.PLAN6)["gate"]
    for s in B.STRENGTHS:
        by = {}
        for (k, g, _), r in zip(C6.units(), rows[f"p6.{s}"], strict=True):
            by.setdefault(k, {}).setdefault(g, []).append(r["passes"] if "passes" in r else r["p"] <= 0.05)
        pool = {k: float(np.mean([np.mean(v) for v in x.values()])) for k, x in by.items()}
        worst = max(pool[k] for k in q["false_alarm_kinds"])
        out["p6"][s] = {"share": pool["power"], "threshold": q["power_at_least"], "false_alarm": worst, "false_alarm_limit": q["false_alarm_at_most"],
                        "by_genre": {k: {g: B.share(int(sum(v)), len(v)) for g, v in x.items()} for k, x in by.items()}}
    for part in out.values():
        for g in part.values():
            g["passes"] = bool(g["share"] >= g["threshold"] and g.get("false_alarm", 0) <= g.get("false_alarm_limit", 1))
    return out, answers


def originals():
    g2 = load("results/phase2/controls/gate.json")["result"]["gate"]
    g4 = load("results/phase4/solver_gate.json")["result"]["kinds"]
    g5 = load("results/phase5/controls/gate_lists.json")["result"]["power"]
    g6 = load("results/phase6/controls/gate.json")["result"]["strengths"]
    fam, kinds = load_config(T.PLAN)["decoys"]["families"], load_config(B.PLAN6)["gate"]["false_alarm_kinds"]
    return {"p2": {f: {"passes": v["passes"], "share": v["rate"]} for f, v in g2.items()},
            "p4": {k: {"passes": v["passes"], "share": min(x["share"] for x in v["genres"].values())} for k, v in g4.items()},
            "p5": {f"{k}.{f}": {"passes": g5[k][f]["passes"], "share": g5[k][f]["share"]} for k in K.KINDS for f in fam},
            "p6": {s: {"passes": v["passes"], "share": v["power"]["pooled"], "false_alarm": max(v[k]["pooled"] for k in kinds)} for s, v in g6.items()}}


def label(old, new, near):
    """same | close_call | not_reproduced, by the rule in the plan."""
    if old["passes"] == new["passes"]:
        return "same"
    def close(key, thr):
        return max(abs(old[key] - thr), abs(new[key] - thr)) <= near
    crossed = [k for k, t in (("share", new["threshold"]), ("false_alarm", new.get("false_alarm_limit")))
               if t is not None and (old[k] >= t) != (new[k] >= t)]
    return "close_call" if crossed and all(close(k, new["threshold"] if k == "share" else new["false_alarm_limit"]) for k in crossed) else "not_reproduced"


def merge(run, cfg):
    rows, commit, model, pieces = collect(cfg, run.meta["config_hash"])
    new, answers = gates(rows, cfg)
    old = originals()
    comp = {p: {k: {"first": old[p][k], "again": v, "outcome": label(old[p][k], v, cfg["compare"]["near"][p])} for k, v in g.items()}
            for p, g in new.items()}
    all_ = [x["outcome"] for g in comp.values() for x in g.values()]
    notes = load("results/phase5/confirmatory.json")["result"]["kinds"]
    reject = {k: {"first": notes[k]["verdict"] == "NOT_SUPPORTED",
                  "again": all(T.p_low(notes[k]["score_max"], a) <= load_config(T.PLAN)["decision"]["reject_below"] for a in v.values()),
                  "as_low": {g: C2.rate((a <= notes[k]["score_max"]).tolist()) for g, a in v.items()}} for k, v in answers.items()}
    run.result.update({"decisions": len(all_), "outcomes": {o: all_.count(o) for o in ("same", "close_call", "not_reproduced")},
                       "stable": "not_reproduced" not in all_, "comparison": comp, "below_every_true_cipher": reject,
                       "chunk_commit": commit, "model_sha256": model, "model_same_as_first": model == load("results/phase4/solver_gate.json")["result"]["model_sha256"],
                       "piece_sha256": pieces, "cpu_hours": sum(json.loads((DIR / "chunks" / f).read_text())["result"]["cpu_hours"] for f in pieces)})
    (DIR / "rows.json").write_text(json.dumps(rows, separators=(",", ":")) + "\n")


UNLOCKED = ["experiments/phase2_controls.py", "experiments/phase8_rerun.py", "src/mccormick/intervals.py", "src/mccormick/runmeta.py",
            "configs/phase8/rerun.yaml"]


def integrity(comp, mac):
    """Checks added after the fourth review (F43, F23, F45), made when the GitHub results are read. Stops on any failure."""
    import hashlib
    import subprocess
    r, c = comp["result"], comp["meta"]["git"]["commit"]
    if comp["meta"]["status"] != "complete" or r["chunk_commit"] != c or not r["model_same_as_first"] or mac["model_sha256"] != r["model_sha256"]:
        raise RuntimeError("the pieces, the merge and the Mac do not share one commit and one language model")
    show = lambda rev, f: hashlib.sha256(subprocess.run(["git", "show", f"{rev}:{f}"], cwd=ROOT, capture_output=True, check=True).stdout).hexdigest()  # noqa: E731
    files = {f: show(c, f) for f in UNLOCKED}
    changed = [f for f in UNLOCKED if f != "experiments/phase8_rerun.py" and files[f] != sha256_file(ROOT / f)]
    first = {f: show(load("results/phase2/controls/gate.json")["result"]["chunk_commit"], f) == files[f] for f in UNLOCKED[:1]}
    if changed or not all(first.values()):
        raise RuntimeError(f"files outside the locks differ from the ones the run used: {changed} {first}")
    from mccormick import ledger
    from mccormick.runmeta import config_hash, now_iso
    if not any(x["trial_id"] == "P8-RERUN" for x in ledger.read_rows()):
        ledger.append([{"trial_id": "P8-RERUN", "timestamp": now_iso(), "phase": "8", "cipher": "control:phase8",
                        "method": "new_seed_rerun_of_controls", "parameters_hash": config_hash(comp["config"])[:16],
                        "transcription_variant": "all_readings_layout_and_shuffles_only", "corpus": "Brown", "seed": str(comp["meta"]["seed"]),
                        "git_commit": c, "result_file": "results/phase8/rerun/comparison.json", "status": "complete"}])
    return {"run_commit": c, "unlocked_file_sha256_at_run_commit": files, "phase2_controls_same_as_first_run": first,
            "sampled_units": {"tasks": len({t for t, _ in mac["units"]}), "per_task": "the first units only"}}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--mode", choices=["plan", "chunk", "merge", "sample", "parity"], required=True)
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--config", type=Path, required=True)
    p.add_argument("--task")
    p.add_argument("--part", type=int, default=0)
    p.add_argument("--parts", type=int, default=1)
    p.add_argument("--n-jobs", type=int, default=3)
    args = p.parse_args()
    cfg = load_config(PLAN)
    if args.config.resolve() != PLAN or args.seed != cfg["seeds"]["p2"]:
        raise SystemExit("use the re-run plan and its first seed")
    if not on_ci() and args.n_jobs > 3:
        raise SystemExit("at most 3 workers locally (CLAUDE.md section 1A)")
    B.check_locks()
    F.ensure_corpus(P.load_plan())
    if args.mode == "plan":
        return plan_mode(cfg)
    name = {"chunk": f"chunks/{args.task}_{args.part}.json", "merge": "comparison.json", "sample": "mac_sample.json", "parity": "parity.json"}
    with Run(f"phase8_rerun_{args.mode}", args, cfg, out_path=DIR / name[args.mode]) as run:
        if args.mode == "chunk":
            ids = list(part_range(tasks(cfg)[args.task], args.part, args.parts))
            rows = Parallel(args.n_jobs)(delayed(work)(args.task, u, cfg["seeds"]) for u in ids)
            run.result.update({"task": args.task, "ids": ids, "rows": rows, "model_sha256": T.model().sha256, "cpu_hours": 0.0})
        elif args.mode == "merge":
            merge(run, cfg)
        elif args.mode == "sample":
            todo = [(t, u) for t in tasks(cfg) for u in range(cfg["mac_sample"])]
            rows = Parallel(args.n_jobs)(delayed(work)(t, u, cfg["seeds"]) for t, u in todo)
            run.result.update({"units": [list(x) for x in todo], "rows": rows, "model_sha256": T.model().sha256})
        else:
            mac, git = load("results/phase8/rerun/mac_sample.json")["result"], load("results/phase8/rerun/rows.json")
            same = [json.loads(json.dumps(r)) == git[t][u] for (t, u), r in zip(mac["units"], mac["rows"], strict=True)]
            run.result.update({"compared": len(same), "identical": sum(same), "different": [x for x, s in zip(mac["units"], same) if not s]})
            run.result.update(integrity(load("results/phase8/rerun/comparison.json"), mac))
    if args.mode == "chunk":                                  # wall time is known only after the run
        f = DIR / name["chunk"]
        d = json.loads(f.read_text())
        d["result"]["cpu_hours"] = d["meta"]["wall_clock_seconds"] * args.n_jobs / 3600
        f.write_text(json.dumps(d) + "\n")


if __name__ == "__main__":
    main()
