# STATE

**Current phase:** Phase 8 finished. Review done (four AI reviewers); re-run of the controls with new seeds done, with three of 43 control decisions not reproduced; the two tests on the notes repeated with new seeds, all six outcomes the same. Waiting for the principal investigator before Phase 9.
**Last updated:** 2026-12-24

## Done
- Protocol written (CLAUDE.md v1, Dec 10) and updated with Project Zodiac lessons (v2, Dec 22).
- Phase 0 (Dec 22): environment, vendored Project Zodiac code with hashes, wide-alphabet adaptation, CI guard, two GitHub Actions workflows, tests. Report: `reports/phase0_setup.md`; numbers: `reports/claims_ledger.csv`.
- Mac-versus-runner check (CLAUDE.md section 1A) done Dec 22: identical results (`results/phase0/selftest_parity.json`). The separate `tests` workflow has not been run on GitHub.
- The notes were not read or analyzed in Phase 0.

- Phase 1 (Dec 22): both pages transcribed, two published transcriptions imported, disagreements logged, four variants frozen (`transcriptions/FROZEN.json`). Report: `reports/phase1_evidence.md`.
- The two files first placed in `sources/` both showed page 2. Page 1 was downloaded from the FBI image repository on Dec 22 with the principal investigator's approval.
- Phase 2 (Dec 22): notes compared with matched decoys in all readings. Different from random and shuffled strings and from the one homophonic cipher design tested; most abbreviated-English types and one-to-one ciphers failed the power gate and are UNTESTABLE AT THIS LENGTH (not run on the notes). No hypothesis eliminated. Plan `configs/phase2/plan.yaml` was not amended. Report: `reports/phase2_system.md`.
- Phase 3 (Dec 22): information limits. Two pages are enough in principle for simple letter ciphers, not enough for a codebook or arbitrary personal forms, and leave abbreviated English without one certain reading even when the rule is known. No test of the notes was made. Report: `reports/phase3_limits.md`.
- Phase 4 (Dec 22): solver strengthened and passed its gate for all three simple letter ciphers on known answers. `PREREGISTRATION.md` locked by `configs/phase5/LOCK.json`. Scope set by the principal investigator: simple letter ciphers confirmatory; abbreviated English exploratory (Phase 6); codebooks and arbitrary personal shorthand untestable, not run. Nothing was run on the notes. Report: `reports/phase4_preregistration.md`.
- Phase 5, first control stage (Dec 22): GitHub and Mac identical on the sample (`results/phase5/parity.json`). For all three cipher kinds, both shuffle families and the running-text abbreviated-English families pass the first-stage power gate; the three abbreviated-English list families fail (`results/phase5/controls/gate_first.json`). Under the locked rule no kind can now be called STATISTICALLY_SUPPORTED; NOT_SUPPORTED, INCONCLUSIVE and a held result are still possible.
- Amendment 1 (Dec 22, approved by the principal investigator): the three list families are replaced by lists matched to the notes' repetition (36% to 41%), seed 2026122903, generated once. If they fail too, the limit stands: no second amendment of this decoy type. Cap 600 CPU-hours for all control runs together. The original failed results stay in `results/phase5/controls/gate_first.json`. Final report must show both sets.
- Replacement lists run once (Dec 22); GitHub and Mac identical on the sample (`results/phase5/parity_lists.json`). One symbol per letter and reordered columns now pass against all eight families. Several symbols per letter fails against two of the three matched list families, so it can reach at most INCONCLUSIVE (or a held result); that limit stands, no further amendment. Results: `results/phase5/controls/gate_lists.json`.
- Second stage and final power gate (Dec 23): GitHub and Mac identical on the sample (`results/phase5/parity_rest.json`). One symbol per letter and reordered columns pass against all eight families on the full decoy sets, so every verdict is open to them. Several symbols per letter passes against both shuffle families and the running-text families but fails against all three matched list families (the third dropped out in this stage), so it can reach at most INCONCLUSIVE (or a held result). Total control compute stayed under the 600 CPU-hour cap. Results: `results/phase5/controls/gate_rest.json`.
- Confirmatory test (Dec 23): run once on the Mac, all readings, on the principal investigator's word. One symbol per letter NOT_SUPPORTED; several symbols per letter and reordered columns INCONCLUSIVE; no reading beat every decoy family; nothing met the hold-back rule. Three counted trials added to the ledger. Text output is in `private/` and has not been opened. The verdicts are final and may not be re-judged. Report: `reports/phase5_confirmatory.md`.
- Phase 6 EXPLORATORY test (Dec 23): run once on the Mac, all readings, on the principal investigator's word. NOT_DETECTED at all three strengths. For light abbreviation the control added by Amendment 2 may have decided this, which the report discloses. Three counted trials added. No words were worked out. The outcome is final and may not be re-judged. Report: `reports/phase6_exploratory.md`.
- Phase 7 (Dec 23): register of published proposals (`registers/prior_claims.csv`, `registers/prior_system_claims.csv`), rules committed before the search. None POTENTIALLY SUPPORTED; one VALID BUT NONUNIQUE; the rest INVALID as methods or NOT ASSESSED. Nothing was run on the notes and no trial was added. Fetched pages, which contain proposed readings, are in `private/phase7/`. The search is incomplete (`configs/phase7/SEARCHES.md`). Report: `reports/phase7_prior_claims.md`.
- Phase 8 (Dec 24): three AI agents with no shared context reviewed the work; a fourth, on a newer AI model, reviewed it again later the same day (findings F37 to F53). No verdict changed; several explanations, one false sentence and two privacy lapses were corrected. Findings and responses: `registers/review_findings.csv`. An error-rate check on made-up ciphers (`P8-ERROR-RATES`, not a counted trial) shows that the Phase 5 result for one symbol per letter depends on transcription accuracy: the plan's criterion is met at 5% misread, the locked rule would say inconclusive at 7.5%, and the result fails somewhere between 10% and 15% (not measured where). Report: `reports/phase8_review.md`.

