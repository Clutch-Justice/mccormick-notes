# STATE

**Current phase:** Phase 3 complete. Phase 4 not started; waiting for the principal investigator.
**Last updated:** 2026-12-22

## Done
- Protocol written (CLAUDE.md v1, Dec 10) and updated with Project Zodiac lessons (v2, Dec 22).
- Phase 0 (Dec 22): environment, vendored Project Zodiac code with hashes, wide-alphabet adaptation, CI guard, two GitHub Actions workflows, tests. Report: `reports/phase0_setup.md`; numbers: `reports/claims_ledger.csv`.
- Mac-versus-runner check (CLAUDE.md section 1A) done Dec 22: identical results (`results/phase0/selftest_parity.json`). The separate `tests` workflow has not been run on GitHub.
- The notes were not read or analyzed in Phase 0.

- Phase 1 (Dec 22): both pages transcribed, two published transcriptions imported, disagreements logged, four variants frozen (`transcriptions/FROZEN.json`). Report: `reports/phase1_evidence.md`.
- The two files first placed in `sources/` both showed page 2. Page 1 was downloaded from the FBI image repository on Dec 22 with the principal investigator's approval.
- Phase 2 (Dec 22): notes compared with matched decoys in all readings. Different from random and shuffled strings and from the one homophonic cipher design tested; most abbreviated-English types and one-to-one ciphers failed the power gate and are UNTESTABLE AT THIS LENGTH (not run on the notes). No hypothesis eliminated. Plan `configs/phase2/plan.yaml` was not amended. Report: `reports/phase2_system.md`.
- Phase 3 (Dec 22): information limits. Two pages are enough in principle for simple letter ciphers, not enough for a codebook or arbitrary personal forms, and leave abbreviated English without one certain reading even when the rule is known. No test of the notes was made. Report: `reports/phase3_limits.md`.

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
- Decoy families C1 to C5 are in `src/mccormick/families.py`, structure measures in `src/mccormick/structure.py`.
- Phase 2 measures cannot separate abbreviated English or one-to-one ciphers from pair-keeping shuffles of the notes. Phase 3 should say how much more text would be needed. Any new measure is a dated amendment tested on fresh controls, and may not re-judge the Phase 2 configurations.
- The Brown corpus is non-commercial and git-ignored; runners download it by hash.
- Pilots must be timed at full load; the Phase 0 pilot underestimated the cost.
- Ledger: added the `counts_toward_denominator` column. Control runs never count toward the correction for multiple trials.

## Next
- Phase 4: preregistration. Replace the Zodiac placeholder text in `PREREGISTRATION.md`. Choose which families are worth a confirmatory test given the Phase 2 power gate and the Phase 3 limits, and say how partial readings are judged when no unique reading is expected.
