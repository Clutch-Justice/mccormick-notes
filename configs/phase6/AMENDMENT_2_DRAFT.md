# Amendment 2 (DRAFT): the exploratory test of abbreviated English

**Status: draft of 2026-12-23. Not approved, not locked.** Nothing here has been run on the notes, and the code refuses to run until the principal investigator approves it. Drafted by an AI model (Claude), which also wrote the code.

This fills in section 7 of [PREREGISTRATION.md](../../PREREGISTRATION.md). Settings: [plan.yaml](plan.yaml). If this text and that file disagree, the file wins.

## FBI first

- **No words, not even privately.** The code uses English words once, to build a table of how likely each written form is. The table keeps numbers only. The test never works out which word a group might stand for, and does not record which groups fit.
- **Any detection is held back.** If even one of the 104 readings passes, nothing about the run is written to a public file. Work stops, the principal investigator is told, and she decides what happens next.
- **Listing candidate words stays not authorized.**
- The run on the notes happens once, only on the principal investigator's Mac, and only on her word.

## The question

Do the notes' groups look more like abbreviated English words than shuffles of the same letters do? The word EXPLORATORY goes with every mention of the answer.

## How it works

- **Groups** are unbroken stretches of letters between visible gaps, marks and digits. Each frozen transcription keeps its own gaps. The sampled readings use the reconciled variant's gaps.
- **The measure** is the one already fixed: the probability of each group under a table of abbreviated English words, using single-word frequencies and the Phase 2 rules, with a letter model for groups no word fits. A long group may be several words run together. Groups are compared only with other strings of the same length.
- **Three strengths,** each a counted trial: light, skeleton and strong, as in Phase 2.
- **Shuffles:** each reading is compared with 13,000 shuffles of itself for each control, with the groups' places and lengths held.

| Control | What it keeps |
|---|---|
| C2 | The letters on each page |
| C3 | The letters and every adjacent pair |
| C3r (**new**) | As C3, and every group that repeats in the text still repeats in the same places |

A reading passes only if it beats all three at p < 0.001, corrected for 12 trials.

## Why a third control is added

The locked plan names C2 and C3. On development texts, those two alone gave too many false alarms on structured text that was not English: repeated groups count over and over, so one lucky match is multiplied. C3r repeats groups the way the text does, which removes that advantage. Adding it can only make the test harder to pass.

Development figures, from [development.json](../../results/phase6/development.json), with 500 shuffles per text and 95% intervals. These are not the gate, which uses other files.

| Strength | Known answers that beat every shuffle, all three controls | Same, gaps ignored | False alarms at p ≤ 0.05, C3 alone: random / similar-frequency exchange | False alarms, all three controls: random / similar-frequency |
|---|---|---|---|---|
| Light | 82 of 82 (96% to 100%) | 39 of 41 (83% to 99%) | 8 of 82 (4% to 18%) / 9 of 82 (5% to 20%) | 0 of 82 (0% to 4%) / 4 of 82 (1% to 12%) |
| Vowels dropped | 82 of 82 (96% to 100%) | 39 of 41 (83% to 99%) | 10 of 82 (6% to 21%) / 7 of 82 (4% to 17%) | 0 of 82 (0% to 4%) / 2 of 82 (0% to 9%) |
| Heavily shortened | 82 of 82 (96% to 100%) | 36 of 41 (74% to 96%) | 14 of 82 (10% to 27%) / 10 of 82 (6% to 21%) | 0 of 82 (0% to 4%) / 3 of 82 (1% to 10%) |

Each development file gave one running text and one list, so the intervals for 82 texts are somewhat too narrow. The gate also reports intervals that count each file once.

## The gate

Each strength must pass both parts, on held-out files the word table has never seen. Otherwise it is recorded as UNTESTABLE AT THIS LENGTH and not run.

1. **Power:** at least half of the known answers must pass. They are abbreviated English with reading errors in 5% of letters, half running text and half lists that repeat as much as the notes do.
2. **False alarms:** the same texts with their letters exchanged, so the structure stays and the English is gone, may reach p ≤ 0.05 in at most 10% of cases. This part is new. There are two kinds of exchange, random and among letters of similar frequency, and both must pass.

Also reported but not judged: power when words are written without regard to the notes' visible gaps.

## What the outcomes would mean

| Outcome | When | What it does not mean |
|---|---|---|
| NOT DETECTED | No reading passes | It does not rule out shorthand. Personal forms, unusual spelling, names and other rules would be missed. |
| Held back | At least one reading passes | It is not a reading and not "supported". Any writing with English-like word patterns could pass, including plain or misspelled English or habitual strings, and the test cannot say which rule was used. |
| UNTESTABLE | The gate failed | It says nothing about the notes. |

Also reported if nothing is held back: p-values, power, the share of groups that fit at least one word next to the same share for shuffles, and how many bits of ambiguity are left per group.

## Limits of the design

- The words come from printed English of the nineteen-sixties.
- The known answers follow the same rules the table is built on, so power is best-case. A personal system would be harder to detect.
- Phase 2 verdicts are not re-judged.
- The three weights in the model were set by judgment before the development check and not tuned.

## Size

- **Gate:** about 3 to 4 CPU-hours, as 6 jobs on GitHub Actions, probably 15 to 30 minutes. Cap: 12.
- **Notes:** about 15 minutes on the Mac with 3 workers.

## How it would be locked

The Phase 5 lock covers PREREGISTRATION.md, and its tool refuses any change now that the notes have been run. That protection stays as it is. If approved, this file is renamed `AMENDMENT_2.md` and gets its own lock (`configs/phase6/LOCK.json`), which also covers every file under the Phase 5 lock. The locked plan expected the amendment to be written into PREREGISTRATION.md, so this is a departure in where it is filed, not in what is allowed.

## Order of events

1. The principal investigator approves or changes this draft.
2. It is locked and committed. The gate runs on GitHub, and a sample is compared with the Mac.
3. The gate is reported. Work stops.
4. Strengths that passed are run on the notes once, only on her word.

After the notes are run, nothing may change how this test is judged.
