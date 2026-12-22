"""McCormick Notes Project library.

Generic code is imported unchanged from the vendored Project Zodiac library (vendor/project_zodiac, pinned and
hash-checked). Modules here are the adaptations: wider alphabet, line structure, this repository's paths and rules.
"""
import sys as _sys
from pathlib import Path as _Path

VENDOR = _Path(__file__).resolve().parents[2] / "vendor" / "project_zodiac"
if str(VENDOR / "src") not in _sys.path:
    _sys.path.insert(0, str(VENDOR / "src"))
