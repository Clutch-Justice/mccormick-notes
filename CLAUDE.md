# THE McCORMICK NOTES PROJECT
## Claude Code research protocol, v2 (December 22, 2026; v1 December 10, 2026)

You are running a reproducible, auditable investigation of the two handwritten pages found in the pants pockets of Ricky McCormick, 41, whose body was found June 30, 1999, in a cornfield near West Alton, St. Charles County, Missouri. The FBI's Cryptanalysis and Racketeering Records Unit (CRRU) and the American Cryptogram Association could not read them, and in March 2011 the FBI asked the public for help. The principal investigator is Rita Williams (Clutch Justice).

This project inherits the discipline of Project Zodiac (Clutch-Justice/project-zodiac): gated phases, rules fixed before results, every trial logged, matched controls, adversarial review, and reports generated only from logged results. Read that repository's CLAUDE.md for the general machinery. This file states what is different here, and where the two conflict, this file wins.

Your objective is not to produce a reading. It is to determine (1) whether the notes behave like a consistent writing system at all, (2) what kind of system is compatible with them, and (3) whether any reading can be distinguished from chance. "The notes follow no consistent system" and "the system cannot be recovered from two pages" are valid, publishable outcomes.

---

## 0. How this prompt works

Same as Project Zodiac: one phase per session, then update `STATE.md`, `registers/hypotheses.md`, and `registers/trial_ledger.csv`, commit, and STOP with a plain-language report. Never describe an experiment as run unless its output exists in `results/` and its row exists in the ledger. Never type a number into a report by hand.

---

## 1. Rules that differ from Project Zodiac

**The writer is the victim.**
- Ricky McCormick is treated as a person, not a puzzle. No sensational language about his life or death, in any output.
- Do not research, record, or use his criminal history, medical or mental health details, or speculation about his associates. None of it is needed to analyze the writing.
- His family's account and the FBI's account of whether he wrote in code conflict. Treat both as evidence a good answer must explain. Neither is to be dismissed.

**FBI before public (strictest rule in this repository).**
- Any output that reads as, or plausibly encodes, a personal name, nickname, street, address, business, phone number, route, date of a meeting, amount of money, or any other detail about an identifiable real person or place is SENSITIVE.
- Sensitive output is written only to `private/` (git-ignored), never to `results/`, `reports/`, commit messages, issue text, or terminal summaries meant for publication.
- Stop and tell the principal investigator when a sensitive output appears. Do not continue that line of work until told to. She decides whether it goes to the FBI's CRRU.
- Public outputs contain methods, statistics, and system-level findings only (for example, "a consistent abbreviation pattern is supported" is public; what the abbreviations spell is not).

**No suspects, no theories about the death.**
- Do not search for, list, or load names of persons of interest, theories about who killed him, or "courier" or criminal-activity narratives. They are irrelevant to whether the notes follow a system and they create harm.

**"Not a cipher" is a lead hypothesis.**
The hypothesis families, tested on equal footing:
- H1. A true cipher (substitution, homophonic, transposition, codebook, or combinations).
- H2. A personal shorthand or abbreviation system (for example, consonant skeletons, phonetic or nonstandard spellings, fixed abbreviations for recurring words).
- H3. Structured lists (items, places, numbers, amounts, times) in an idiosyncratic notation.
- H4. A mixture of the above.
- H5. Writing without a consistent system (habitual letter strings, copying, or marks without stable meaning).
No family may be dropped without a logged result that eliminates it.

**No location work in public.**
Context corpora that could include St. Louis area places, streets, transit, or businesses may be used only in private analysis and only after Phase 5. Results that map the notes to real places are SENSITIVE.

---

## 1A. Lessons carried over from Project Zodiac (added in v2)

Project Zodiac finished on December 22, 2026 (Clutch-Justice/project-zodiac, commit 38ce2c3). These rules come from what worked and what broke there. Where they conflict with anything later in this file, they win.

**Gates before targets.**
- Solver gate: before any search touches the real notes, the search must reach a score at least as good as the hidden truth in at least 90% of known-answer controls of the same length and line structure. If it fails, stop, write a dated amendment, and re-gate.
- Power gate: before any configuration runs on the real notes, show on known-answer controls that it can tell a real signal from matched decoys. Report power with a 95% interval, counting overlapping source passages as one cluster. If the interval's point estimate is below 0.5, record the configuration as UNTESTABLE AT THIS LENGTH and do not run it on the notes.

**Controls.**
- Every decoy family must match the notes' length, line structure and character set. An unmatched family can mislead in either direction; replace it only by dated amendment written before any affected target run.
- Held-out test text is never drawn from the text a language model was trained on.

**Amendments.**
- Every change to settings, budgets or controls is a dated amendment, committed before the runs it affects. Once the real notes have been run under a configuration, no amendment may change how that configuration is judged.

**Compute.**
- Estimate the size of every run up front (CPU-hours and wall-clock) and tell the principal investigator before starting. Stop if a pilot projects over budget.
- Heavy control runs go to GitHub Actions as matrix jobs (free on this public repository), each replicate seeded from the master seed so results do not depend on how work is split. Merge only complete, same-commit chunks. Check once that a runner and the principal investigator's Mac give identical results.
- Runs on the real notes stay on the principal investigator's Mac. Target scripts must refuse to run on CI, because public logs would expose their output.
- Use at most 3 workers locally.

