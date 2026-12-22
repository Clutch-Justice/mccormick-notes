# STATE

**Current phase:** Phase 0 complete. Phase 1 not started; waiting for the principal investigator.
**Last updated:** 2026-12-22

## Done
- Protocol written (CLAUDE.md v1, Dec 10) and updated with Project Zodiac lessons (v2, Dec 22).
- Phase 0 (Dec 22): environment, vendored Project Zodiac code with hashes, wide-alphabet adaptation, CI guard, two GitHub Actions workflows, tests. Report: `reports/phase0_setup.md`; numbers: `reports/claims_ledger.csv`.
- The notes were not read or analyzed in Phase 0.

## Still open from Phase 0
- The workflows have not run on GitHub: nothing has been pushed. The Mac-versus-runner check (CLAUDE.md section 1A) is built but not done. To do it: push `main` and `run/phase0-selftest`, then `make phase0-parity`.

## Waiting on
- Origin (URL and retrieval date) of the two image files placed in `sources/` on Dec 22. They are git-ignored until Phase 1 confirms they are FBI releases and in the public domain.

## Carry forward
- Solver: Project Zodiac's search settings do not carry over to a letters+digits+punctuation alphabet. On short synthetic text the search often misses the truth. It must be strengthened before the solver gate (one option: add moves that swap two symbols).
- Model memory grows steeply with alphabet size; `fit_lm` refuses models that would not fit on the 8 GB Mac.
- Line breaks: decoys keep the notes' line lengths, but the language model still reads across line breaks, as in Zodiac. Decide in Phase 4 whether lines are scored separately.
- Power intervals: Zodiac counts a cluster of overlapping passages as a success if any passage in it succeeds, which leans toward higher power. Decide the rule in Phase 4.
- Alphabet: `configs/phase0/alphabet.yaml` is provisional and folds upper and lower case. Phase 1 must record case.
- Decoys still to build in Phase 2: the bigram-preserving null (C3) and abbreviated English (C4).
- Pilots must be timed at full load; the Phase 0 pilot underestimated the cost.
- Ledger: added the `counts_toward_denominator` column. Control runs never count toward the correction for multiple trials.

## Next
- Phase 1: evidence and transcription.
