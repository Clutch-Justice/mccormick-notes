"""Compare decoy references computed on this Mac with the same units from the GitHub run. Decoys only."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mccormick.runmeta import ROOT, Run, load_config, parse_args  # noqa: E402


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    with Run("phase2_parity", args, cfg) as run:
        refs = json.loads((ROOT / cfg["references"]).read_text())
        gate = json.loads((ROOT / cfg["gate"]).read_text())
        n = same = 0
        kinds, commits = [], set()
        for f in sorted((ROOT / cfg["sample"]).glob("*.json")):
            d = json.loads(f.read_text())
            if d["result"]["kind"] not in refs:       # power-gate units are not kept by the merge step
                continue
            kinds.append(d["result"]["kind"])
            commits.add(d["meta"]["git"]["commit"])
            for x in d["result"]["rows"]:
                n += 1
                same += x["ref"] == refs[d["result"]["kind"]][x["reading"]]
        run.result.update({"compared": n, "identical": same, "all_identical": n > 0 and same == n, "kinds": kinds,
                           "same_commit": commits == {gate["result"]["chunk_commit"]}})


if __name__ == "__main__":
    main()
