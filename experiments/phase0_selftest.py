"""Phase 0 self-test on synthetic text only. Modes: pilot | chunk | merge | compare. Never reads the notes.

pilot    time a few replicates of each kind and write the matrix plan
chunk    solve one slice of one kind (--kind, --part, --parts), as a matrix job does
merge    check that all slices are present, clean and from one commit, then summarise
compare  compare two merged results, for example this Mac and a GitHub runner
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np
from joblib import Parallel, delayed

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mccormick import decoys, ledger, matrix, synthetic  # noqa: E402
from mccormick.alphabet import Alphabet, fit_lm  # noqa: E402
from mccormick.guard import on_ci  # noqa: E402
from mccormick.intervals import clopper_pearson  # noqa: E402
from mccormick.runmeta import RESULTS, ROOT, Run, config_hash, git_commit, load_config, now_iso  # noqa: E402
from zodiac import phase5 as P  # noqa: E402

LOCAL_MAX_WORKERS = 3


def parse():
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--config", type=Path, required=True)
    p.add_argument("--mode", choices=["pilot", "chunk", "merge", "compare"], required=True)
    p.add_argument("--kind")
    p.add_argument("--part", type=int, default=0)
    p.add_argument("--parts", type=int, default=1)
    p.add_argument("--n-jobs", type=int, default=1)
    p.add_argument("--dir", type=Path, default=RESULTS / "phase0" / "selftest_mac")
    p.add_argument("--other", type=Path, default=RESULTS / "phase0" / "selftest_actions")
    return p.parse_args()


def build_model(cfg):
    ab = Alphabet.from_config(load_config(ROOT / cfg["alphabet"]))
    m = cfg["model"]
    train = [ab.normalise(x) for x in synthetic.lines(np.random.default_rng(m["train_seed"]), m["train_lines"])]
    lm = fit_lm(ab, m["order"], ["".join(train)])
    sha = hashlib.sha256(b"".join(t.astype("<f4").tobytes() for t in lm.tables)).hexdigest()
    return ab, lm, ab.frequencies(train), sha


def solve_one(cfg, seed, kind, r):
    ab, lm, freq, _ = build_model(cfg)
    t0 = time.process_time()
    rng = matrix.rng_for(seed, list(cfg["replicates"]), kind, r)
    lengths = cfg["line_lengths"]
    N = sum(lengths)
    truth = synthetic.text(np.random.default_rng([cfg["model"]["test_seed"], r]), ab.normalise, N)
    family = "monoalphabetic" if kind == "decoy_C1m" else kind
    ct = decoys.encipher(ab.encode(truth), ab.size, family, rng, freq, tuple(cfg["homophones"]))
    lines = decoys.reflow(ct.tolist(), lengths)
    if kind == "decoy_C1m":
        lines = decoys.make_decoy("C1m_surjective", lines, rng)
    assert [len(x) for x in lines] == lengths
    st = cfg["solver"]
    res = P.solve(P.to_ids(decoys.flatten(lines)), family, lm, rng, st["restarts"], st["sweeps"],
                  st["tau_start_per_letter"], st["tau_end_per_letter"], implementation="batched")
    b = max(res, key=lambda x: x.score)
    row = {"r": r, "s": round(b.score / N, 9), "output_sha256": hashlib.sha256(b.plaintext.encode()).hexdigest()}
    if kind != "decoy_C1m":
        row["ge_truth"] = bool(b.score >= lm.score_str(truth) - 1e-9)
        row["letters_correct"] = round(float(np.mean([a == c for a, c in zip(b.plaintext, truth)])), 6)
    return row, time.process_time() - t0


def pilot(run, cfg, args):
    st = load_config(ROOT / cfg["selftest_config"])
    n = cfg["pilot_replicates"]
    secs = {k: float(np.mean([solve_one(st, st["seed"], k, r)[1] for r in range(n)])) for k in st["replicates"]}
    p = matrix.plan(st["replicates"], secs, cfg["workers"], cfg["max_job_hours"], cfg["safety_factor"])
    cpu = p["cpu_hours"] * 3600
    run.result.update({"cpu_seconds_per_replicate": secs, "projected_cpu_seconds": cpu,
                       "projected_wall_seconds": cpu / cfg["workers"], "workers": cfg["workers"], "jobs": len(p["include"]),
                       "budget_cpu_seconds": cfg["local_cpu_budget_seconds"],
                       "within_budget": cpu <= cfg["local_cpu_budget_seconds"]})
    (ROOT / cfg["matrix_output"]).write_text(json.dumps({"include": p["include"]}, indent=1) + "\n")
    if not run.result["within_budget"]:
        raise RuntimeError("pilot projects over budget; stop")


def chunk(run, cfg, args):
    if not on_ci() and args.n_jobs > LOCAL_MAX_WORKERS:
        raise RuntimeError(f"at most {LOCAL_MAX_WORKERS} workers locally (CLAUDE.md section 1A)")
    idx = matrix.part_range(cfg["replicates"][args.kind], args.part, args.parts)
    out = Parallel(n_jobs=args.n_jobs)(delayed(solve_one)(cfg, args.seed, args.kind, r) for r in idx)
    run.result.update({"kind": args.kind, "part": args.part, "parts": args.parts, "model_sha256": build_model(cfg)[3],
                       "rows": [o[0] for o in out], "cpu_seconds": sum(o[1] for o in out)})


def merge(run, cfg, args):
    files = sorted((args.dir / "chunks").glob("*.json"))
    rows, problems, commits = matrix.merge(files, cfg["replicates"], cfg["seed"])
    models = sorted({json.loads(f.read_text())["result"].get("model_sha256") for f in files} - {None})
    if len(models) != 1:
        problems.append(f"{len(models)} different models")
    run.result.update({"chunks": len(files), "problems": problems, "complete": not problems, "commits": commits,
                       "model_sha256": models, "rows": rows})
    if problems:
        raise RuntimeError("; ".join(problems[:10]))
    summ = {}
    for kind, rs in rows.items():
        summ[kind] = {"n": len(rs), "median_score_per_symbol": float(np.median([x["s"] for x in rs]))}
        if kind != "decoy_C1m":
            k = sum(x["ge_truth"] for x in rs)
            lo, hi = clopper_pearson(k, len(rs), 0.95)
            summ[kind].update({"reached_truth": k, "reached_truth_rate": k / len(rs), "ci95_low": lo, "ci95_high": hi})
    run.result["summary"] = summ
    run.result["cpu_seconds"] = sum(json.loads(f.read_text())["result"]["cpu_seconds"] for f in files)


def compare(run, cfg, args):
    a, b = (json.loads((d / "merged.json").read_text())["result"] for d in (args.dir, args.other))
    diff = [f"{k}:{x['r']}" for k in a["rows"] for x, y in zip(a["rows"][k], b["rows"][k], strict=True) if x != y]
    run.result.update({"replicates": sum(map(len, a["rows"].values())), "different": diff,
                       "same_commit": a["commits"] == b["commits"], "same_model": a["model_sha256"] == b["model_sha256"]})
    run.result["identical"] = not diff and run.result["same_commit"] and run.result["same_model"]


def main() -> None:
    args = parse()
    cfg = load_config(args.config)
    if args.mode == "pilot":
        out = RESULTS / cfg["output"]
    else:
        if args.seed != cfg["seed"]:
            raise RuntimeError(f"seed {args.seed} != configured {cfg['seed']}")
        out = {"chunk": args.dir / "chunks" / f"{args.kind}_p{args.part}of{args.parts}.json",
               "merge": args.dir / "merged.json", "compare": RESULTS / "phase0" / "selftest_parity.json"}[args.mode]
    with Run(f"phase0_selftest_{args.mode}", args, cfg, out_path=out.resolve()) as run:
        globals()[args.mode](run, cfg, args)
    if args.mode == "merge" and not on_ci():
        ledger.append([{"trial_id": f"P0-SELFTEST-{k}", "timestamp": now_iso(), "phase": "0", "cipher": "control:synthetic",
                        "method": f"plumbing_selftest_{k}", "parameters_hash": config_hash(cfg)[:16],
                        "transcription_variant": "none", "corpus": "synthetic generator (no corpus)", "seed": args.seed,
                        "git_commit": git_commit()["commit"], "result_file": str(out.resolve().relative_to(ROOT)),
                        "status": "complete"} for k in cfg["replicates"]])


if __name__ == "__main__":
    main()
