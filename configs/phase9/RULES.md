# Phase 9 rules: how the final classification is chosen, 2026-12-24

Written and committed before the assessment script was run. Every result it reads was already known when this was written, so this rule is not blind. It is fixed here so that the label follows from the result files by stated steps and not from the wording of a report.

The protocol (CLAUDE.md, Phase 9) allows five labels. `experiments/phase9_assess.py` takes the first that applies, in this order:

1. **READ AND CONFIRMED BY THE FBI.** Only if the principal investigator has recorded a confirmation from the FBI in `registers/fbi_confirmation.md`.
2. **READING STATISTICALLY SUPPORTED (REFERRED).** Only if a confirmatory test of the notes ended as statistically supported. Such a result is held back, so its public result file does not exist.
3. **SYSTEM PARTLY IDENTIFIED.** Only if a preregistered or amended test of the notes gave a positive result for one kind of system, and the Phase 8 repeat gave the same outcome. Showing what the notes are not does not count.
4. **NO CONSISTENT SYSTEM.** Only if the notes could not be told apart from structureless strings: random characters, their own characters shuffled, and shuffles that keep neighboring pairs, in every reading, with a test that passed its power gate for those three.
5. **SYSTEM NOT RECOVERABLE FROM AVAILABLE TEXT.** Otherwise.

What the last label does and does not say:

- It is the label that claims least. It does not say that a consistent system exists. The tests here cannot tell a writing system from habitual strings without stable meaning, so "no consistent system" remains possible under it.
- The report must say so next to the label, and must list which hypothesis families were tested, which were untestable and which were not tested.

Other fixed points:

- Reports are generated from result files. Every number is in `reports/claims_ledger.csv`.
- `private/fbi_referral.md` is written only if this project produced a sensitive finding: a held result, or any output that reads as or plausibly encodes a detail about a real person or place. Other people's published proposals collected in Phase 7 are not findings of this project.
- The public summary stays under the protocol's word limit and contains no reading, name or place.
- Nothing is run on the notes in this phase.
