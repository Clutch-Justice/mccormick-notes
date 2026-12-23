"""Phase 6 gate for the EXPLORATORY abbreviated-English test. Made-up answers only: the notes' group lengths are used, their
letters never are. Modes: chunk (one strength, one part), merge."""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
from joblib import Parallel, delayed

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mccormick import abbrev as B, cipher as K  # noqa: E402
from mccormick.matrix import part_range  # noqa: E402
from mccormick.runmeta import ROOT, Run, load_config  # noqa: E402

DIR = ROOT / "results/phase6/controls"
KINDS = ["power", "gaps_ignored", "relabel", "near"]


def files():
    _, _, words, roles, _ = B.setup()
    return K.pool("gate", words, roles)


def units():
    return [(k, g, i) for k in KINDS for g in (["running"] if k == "gaps_ignored" else B.GENRES) for i in range(len(files()))]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--mode", choices=["chunk", "merge"], required=True)
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--config", type=Path, required=True)
    p.add_argument("--strength", choices=B.STRENGTHS)
    p.add_argument("--part", type=int, default=0)
    p.add_argument("--n-jobs", type=int, default=3)
    args = p.parse_args()
    B.check_locks()
    plan = load_config(B.PLAN6)
    if args.config.resolve() != B.PLAN6 or args.seed != plan["seeds"]["controls"]:
        raise SystemExit("use the locked Phase 6 plan and its control seed")
    parts = plan["run"]["parts"]
    if args.mode == "chunk":
        with Run("phase6_controls", args, plan, out_path=DIR / "chunks" / f"{args.strength}_{args.part}.json") as run:
            todo, fs = units(), files()
            ids = list(part_range(len(todo), args.part, parts))
            rows = Parallel(args.n_jobs)(delayed(B.gate_unit)(args.strength, *todo[u], fs, args.seed) for u in ids)
            run.result.update({"strength": args.strength, "ids": ids, "rows": rows})
        return
    with Run("phase6_gate", args, plan, out_path=DIR / "gate.json") as run:
        got, commits = {s: {} for s in B.STRENGTHS}, set()
        for s in B.STRENGTHS:
            for q in range(parts):
                d = json.loads((DIR / "chunks" / f"{s}_{q}.json").read_text())
                if d["meta"]["status"] == "error" or d["meta"]["git"]["dirty"] or d["meta"]["config_hash"] != run.meta["config_hash"]:
                    raise RuntimeError(f"{s} part {q} is not clean, complete and from this plan")
                commits.add(d["meta"]["git"]["commit"])
                got[s].update(zip(d["result"]["ids"], d["result"]["rows"]))
        todo = units()
        if len(commits) != 1 or any(sorted(v) != list(range(len(todo))) for v in got.values()):
            raise RuntimeError("parts missing, or from different commits")
        out = {}
        for s in B.STRENGTHS:
            by = {}
            for u, (k, g, i) in enumerate(todo):
                r = got[s][u]
                by.setdefault((k, g), {})[i] = r["passes"] if "passes" in r else r["p"] <= 0.05
            v = {k: {g: B.share(sum(x.values()), len(x)) for (kk, g), x in by.items() if kk == k} for k in KINDS}
            for k in KINDS:                    # a source file counts once in the interval: all of its texts must agree
                v[k]["pooled"] = float(np.mean([x["share"] for x in v[k].values()]))
                same = [x for (kk, _), x in by.items() if kk == k]
                agree = all if k in ("power", "gaps_ignored") else any
                v[k]["by_file"] = B.share(sum(agree(x[i] for x in same) for i in same[0]), len(same[0]))
            q = plan["gate"]
            v["passes"] = v["power"]["pooled"] >= q["power_at_least"] and \
                all(v[k]["pooled"] <= q["false_alarm_at_most"] for k in q["false_alarm_kinds"])
            out[s] = v
        run.result.update({"strengths": out})


if __name__ == "__main__":
    main()
