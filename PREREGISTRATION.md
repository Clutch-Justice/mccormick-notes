# PREREGISTRATION

Fixes what may be run on the notes in Phases 5 and 6, and how it will be judged, before any decoding attempt. The exact settings are in [configs/phase5/plan.yaml](configs/phase5/plan.yaml) and [configs/phase4/solver.yaml](configs/phase4/solver.yaml). If this text and those files disagree, the files win.

**Locked at commit:** the commit that adds `configs/phase5/LOCK.json`, which lists the sha256 of every file this plan depends on.
**Scope decided by:** Rita Williams, principal investigator, 2026-12-22.
**Drafted by:** an AI model (Claude), which also wrote the code.

## 1. FBI first

This comes before every other rule here.

The notes were written by Ricky McCormick, whose death is an open case. A test can produce text with real words in it whether or not the text is right. Abbreviated English is the clearest risk: many short groups will fit some English word by chance, and some of those words could be names or places.

- **Every reading is private, right or wrong.** Any text produced from the notes, whole or partial, including single words, keys, and lists of groups that match words, is written only to `private/`. It never goes into `results/`, `reports/`, the ledger, commit messages, issues or chat.
- **Only numbers become public.** Code passes public results through a filter that lets through numbers, true/false values and fixed verdict words, and refuses all other text (`src/mccormick/prereg.py`).
- **A supported result is held back entirely.** The code and the transcriptions are public, so announcing "supported" would tell anyone how to produce the reading. The same goes for a near miss. If any test reaches STATISTICALLY SUPPORTED, or if in even one reading a test beats both shuffle families and scores like a true cipher, nothing about the run is written to a public file, not even that it happened. Work stops and the principal investigator is told. She decides whether it goes to the FBI's Cryptanalysis and Racketeering Records Unit, and when anything may be published.
- **Any sensitive output stops that line of work** until the principal investigator says otherwise. Sensitive means what CLAUDE.md section 1 and `SENSITIVE_FINDINGS.md` say it means.
- **No one browses private output for meaning.** That includes AI sessions. Private files are opened only at the principal investigator's direction.
- **Runs on the notes happen only on the principal investigator's Mac.** The scripts refuse to run on GitHub.
- **A partial reading is never evidence.** Real words appearing in an output do not count for any hypothesis, in any phase.

What this cannot prevent: anyone can already apply their own methods to the published images.

## 2. What will be tested

| System | Status | Why |
|---|---|---|
| One symbol per letter | **Confirmatory** | Phase 3: enough text in principle |
| Several symbols per letter | **Confirmatory** | Phase 3: enough text in principle |
| One symbol per letter, plus reordered columns (2 to 12) | **Confirmatory** | Phase 3: enough text in principle |
| Abbreviated English | **Exploratory**, Phase 6 | Phase 3: cannot give one certain reading |
| Codebook | **Untestable, not run** | Phase 3: two pages are far too short |
| Arbitrary personal shorthand | **Untestable, not run** | Phase 3: two pages are far too short |
| Letters in an arbitrary order | **Untestable, not run** | Phase 3: no length is enough |

The code refuses any test that is not in this table, and refuses to run a test under the wrong label.

Lists (H3) are covered only where a simple cipher or abbreviation hides a list. Mixtures (H4) are not tested separately. The absence of any system (H5) is not tested directly, and no outcome here proves it. "Untestable" does not mean "ruled out".

## 3. Frozen inputs

- **Transcriptions:** the four frozen variants and the 100 sampled readings from Phase 2. A verdict must hold in all 104.
- **Characters:** capitals A to Z and digits. In the one-to-one tests digits stay as they are and break the text. In the several-symbols test digits count as symbols.
- **Gaps and marks:** visible gaps are ignored, as in Phase 2. Marks and line ends break the text. In the reordered-columns test, each page is one stream.
- **Corpus:** Brown (`corpora/PROVENANCE_brown.md`), split by file into four groups with no overlap: language model, decoys, solver development, known answers.

No corpus of places, names or personal data is used.

## 4. Gates before the notes are touched

1. **Solver gate.** On known-answer ciphers with the notes' layout, half of them with reading errors, the search must score at least as well as the hidden truth in at least 90% of cases, separately for running text and for lists. A kind that fails is not run on the notes.
2. **Power gate.** Known answers with reading errors in 5% of characters must beat a decoy family, at the same strict level used for the notes, at least half the time. Below that, the pair is UNTESTABLE AT THIS LENGTH.
   - If either shuffle family (C2 or C3) fails for a cipher kind, that kind is not run on the notes.
   - If only an abbreviated-English family fails, the kind is run, but the best it can reach is INCONCLUSIVE.

Control runs go to GitHub Actions. A pilot and a size estimate come first.

