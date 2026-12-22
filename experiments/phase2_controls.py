"""Phase 2 control runs: decoy reference distributions and the power gate. Modes: pilot | chunk | merge.

Everything measured here is a decoy or an imitation note. The transcriptions are read only to build decoys on their
layout and character counts; the notes themselves are never measured (that is experiments/target_phase2_compare.py).

pilot    time a few units at full local load, write the job matrix and the size estimate
chunk    run one slice of one kind, as a matrix job does
merge    check that all slices are present, clean and from one commit, then write references and the power gate
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
from joblib import Parallel, delayed

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mccormick import families as F, matrix, phase2 as P  # noqa: E402
from mccormick.guard import on_ci  # noqa: E402
from mccormick.intervals import clopper_pearson  # noqa: E402
from mccormick.runmeta import ROOT, Run, sha256_file  # noqa: E402
from mccormick.structure import measure  # noqa: E402

LOCAL_MAX_WORKERS = 3
IMITATIONS = F.C4 + F.C5
BATCH = 100


def replicates(plan):
    """Units per kind: one per reading for each family, one per imitation note for the power gate."""
    n = len(plan["readings"]["frozen"]) + plan["readings"]["sampled"]
    return {**{f: n for f in F.FAMILIES}, "power": len(IMITATIONS) * plan["power_gate"]["positives_per_kind"]}


def rounded(x):
    if isinstance(x, dict):
        return {k: rounded(v) for k, v in x.items()}
    if isinstance(x, list):
        return [rounded(v) for v in x]
    return float(f"{x:.9g}") if isinstance(x, float) else x


def decoy_reference(family, L, rng, plan, n):
    M, matched = [], 0
    for a in range(0, n, BATCH):
        made = [F.make(family, L, rng, plan) for _ in range(min(BATCH, n - a))]
        matched += sum(m for _, m in made)
        M.append(measure(np.stack([x for x, _ in made]), L))
    return {**P.reference(np.concatenate(M)), "matched_share": matched / n}


def unit(plan, seed, kind, r, n):
    """One unit of work. Returns (row, cpu seconds)."""
    t0 = time.process_time()
    rng = matrix.rng_for(seed, list(replicates(plan)), kind, r)
    read = P.readings(plan)
    if kind != "power":
        name, lines = read[r]
        return {"r": r, "reading": name, "ref": rounded(decoy_reference(kind, P.layout(lines), rng, plan, n))}, \
            time.process_time() - t0
    per = plan["power_gate"]["positives_per_kind"]
    k, j = divmod(r, per)
    L = P.layout(dict(read)["reconciled"])
    pool = F.files("positive", F.brown_words(plan["corpus"]["file"], plan["corpus"]["sha256"]))
    order = np.random.default_rng([seed, 2]).permutation(len(pool))
    fid = pool[order[r % len(pool)]]
    x, matched = F.make(IMITATIONS[k], L, rng, plan, "positive", fid)
    v = measure(x, L)[0]
    shuffled = measure(F.shuffle("C3", x, L.page, rng), L)[0]
    row = {"r": r, "kind": IMITATIONS[k], "file": fid, "matched": bool(matched), "p": {}}
    for f in F.SHUFFLES:
        M = np.concatenate([measure(np.stack([F.shuffle(f, x, L.page, rng) for _ in range(min(BATCH, n - a))]), L)
                            for a in range(0, n, BATCH)])
        ref = P.reference(M)
        row["p"][f] = P.test(v, ref)["p"]
        if f == "C3":
            row["p_calibration"] = P.test(shuffled, ref)["p"]
    return rounded(row), time.process_time() - t0


def pilot(run, plan, args):
    c = plan["run"]["pilot"]
    reps = replicates(plan)
    todo = [(k, r) for k in reps for r in range(c["units"])]
    t0 = time.monotonic()
    out = Parallel(n_jobs=min(c["workers"], LOCAL_MAX_WORKERS))(delayed(unit)(plan, args.seed, k, r, c["decoys"]) for k, r in todo)
    scale = plan["test"]["replicates"] / c["decoys"]
    secs = {k: float(np.mean([t for (kk, _), (_, t) in zip(todo, out) if kk == k])) * scale for k in reps}
    m = plan["run"]["matrix"]
    p = matrix.plan(reps, secs, m["workers"], m["max_job_hours"], m["safety"])
    decoys = sum(n * plan["test"]["replicates"] * (3 if k == "power" else 1) for k, n in reps.items())
    run.result.update({"pilot_wall_seconds": time.monotonic() - t0, "cpu_seconds_per_unit": secs, "units": reps,
                       "decoys_total": decoys, "cpu_hours_with_safety": p["cpu_hours"],
                       "cpu_hours_expected": p["cpu_hours"] / m["safety"], "jobs": len(p["include"]),
                       "longest_job_minutes_with_safety": max(
                           math.ceil(reps[j["kind"]] / j["parts"]) * secs[j["kind"]] * m["safety"] / m["workers"] / 60
                           for j in p["include"]),
                       "budget_cpu_hours": plan["run"]["max_total_cpu_hours"]})
    (ROOT / "configs/ci/phase2_matrix.json").write_text(json.dumps({"include": p["include"]}, indent=1) + "\n")
    if p["cpu_hours"] > plan["run"]["max_total_cpu_hours"]:
        raise RuntimeError("pilot projects over budget; stop")


def chunk(run, plan, args):
    if not on_ci() and args.n_jobs > LOCAL_MAX_WORKERS:
        raise RuntimeError(f"at most {LOCAL_MAX_WORKERS} workers locally (CLAUDE.md section 1A)")
    idx = matrix.part_range(replicates(plan)[args.kind], args.part, args.parts)
    if args.units:
        idx = idx[:args.units]
    out = Parallel(n_jobs=args.n_jobs)(delayed(unit)(plan, args.seed, args.kind, r, plan["test"]["replicates"]) for r in idx)
    run.result.update({"kind": args.kind, "part": args.part, "parts": args.parts, "rows": [o[0] for o in out],
                       "cpu_seconds": sum(o[1] for o in out)})


def rate(hits):
    lo, hi = clopper_pearson(int(sum(hits)), len(hits), 0.95)
    return {"successes": int(sum(hits)), "n": len(hits), "rate": float(np.mean(hits)), "ci95": [lo, hi]}


def pooled(rows, hit):
    """Rate over Brown files, each file one cluster."""
    by = {}
    for x in rows:
        by.setdefault(x["file"], []).append(hit(x))
    k = sum(float(np.mean(v)) for v in by.values())
    lo = clopper_pearson(math.floor(k + 1e-9), len(by), 0.95)[0]
    hi = clopper_pearson(math.ceil(k - 1e-9), len(by), 0.95)[1]
    return {"positives": len(rows), "clusters": len(by), "rate": k / len(by), "ci95": [lo, hi]}


def merge(run, plan, args):
    rows, problems, commits = matrix.merge((args.dir / "chunks").glob("*.json"), replicates(plan), args.seed)
    if problems:
        run.result["problems"] = problems
        raise RuntimeError(f"{len(problems)} problems, first: {problems[0]}")
    refs = {f: {x["reading"]: x["ref"] for x in rows[f]} for f in F.FAMILIES}
    path = args.dir / "references.json"
    path.write_text(json.dumps(refs, separators=(",", ":")) + "\n")
    alpha, pg = P.threshold(plan), plan["power_gate"]
    gate, power = {}, rows["power"]
    for f in F.SHUFFLES:
        g = pooled(power, lambda x: x["p"][f] <= alpha)
        g["by_kind"] = {k: rate([x["p"][f] <= alpha for x in power if x["kind"] == k]) for k in IMITATIONS}
        gate[f] = g
    L = P.layout(dict(P.readings(plan))["reconciled"])
    shuffles = {}
    for i, s in enumerate(F.SHUFFLES):
        rng = np.random.default_rng([args.seed, 3, i])
        shuffles[s] = measure(np.stack([F.shuffle(s, L.code, L.page, rng) for _ in range(pg["positives_per_kind"])]), L)
    for f in IMITATIONS:
        by = {s: rate([P.test(v, refs[f]["reconciled"])["p"] <= alpha for v in M]) for s, M in shuffles.items()}
        gate[f] = {"rate": by["C3"]["rate"], "ci95": by["C3"]["ci95"], "positives": by["C3"]["n"], "by_kind": by}
    for g in gate.values():
        g["passes"] = g["rate"] >= pg["threshold"]
    run.result.update({"problems": [], "chunk_commit": commits[0], "alpha_corrected": alpha,
                       "references_sha256": sha256_file(path), "gate": gate,
                       "calibration": pooled(power, lambda x: x["p_calibration"] <= 0.05),
                       "matched_share_min": {f: min(v["matched_share"] for v in refs[f].values()) for f in F.FAMILIES},
                       "positives_matched_share": float(np.mean([x["matched"] for x in power])),
                       "cpu_seconds": sum(json.loads(p.read_text())["result"]["cpu_seconds"]
                                          for p in (args.dir / "chunks").glob("*.json"))})


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--config", type=Path, required=True)
    p.add_argument("--mode", choices=["pilot", "chunk", "merge"], required=True)
    p.add_argument("--kind")
    p.add_argument("--part", type=int, default=0)
    p.add_argument("--parts", type=int, default=1)
    p.add_argument("--units", type=int, default=0, help="only the first units of the part, for the Mac/runner check")
    p.add_argument("--n-jobs", type=int, default=1)
    p.add_argument("--dir", type=Path, default=ROOT / "results/phase2/controls")
    args = p.parse_args()
    args.dir = args.dir.resolve()
    plan = P.load_plan()
    if args.config.resolve() != P.PLAN or args.seed != plan["seed"]:
        raise SystemExit("use the frozen plan and its seed")
    F.ensure_corpus(plan)
    name = {"pilot": "pilot.json", "merge": "gate.json", "chunk": f"chunks/{args.kind}_{args.part}.json"}[args.mode]
    cfg = {**plan, "budget_seconds": plan["run"]["budget_seconds"]}
    with Run(f"phase2_{args.mode}", args, cfg, out_path=args.dir / name) as run:
        {"pilot": pilot, "chunk": chunk, "merge": merge}[args.mode](run, plan, args)


if __name__ == "__main__":
    main()
