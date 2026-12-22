"""Record Python version, OS and pinned package versions (adapted from vendored env_record.py)."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mccormick.runmeta import ROOT, Run, environment, load_config, parse_args  # noqa: E402


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    with Run("env_record", args, cfg) as run:
        freeze = subprocess.run([sys.executable, "-m", "pip", "freeze"], capture_output=True, text=True, check=True).stdout
        run.result["environment"] = environment()
        run.result["python_version"] = ".".join(map(str, sys.version_info[:3]))
        run.result["pip_freeze"] = sorted(freeze.split())
        req = (ROOT / "requirements.txt").read_text().split()
        run.result["requirements_match_freeze"] = sorted(req) == run.result["pip_freeze"]
        run.result["notes"] = cfg["notes"]


if __name__ == "__main__":
    main()
