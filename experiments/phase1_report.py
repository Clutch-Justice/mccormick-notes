"""Generate one phase report (the one named in the config), and the claims ledger for every phase report so far, from result files."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mccormick import reporting  # noqa: E402
from mccormick.runmeta import ROOT, Run, load_config, parse_args  # noqa: E402


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    with Run(cfg["experiment"], args, cfg) as run:
        claims = reporting.build_claims(ROOT, cfg["claims"])
        text, used = reporting.render((ROOT / cfg["template"]).read_text(), claims)
        (ROOT / cfg["report"]).write_text(text)
        every, used_in = {}, {}
        for name in cfg["ledger_configs"]:
            c = load_config(ROOT / name)
            every.update(reporting.build_claims(ROOT, c["claims"]))
            for k in reporting.render((ROOT / c["template"]).read_text(), every)[1]:
                used_in[k] = [c["report"]]
        reporting.write_claims_ledger(ROOT / cfg["claims_ledger"], every, used_in)
        run.result.update({"claims": len(claims), "unused": sorted(set(claims) - set(used))})


if __name__ == "__main__":
    main()