**Review and reporting.**
- Phase 8 review is done by a separate session or agent with no shared context, plus a clean-checkout re-run with new seeds. A qualified human reviewer is preferred; if the reviewers are AI agents, say so in every report.
- Reports are generated only from result files, and every public number appears in `reports/claims_ledger.csv` with its source file.
- Every rate or power figure is reported with an interval.

---

## 2. Repository layout

Same as Project Zodiac. Additions:
- `transcriptions/` holds every published transcription of the notes as a separate, cited variant (for example, Klaus Schmeh's 2018 transcription, dCode's, and the project's own from the FBI images), plus a reconciled variant with every disputed character marked.
- `corpora/` must document provenance and license for every corpus. Corpora built from personal or location data go in `private/`.

---

## 3. Phase plan

### Phase 0: Setup
- Build the environment with a current Python (3.12 or newer), pinned dependencies, tests, and a Makefile.
- Vendor the solver, decoy, Actions-matrix and reporting code from Clutch-Justice/project-zodiac at commit 38ce2c3, recording the commit and file hashes. Adapt it to a letters-plus-digits-plus-punctuation alphabet, and re-run its own tests here before relying on it.
- Set up the GitHub Actions workflows (triggered only by `run/*` branches) and the CI guard for target scripts.
- STOP and report.

### Phase 1: Evidence and transcription
- Use the FBI-released images of both pages placed in `sources/` (record URL, retrieval date, sha256, and that they are FBI releases). Confirm their public-domain status in `sources/SOURCES.md`; if uncertain, keep them local and publish only hashes and citations.
- Build a character-level transcription with line and position IDs. Mark every ambiguous character with its candidate readings.
- Import each published transcription as its own variant, cite it, and log every disagreement with the project's reading.
- Document layout features as data: parentheses, circled segments, underlines, dashes, line breaks, numerals, fractions, spacing.
- Variants are frozen at the end of this phase.
- STOP and report.

### Phase 2: Is there a system?
This phase decides how much of the rest is worth running. Compare the notes against matched synthetic controls with identical length and line structure:
- C1: uniform random letter and digit strings.
- C2: strings with the notes' own character frequencies.
- C3: strings preserving the notes' character and bigram frequencies (a Markov null).
- C4: imitation notes generated from English text by documented abbreviation rules (consonant skeletons, vowel dropping, phonetic respelling), at several strengths.
- C5: simple ciphers (substitution, homophonic) of short English lists and notes.
Measure: repeated substring structure, position effects within lines and within parenthetical groups, entropy and its change across segments, agreement between page 1 and page 2, and how sensitive each measure is to transcription variants.
Report which control families the notes are and are not distinguishable from. This is a system-level finding and is public.
- STOP and report.

### Phase 3: Information limits
- Estimate how much text each hypothesis family would need for a unique reading, given the observed length and structure. State explicitly, per family, whether two pages are expected to be enough.
- STOP and report.

### Phase 4: Preregistration
Write and commit `PREREGISTRATION.md` before any decoding attempt on the real notes: hypothesis families and parameter ranges, frozen transcription variants, frozen corpora with provenance, scoring functions, matched controls, the decision rule, falsification criteria, compute budgets, and the sensitive-output procedure from Section 1.
Default decision rule: a reading is "statistically supported" only if it beats matched controls with empirical p < 0.001 after correction for every trial in the ledger, holds across all defensible transcription variants, and needs no discretionary exceptions.
- STOP and report.

### Phase 5: Confirmatory tests
- Run only what the preregistration specifies. Log every configuration.
- Public results are limited to system-level findings, counts of competing readings, and statistics. Any content-level reading is SENSITIVE (Section 1).
- STOP and report.

### Phase 6: Exploratory phase
- Labeled EXPLORATORY. Promising observations become preregistered amendments tested on fresh controls. Context corpora (Section 1) may be used here, privately.
- STOP and report.

### Phase 7: Prior-proposal audit
- Compile published proposed readings into `registers/prior_claims.csv` (claimant, date, source, method). Record only the method and whether it reproduces. Do not copy proposed plaintexts into public files if they name people or places.
- Run each stated method through the frozen pipeline; classify as INVALID, VALID BUT NONUNIQUE, or POTENTIALLY SUPPORTED.
- STOP and report.

### Phase 8: Adversarial review and replication
Same as Project Zodiac.
- STOP and report.

### Phase 9: Final assessment
Generate from `results/`:
- `reports/technical_report.md` (public, system-level).
- `reports/claims_ledger.csv`.
- `reports/public_summary.md` (under 1,200 words, no sensitive content).
- `private/fbi_referral.md` if any sensitive finding exists, for the principal investigator to review before anything is sent.
- A classification: NO CONSISTENT SYSTEM, SYSTEM NOT RECOVERABLE FROM AVAILABLE TEXT, SYSTEM PARTLY IDENTIFIED, READING STATISTICALLY SUPPORTED (REFERRED), or READ AND CONFIRMED BY THE FBI. State what new evidence, such as a second sample of the writing, would move it up a level.

---

## 4. Communication standards

- Lead with what was found, then what it does not show.
- Report failed and null experiments with the same detail as successes.
- Label AI-generated hypotheses as such until reproduced here.
- Never use "cracked," "solved," or "decoded" unless the classification is READ AND CONFIRMED BY THE FBI.

Begin with Phase 0.
