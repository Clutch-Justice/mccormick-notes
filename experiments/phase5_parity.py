"""Phase 5: a sample of control units on this Mac (--mode sample), then compared with GitHub's (--mode compare)."""
import argparse
import json
import sys
import time
from pathlib import Path

from joblib import Parallel, delayed

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from mccormick import cipher as K, confirm as T  # noqa: E402
from mccormick.prereg import check_lock  # noqa: E402
from mccormick.runmeta import ROOT, Run, load_config  # noqa: E402
from phase5_controls import DIR, work  # noqa: E402



def timed(kind, name, i, seed):
    t = time.process_time()
    return {"kind": kind, "name": name, "i": i, "value": work(kind, name, i, seed), "cpu": time.process_time() - t}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--mode", choices=["sample", "compare"], required=True)
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--config", type=Path, required=True)
    args = p.parse_args()
    check_lock()
    cfg = load_config(args.config)
    sample = ROOT / "results/phase5" / cfg.get("sample", "mac_sample.json")
    if args.mode == "sample":
        with Run("phase5_mac_sample", args, cfg, out_path=sample) as run:
            T.model()
            rows = Parallel(cfg["workers"])(delayed(timed)(k, n, i, cfg["seed"])
                                            for k in K.KINDS for n in cfg["names"] for i in cfg["units"])
            cpu = {k: sum(r["cpu"] for r in rows if r["kind"] == k) / sum(r["kind"] == k for r in rows) for k in K.KINDS}
            run.result.update({"rows": rows, "cpu_seconds_per_solve": cpu, "model_sha256": T.model().sha256})
        return
    with Run("phase5_parity", args, cfg, out_path=ROOT / "results/phase5" / cfg.get("comparison", "parity.json")) as run:
        mine = json.loads(sample.read_text())["result"]
        theirs, models = {}, set()
        for f in (DIR / "chunks").glob(f"{cfg['stage']}_*.json"):
            r = json.loads(f.read_text())["result"]
            models.add(r["model_sha256"])
            theirs.update({(r["kind"], r["name"], i): x for i, x in zip(r["ids"], r["rows"])})
        same = [theirs.get((r["kind"], r["name"], r["i"])) == r["value"] for r in mine["rows"]]
        run.result.update({"compared": len(same), "identical": sum(same), "same_model": models == {mine["model_sha256"]}})
        print(run.result)


if __name__ == "__main__":
    main()
