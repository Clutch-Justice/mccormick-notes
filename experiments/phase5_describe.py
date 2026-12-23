"""Where the notes' public score range falls among the known answers and decoys. Descriptive, after the verdicts; reads
public files only and never the notes or private/."""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mccormick import confirm as T  # noqa: E402
from mccormick.intervals import clopper_pearson  # noqa: E402
from mccormick.runmeta import ROOT, Run, load_config, parse_args  # noqa: E402
from phase5_controls import usage  # noqa: E402


def below(s, answers):
    k, n = int((answers <= s).sum()), len(answers)
    return {"at_or_below": k, "of": n, "share": k / n, "ci95": list(clopper_pearson(k, n, 0.95))}


def main():
    args = parse_args()
    with Run("phase5_describe", args, load_config(args.config)) as run:
        res = ROOT / "results/phase5"
        notes = json.loads((res / "confirmatory.json").read_text())["result"]["kinds"]
        scores = json.loads((res / "controls/scores_rest.json").read_text())
        kinds = {}
        for k, v in notes.items():
            ans = {g: np.array([r["score"] for r in scores[k]["answers"] if r["genre"] == g and r["misread"]]) for g in T.GENRES}
            fam = {f: np.array(scores[k][f]) for f in v["p_max"]}
            kinds[k] = {e: {"answers": {g: below(v[f"score_{e}"], a) for g, a in ans.items()},
                            "p": {f: T.p_high(v[f"score_{e}"], d) for f, d in fam.items()}} for e in ("min", "max")}
            if any(abs(kinds[k]["min"]["p"][f] - v["p_max"][f]) > 1e-12 for f in fam):
                raise RuntimeError("the control scores do not reproduce the published p-values")
        solved = sum(len(x) for s in scores.values() for f, x in s.items() if f != "answers")
        run.result.update({"kinds": kinds, "cpu_hours": usage()[0], "decoys_judged": solved})


if __name__ == "__main__":
    main()
