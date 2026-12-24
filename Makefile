PY := .venv/bin/python
# Python 3.12 or newer. Override with `make setup BASE_PY=/path/to/python3.x`.
BASE_PY ?= $(firstword $(wildcard /opt/homebrew/bin/python3.13 /usr/local/bin/python3.13) python3.13)
SELFTEST := experiments/phase0_selftest.py --seed 2026122301 --config configs/phase0/selftest.yaml

.PHONY: setup check-python test vendor-check env plan phase0 phase0-parity report phase1 phase2-report phase3 phase4 phase5-report phase6-report phase7 phase8 phase9

setup:
	$(BASE_PY) -m venv .venv
	$(PY) -m pip install --no-deps -r requirements.txt
	$(PY) -m pip check
	$(MAKE) check-python

check-python:
	@$(PY) -c "import sys; assert sys.version_info >= (3, 12), f'need Python >= 3.12, got {sys.version}'; print('Python', sys.version.split()[0], 'OK')"

test: check-python
	$(PY) -m pytest -q tests

# Zodiac's own tests on the vendored copies, plus hash checks
vendor-check:
	$(PY) experiments/phase0_vendor_check.py --seed 0 --config configs/phase0/vendor_check.yaml

env:
	$(PY) experiments/env_record.py --seed 0 --config configs/phase0/env_record.yaml

# Time a small pilot, project the cost, and write the Actions matrix. Stops if over budget.
plan:
	$(PY) experiments/phase0_selftest.py --mode pilot --seed 2026122301 --config configs/phase0/plan.yaml

# Local copy of the control self-test (3 workers), then the report. Appends to the ledger, so it runs once per checkout.
phase0: test vendor-check env
	rm -rf results/phase0/selftest_mac/chunks
	for k in monoalphabetic homophonic decoy_C1m; do $(PY) $(SELFTEST) --mode chunk --kind $$k --n-jobs 3 || exit 1; done
	$(PY) $(SELFTEST) --mode merge
	$(MAKE) report

# After run/phase0-selftest has finished on GitHub: fetch its results branch and compare with this machine.
phase0-parity:
	git fetch origin results/phase0-selftest
	git archive FETCH_HEAD results/phase0/selftest_actions | tar -x
	$(PY) $(SELFTEST) --mode compare

report:
	$(PY) experiments/phase0_report.py --seed 0 --config configs/phase0/report.yaml

# Phase 1: build and freeze the transcription variants, then the report.
phase1: test
	$(PY) experiments/phase1_build.py --seed 0 --config configs/phase1/build.yaml
	$(PY) experiments/phase1_report.py --seed 0 --config configs/phase1/report.yaml

# Phase 2: controls come from GitHub Actions (branch run/phase2-controls); this rebuilds the summary and report.
phase2-report:
	$(PY) experiments/phase2_parity.py --seed 0 --config configs/phase2/parity.yaml
	$(PY) experiments/phase2_summary.py --seed 0 --config configs/phase2/summary.yaml
	$(PY) experiments/phase1_report.py --seed 0 --config configs/phase2/report.yaml

# Phase 3: information limits, about half a minute with three workers.
phase3:
	$(PY) experiments/phase3_limits.py --seed 2026122501 --config configs/phase3/plan.yaml
	$(PY) experiments/phase1_report.py --seed 0 --config configs/phase3/report.yaml

# Phase 4: solver gate (known answers only, about half an hour with three workers), cost projection, report.
# The lock (experiments/phase4_lock.py) is made once, by hand, and is not part of this target.
phase4:
	$(PY) experiments/phase4_gate.py --seed 2026122801 --config configs/phase4/solver.yaml
	$(PY) experiments/phase4_cost.py --seed 0 --config configs/phase5/plan.yaml
	$(PY) experiments/phase1_report.py --seed 0 --config configs/phase4/report.yaml

# Phase 5: controls come from GitHub Actions and the notes are run once, by hand; this rebuilds the description and report.
phase5-report:
	$(PY) experiments/phase5_describe.py --seed 0 --config configs/phase5/describe.yaml
	$(PY) experiments/phase1_report.py --seed 0 --config configs/phase5/report.yaml

phase6-report:
	$(PY) experiments/phase1_report.py --seed 0 --config configs/phase6/report.yaml

phase7:
	$(PY) experiments/target_phase7_audit.py --seed 0 --config configs/phase7/audit.yaml
	$(PY) experiments/phase1_report.py --seed 0 --config configs/phase7/report.yaml

# Phase 8: the error-rate check (about an hour of computing) is run once, by hand; this rebuilds the checks and report.
phase8:
	$(PY) experiments/phase8_checks.py --seed 0 --config configs/phase8/checks.yaml
	$(PY) experiments/phase8_summary.py --seed 0 --config configs/phase8/summary.yaml
	$(PY) experiments/phase1_report.py --seed 0 --config configs/phase8/report.yaml

# Phase 9: the classification and the two final reports. The summary is built first so that its length can be checked.
phase9:
	$(PY) experiments/phase1_report.py --seed 0 --config configs/phase9/summary_report.yaml
	$(PY) experiments/phase9_assess.py --seed 0 --config configs/phase9/assess.yaml
	$(PY) experiments/phase1_report.py --seed 0 --config configs/phase9/report.yaml
