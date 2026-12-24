"""Phase 8: how the one-symbol-per-letter comparison depends on the assumed share of misread symbols. Made-up ciphers only;
the notes enter only through their published highest score."""
import json
import sys
from pathlib import Path

import numpy as np
from joblib import Parallel, delayed

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mccormick import cipher as K, confirm as T, solver as S  # noqa: E402
from mccormick.intervals import clopper_pearson  # noqa: E402
from mccormick.runmeta import ROOT, Run, load_config, parse_args  # noqa: E402


def unit(kind, rate, genre, i, seed):
    """Same construction as confirm.known_answer, with the share of misread symbols as an argument."""
    cfg, plan2, _, layouts = T.setup()
    rng = np.random.default_rng([seed, K.KINDS.index(kind), T.GENRES.index(genre), i])
    L = layouts[int(rng.integers(len(layouts)))]
    y, runs, page, _, _ = K.known_answer(kind, L, plan2, cfg["solver"], genre, T.gate_files()[i], rate, rng)
    r = S.solve(kind, y, runs, page, T.model(), rng, cfg["solver"])
    return {"rate": rate, "genre": genre, "score": round(r["score"] / len(y), 6)}


def main():
    args = parse_args()
    cfg = load_config(args.config)
    if args.seed != cfg["seed"]:
        raise SystemExit("use the seed in the config")
    with Run(cfg["experiment"], args, cfg) as run:
        k = cfg["kind"]
        top = json.loads((ROOT / "results/phase5/confirmatory.json").read_text())["result"]["kinds"][k]["score_max"]
        n = len(T.gate_files())
        jobs = [(k, q, g, i, args.seed) for i in range(n) for g in T.GENRES for q in cfg["rates"]]
        rows = Parallel(min(cfg["workers"], 3))(delayed(unit)(*j) for j in jobs)
        out = {}
        for q in cfg["rates"]:
            for g in T.GENRES:
                v = np.array([r["score"] for r in rows if r["rate"] == q and r["genre"] == g])
                c = int((v <= top).sum())
                out.setdefault(f"r{q * 1000:g}", {})[g] = {"at_or_below_notes": c, "of": len(v), "share": c / len(v),
                                                          "ci95": list(clopper_pearson(c, len(v), 0.95)), "lowest": float(v.min())}
        run.result.update({"kind": k, "rates": out, "scores": rows})


if __name__ == "__main__":
    main()
