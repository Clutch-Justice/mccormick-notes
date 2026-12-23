"""Phase 4 solver gate: does the search do at least as well as the hidden truth? Known answers only, never the notes."""
import sys
import time
from pathlib import Path

import numpy as np
from joblib import Parallel, delayed

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mccormick import cipher as K, confirm as T  # noqa: E402
from mccormick.intervals import clopper_pearson  # noqa: E402
from mccormick.runmeta import Run, load_config, parse_args  # noqa: E402


def unit(kind, genre, i, seed):
    t = time.process_time()
    r = T.known_answer(kind, genre, i, i % 2 == 1, [seed])
    return {**r, "cpu": time.process_time() - t}


def main():
    args = parse_args()
    cfg = load_config(args.config)
    if args.seed != cfg["seed"]:
        raise SystemExit("use the seed in the config")
    with Run("phase4_solver_gate", args, cfg) as run:
        if run.meta["git"]["dirty"]:
            raise RuntimeError("commit the solver before the gate")
        n = len(T.gate_files())
        jobs = [(k, g, i) for k in K.KINDS for g in T.GENRES for i in range(n)]
        T.model()
        out = Parallel(cfg["workers"])(delayed(unit)(*j, cfg["seed"]) for j in jobs)
        res = {}
        for k in K.KINDS:
            res[k] = {"genres": {}}
            for g in T.GENRES:
                rows = [r for j, r in zip(jobs, out) if j[:2] == (k, g)]
                ok = [r["ge_truth"] for r in rows]
                part = lambda m: [r for r in rows if r["misread"] == m]      # noqa: E731
                res[k]["genres"][g] = {"n": n, "successes": sum(ok), "share": float(np.mean(ok)),
                                       "ci95": list(clopper_pearson(sum(ok), n, 0.95)),
                                       "share_clean": float(np.mean([r["ge_truth"] for r in part(False)])),
                                       "share_misread": float(np.mean([r["ge_truth"] for r in part(True)])),
                                       "letters_correct_clean": float(np.mean([r["letters_correct"] for r in part(False)])),
                                       "letters_correct_misread": float(np.mean([r["letters_correct"] for r in part(True)]))}
            res[k]["cpu_seconds_per_solve"] = float(np.mean([r["cpu"] for j, r in zip(jobs, out) if j[0] == k]))
            res[k]["passes"] = all(v["share"] >= cfg["gate"]["threshold"] for v in res[k]["genres"].values())
        run.result.update({"model_sha256": T.model().sha256, "kinds": res,
                           "rows": [{"kind": j[0], "genre": j[1], **{a: (round(b, 4) if isinstance(b, float) else b)
                                                                    for a, b in r.items()}} for j, r in zip(jobs, out)]})
        for k, v in res.items():
            print(k, "PASS" if v["passes"] else "FAIL", {g: (x["successes"], n) for g, x in v["genres"].items()})


if __name__ == "__main__":
    main()