## 5. Decoys

Eight families, solved exactly as the notes are: the notes' characters shuffled (C2), shuffled while keeping every adjacent pair (C3), and abbreviated English that is not enciphered, at three strengths, as running text and as lists (C4). Uniform random strings (C1) are left out because C2 and C3 are stricter.

## 6. Decision rule

The measure is the best score the search finds, per letter, under a model of English letter sequences.

- **STATISTICALLY SUPPORTED:** in every reading, the notes beat all eight families at p < 0.001 after correction for every trial in the ledger, and the score is ordinary for a true cipher. No discretionary exceptions. Held back under section 1.
- **NOT SUPPORTED:** in every reading, the notes score lower than 99% of true ciphers with reading errors, for running text and for lists. This counts against a simple cipher of this kind hiding ordinary English. It does not cover other languages, heavily misspelled or abbreviated English under a cipher, wider column orders, or ciphers of other designs.
- **INCONCLUSIVE:** anything else.

The correction covers 12 trials: 6 from Phase 2, 3 confirmatory, and at most 3 exploratory. If the ledger ever holds more, the larger number is used.

H1 as a whole is not eliminated even if all three kinds are NOT SUPPORTED, because codebooks and other ciphers remain untested.

## 7. The exploratory test

Abbreviated English is measured in Phase 6, after the confirmatory test, and every mention of it carries the word EXPLORATORY.

- It asks one question: do the notes' groups fit abbreviated English words better than shuffles of the notes do?
- It must pass the same power gate on fresh controls. If it fails, it is recorded as untestable and not run. Phase 2 found most abbreviated-English types untestable with other measures, so this may happen. Phase 2's verdicts are not re-judged.
- It reports a p-value, power, the ambiguity left over, and the share of groups that fit at least one word. It does not report which groups or which words.
- No result can be called a reading, or be called supported.
- Listing candidate words is **not authorized** by this document. It would need the principal investigator's written go-ahead as a dated amendment, and the output would be private.

## 8. Budget and changes

- Control runs: at most 800 CPU-hours on GitHub Actions. Runs on the notes: at most 2 hours on the Mac with 3 workers.
- Recommended before Phase 5: a person checks the disputed characters (`configs/phase1/adjudication.yaml`) against the images. A changed transcription is a dated amendment and must come before the notes are run.
- Any change is a dated amendment below, committed before the runs it affects, with the lock renewed. Once a test has been run on the notes, nothing may change how it is judged.

## Amendments

### Amendment 1, 2026-12-22: list decoys matched to the notes' repetition

Approved by the principal investigator before any new list was generated. The notes have not been run. Settings: `amendment_1` in `configs/phase5/plan.yaml`.

**What happened.** In the first control stage, true ciphers with reading errors almost never beat the three abbreviated-English list families, so all three failed the power gate for every cipher kind. Under the rules above, no kind could then be called STATISTICALLY SUPPORTED.

**Why the decoys are being replaced.** Decoys must match the notes, and these did not. The old lists drew on only 15 to 80 different words, so they repeated themselves far more than the notes do. Repetitive text gives the solver few constraints, and it can find English-looking text in almost anything. The old lists also often used too few different letters: the Phase 2 rule on that was left out of the Phase 5 code by mistake. Both faults were in the drafting, by an AI model, and should have been caught before the lock.

**What changes.**
- **Target, fixed before any new list was generated:** the share of three-character strings that repeat an earlier one must be from 36% to 41%. This is the range measured on the notes across all readings in Phase 2. There is no tolerance outside it: a list that misses is discarded and drawn again before it is ever solved.
- **Still abbreviated-English lists.** The abbreviation rules, three strengths, layout, source files and the way word use falls off with rank are unchanged. To make the target reachable, the number of word entries in a list is drawn from a wider range, 15 to 600, evenly on a logarithmic scale. As before, a common word can be entered more than once.
- **Different letters:** within 3 of the reading's own count, the existing Phase 2 rule.
- **Generated once,** from seed 2026122903. No regenerating and no retuning after the results are seen.
- **The new families replace the old ones** in the power gate and the decision rule: `C4m_light_list`, `C4m_skeleton_list`, `C4m_strong_list`. There are still eight families. The other five keep their first-stage results and are not re-run.

**What does not change.** The solver, the known answers, the thresholds, the verdicts, the hold-back rule and everything about how the notes are judged.

**No second attempt.** If the new lists also fail the power gate, the limit stands and is reported. There will be no further amendment of this decoy type.

**On the record.** The failed first-stage results stay public in `results/phase5/controls/gate_first.json` and `scores_first.json`, and both sets of results go in the report.

**Compute.** The cap is 600 CPU-hours for all control runs, counting those already done. This replaces the 800 in section 8.
