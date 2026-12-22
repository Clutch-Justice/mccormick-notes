"""Verify the vendored Project Zodiac files against MANIFEST.json, then run Zodiac's own tests on them, unmodified."""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mccormick import VENDOR  # noqa: E402
from mccormick.runmeta import Run, load_config, parse_args  # noqa: E402
from mccormick.vendorcheck import verify  # noqa: E402


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    with Run("phase0_vendor_check", args, cfg) as run:
        run.result["manifest"] = verify()
        if run.result["manifest"]["problems"]:
            raise RuntimeError("vendored files differ from the manifest")
        listed = sorted(t for g in cfg["groups"] for t in g)
        if listed != sorted(p.name for p in (VENDOR / "tests").glob("test_*.py")):
            raise RuntimeError("test groups do not cover every vendored test file exactly once")
        env = {**os.environ, "PYTHONPATH": str(VENDOR / "src"), "PYTHONDONTWRITEBYTECODE": "1"}
        with tempfile.TemporaryDirectory() as tmp:
            procs = []
            for i, g in enumerate(cfg["groups"]):
                xml = Path(tmp) / f"{i}.xml"
                procs.append((xml, subprocess.Popen(
                    [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", f"--junitxml={xml}",
                     *[str(VENDOR / "tests" / t) for t in g]], cwd=VENDOR, env=env, stdout=subprocess.DEVNULL)))
            tot = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0}
            skipped = []
            for xml, p in procs:
                p.wait()
                root = ET.parse(xml).getroot()
                for s in root.iter("testsuite"):
                    for k in tot:
                        tot[k] += int(s.get(k))
                for c in root.iter("testcase"):
                    for s in c.iter("skipped"):
                        skipped.append({"test": c.get("name"), "reason": s.get("message")})
        tot["passed"] = tot["tests"] - tot["failures"] - tot["errors"] - tot["skipped"]
        run.result["tests"] = tot
        run.result["skipped"] = skipped
        if tot["failures"] or tot["errors"]:
            raise RuntimeError(f"vendored tests failed: {tot}")


if __name__ == "__main__":
    main()
