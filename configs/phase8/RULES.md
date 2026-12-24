# Phase 8 review rules, 2026-12-24

Written and committed before any reviewer started.

**Reviewers.** Three AI agents, at the principal investigator's direction ("Use AI reviewers"). A qualified human reviewer was preferred by the protocol and was not used. The reviewers did not see the conversation in which the work was done. They are the same kind of AI model as the author of the work, so they may share its blind spots. Every report from here on says so.

**What each reviews.**
- R1: statistics and design. Null models, multiple-testing correction, power gates, decision rule, both amendments, and whether the conclusions follow.
- R2: code and data. Whether the code does what the documents say, leaks between training and test text, seeding, and numbers recomputed independently from the stored results.
- R3: claims and conduct. Every report, register and ledger against the result files and the project's own rules on privacy, wording and disclosure.

**Conditions.**
- Each works in its own clean clone, without `private/`. None may run a `target_*` script, score or try to read the notes, or suggest what they say.
- Each is asked to find errors, not to confirm the work, and is not told what the author thinks of it.
- Each finding has a severity: CRITICAL (a published conclusion is wrong or unsupported), MAJOR (a conclusion needs a changed statement or a missing caveat), MINOR.

**Handling.**
- Every finding is logged in `registers/review_findings.csv`, including those rejected, with the author's response and reason. The author checks each finding against the files before accepting or rejecting it.
- A finding cannot change how a finished test of the notes is judged. Errors in reports are corrected openly. If a finding shows a finished test was invalid, the report says so and the principal investigator decides what follows.

**Clean-checkout re-run.** From a fresh clone with new seeds. Steps that use only made-up texts may run without further approval if they fit on this Mac with at most three workers; larger ones go to GitHub after the principal investigator has seen their size. Repeating the tests on the notes under new seeds waits for the principal investigator's word. Such a repeat checks stability only: the original verdicts stand, a disagreement is reported, and the hold-back rule for sensitive output applies unchanged.
