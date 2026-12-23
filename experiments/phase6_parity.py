"""Phase 6: a sample of gate units on this Mac (--mode sample), then compared with GitHub's (--mode compare)."""
import argparse
import json
import sys
from pathlib import Path

from joblib import Parallel, delayed

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from mccormick import abbrev as B  # noqa: E402
from mccormick.runmeta import ROOT, Run, load_config  # noqa: E402
from phase6_controls import DIR, files, units  # noqa: E402

SAMPLE = ROOT / "results/phase6/mac_sample.json"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--mode", choices=["sample", "compare"], required=True)
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--config", type=Path, required=True)
    args = p.parse_args()
    B.check_locks()
    cfg = load_config(args.config)
    if args.mode == "sample":
        with Run("phase6_mac_sample", args, cfg, out_path=SAMPLE) as run:
            fs, todo = files(), [(s, u, x) for s in B.STRENGTHS for u, x in enumerate(units()) if x[2] in cfg["files"]]
            rows = Parallel(cfg["workers"])(delayed(B.gate_unit)(s, *x, fs, cfg["seed"]) for s, _, x in todo)
            run.result.update({"rows": [{"strength": s, "unit": u, "value": r} for (s, u, _), r in zip(todo, rows)]})
        return
    with Run("phase6_parity", args, cfg, out_path=ROOT / "results/phase6/parity.json") as run:
        theirs = {}
        for f in (DIR / "chunks").glob("*.json"):
            r = json.loads(f.read_text())["result"]
            theirs.update({(r["strength"], u): v for u, v in zip(r["ids"], r["rows"])})
        mine = json.loads(SAMPLE.read_text())["result"]["rows"]
        same = [theirs.get((r["strength"], r["unit"])) == r["value"] for r in mine]
        run.result.update({"compared": len(same), "identical": sum(same)})
        print(run.result)


if __name__ == "__main__":
    main()
