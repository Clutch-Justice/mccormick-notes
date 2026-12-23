"""Does the exploratory test tell abbreviated English from shuffles, and does it stay quiet on structured text that is
not English? Development files and made-up answers only; the notes' letters are not used."""
import sys
from pathlib import Path

import numpy as np
from joblib import Parallel, delayed

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mccormick import abbrev as B, cipher as K  # noqa: E402
from mccormick.runmeta import Run, load_config, parse_args  # noqa: E402


def unit(s, k, g, i, seed, reps):
    _, _, words, roles, _ = B.setup()
    f = K.pool("dev", words, roles)[i]
    rng = np.random.default_rng([seed, B.STRENGTHS.index(s), B.GENRES.index(g), i, k == "gaps_ignored"])
    x = B.gaps_ignored(s, f, 0.05, rng) if k == "gaps_ignored" else B.known_answer(s, g, f, 0.05, rng)
    if k in ("relabel", "near"):
        x = x.with_letters(B.exchange(x.x, k, rng))
    return s, k, B.test(x, B.table(s), reps, reps, [seed, B.STRENGTHS.index(s), B.GENRES.index(g), i])["p"]


def main():
    args = parse_args()
    cfg = load_config(args.config)
    with Run(cfg["experiment"], args, cfg) as run:
        _, _, words, roles, _ = B.setup()
        n = len(K.pool("dev", words, roles))
        rows = Parallel(cfg["workers"])(delayed(unit)(s, k, g, i, args.seed, cfg["shuffles"]) for s in B.STRENGTHS
                                        for k in ("power", "gaps_ignored", "relabel", "near")
                                        for g in (["running"] if k == "gaps_ignored" else B.GENRES) for i in range(n))
        out = {}
        for s in B.STRENGTHS:
            for k in ("power", "gaps_ignored", "relabel", "near"):
                P = [p for a, b, p in rows if (a, b) == (s, k)]
                good = k in ("power", "gaps_ignored")
                hit = (lambda v: v < 1.5 / (cfg["shuffles"] + 1)) if good else (lambda v: v <= 0.05)
                out.setdefault(s, {})[k] = {**{x: B.share(sum(hit(p[x]) for p in P), len(P)) for x in B.NULLS},
                                            "all_three": B.share(sum(hit(max(p.values())) for p in P), len(P))}
        run.result.update({"strengths": out, "files": n})


if __name__ == "__main__":
    main()
