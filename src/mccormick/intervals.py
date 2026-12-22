"""Exact binomial intervals and clusters of overlapping source windows.

The functions are the vendored ones (experiments/amend4_power_intervals.py), loaded from the pinned file.
"""
import importlib.util as _u

from . import VENDOR

_spec = _u.spec_from_file_location("_zodiac_power_intervals", VENDOR / "experiments" / "amend4_power_intervals.py")
_m = _u.module_from_spec(_spec)
_spec.loader.exec_module(_m)
clopper_pearson = _m.clopper_pearson
clusters = _m.clusters
