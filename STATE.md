# STATE

**Current phase:** Phase 1 complete. Phase 2 not started; waiting for the principal investigator.
**Last updated:** 2026-12-22

## Done
- Protocol written (CLAUDE.md v1, Dec 10) and updated with Project Zodiac lessons (v2, Dec 22).
- Phase 0 (Dec 22): environment, vendored Project Zodiac code with hashes, wide-alphabet adaptation, CI guard, two GitHub Actions workflows, tests. Report: `reports/phase0_setup.md`; numbers: `reports/claims_ledger.csv`.
- Mac-versus-runner check (CLAUDE.md section 1A) done Dec 22: identical results (`results/phase0/selftest_parity.json`). The separate `tests` workflow has not been run on GitHub.
- The notes were not read or analyzed in Phase 0.

- Phase 1 (Dec 22): both pages transcribed, two published transcriptions imported, disagreements logged, four variants frozen (`transcriptions/FROZEN.json`). Report: `reports/phase1_evidence.md`.
- The two files first placed in `sources/` both showed page 2. Page 1 was downloaded from the FBI image repository on Dec 22 with the principal investigator's approval.

## Sources
- Origins and hashes are in `sources/SOURCES.md`. By the principal investigator's decision, no URL is recorded for the page 2 files; do not ask again.
- The images stay git-ignored because their public-domain status is not certain.

## Recommended before Phase 5
- A human check of the disputed characters (`configs/phase1/adjudication.yaml`) against the images. The reading and the judgments were made by an AI model.

## Carry forward
- Solver: Project Zodiac's search settings do not carry over to a letters+digits+punctuation alphabet. On short synthetic text the search often misses the truth. It must be strengthened before the solver gate (one option: add moves that swap two symbols).
- Model memory grows steeply with alphabet size; `fit_lm` refuses models that would not fit on the 8 GB Mac.
- Line breaks: decoys keep the notes' line lengths, but the language model still reads across line breaks, as in Zodiac. Decide in Phase 4 whether lines are scored separately.
- Power intervals: Zodiac counts a cluster of overlapping passages as a success if any passage in it succeeds, which leans toward higher power. Decide the rule in Phase 4.
- Alphabet: `configs/phase0/alphabet.yaml` is provisional. Phase 1 found no letter written in two distinct case forms, so capitals are enough. Freeze the final character set in Phase 4.
- Decoys still to build in Phase 2: the bigram-preserving null (C3) and abbreviated English (C4).
- Pilots must be timed at full load; the Phase 0 pilot underestimated the cost.
- Ledger: added the `counts_toward_denominator` column. Control runs never count toward the correction for multiple trials.

## Next
- Phase 2: is there a system? Compare the frozen variants with matched controls C1 to C5.
