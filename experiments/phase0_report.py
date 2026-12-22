"""Generate reports/phase0_setup.md and reports/claims_ledger.csv from result files."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mccormick import reporting  # noqa: E402
from mccormick.runmeta import ROOT, Run, load_config, parse_args  # noqa: E402


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    with Run("phase0_report", args, cfg) as run:
        claims = reporting.build_claims(ROOT, cfg["claims"])
        text, used = reporting.render((ROOT / cfg["template"]).read_text(), claims)
        (ROOT / cfg["report"]).write_text(text)
        reporting.write_claims_ledger(ROOT / cfg["claims_ledger"], claims, {k: [cfg["report"]] for k in used})
        run.result.update({"claims": len(claims), "unused": sorted(set(claims) - set(used))})


if __name__ == "__main__":
    main()