## Sources
- Origins and hashes are in `sources/SOURCES.md`. By the principal investigator's decision, no URL is recorded for the page 2 files; do not ask again.
- The images stay git-ignored because their public-domain status is not certain.

## Transcription check
- The reading and the judgments in `configs/phase1/adjudication.yaml` were made by an AI model. On 2026-12-23, before the run on the notes, the principal investigator reviewed the adjudication, said it looks right, and authorized the run. No change was made to the frozen transcriptions.

## Carry forward
- Model memory grows steeply with alphabet size; `fit_lm` refuses models that would not fit on the 8 GB Mac.
- Decoy families C1 to C5 are in `src/mccormick/families.py`, structure measures in `src/mccormick/structure.py`.
- Phase 2 measures cannot separate abbreviated English or one-to-one ciphers from pair-keeping shuffles of the notes. Phase 3 should say how much more text would be needed. Any new measure is a dated amendment tested on fresh controls, and may not re-judge the Phase 2 configurations.
- The Brown corpus is non-commercial and git-ignored; runners download it by hash.
- Pilots must be timed at full load; the Phase 0 pilot underestimated the cost.
- Ledger: added the `counts_toward_denominator` column. Control runs never count toward the correction for multiple trials.

- Solver: `src/mccormick/csolver.c` (compiled on first use into `build/`), settings in `configs/phase4/solver.yaml`. Column orders of 16 or more were often missed in development and are outside the test.
- Locked files must not change without a dated amendment and a renewed lock; `prereg.check_lock()` refuses otherwise.
- Never open or print anything in `private/` without the principal investigator's direction.
- Phase 8 re-run of the controls (Dec 24, `P8-RERUN`, not a counted trial): new seeds, fresh GitHub checkouts, made-up texts only; GitHub and Mac identical on the sample (`results/phase8/rerun/parity.json`). Of 43 pass-or-fail decisions, 39 were the same, 1 was a close call and 3 were not reproduced: two Phase 2 power gates (heavily shortened lists passed before and failed now; one-symbol cipher lists the reverse) and the solver gate for reordered columns (passed before, just below 90% now). By the rule fixed beforehand the controls are not called stable. The one-symbol Phase 5 result held: the notes' published highest score is below every new true cipher. No verdict changes. A rehearsal before the run was not recorded and partly showed one of the changed decisions (F39).

- Phase 8 repeat on the notes (Dec 24, rows ending `-R8`, not counted trials): at the principal investigator's word, both finished tests were run once more on her Mac with new seeds, under a rule committed first (`configs/phase8/repeat.yaml`). All six outcomes were the same word as the first time (`results/phase8/repeat.json`); nothing was held back and no word was worked out. Only the random numbers used on the notes were new; the control scores were the first run's. The rule's commit had not been pushed when the run started.
## Next (only on the principal investigator's word)
1. Phase 8 is finished; nothing more is to be run for it.
2. Decide the open review findings (F27, F34, F36, F53) and whether to remove old text from the public history (F03).
3. Phase 9: final assessment.
4. Any further counted test on the notes needs a new dated amendment and more decoys than the present ones.
5. Listing candidate words is not authorized; it needs the principal investigator's written go-ahead.
