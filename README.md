# The McCormick Notes Project

**Open, reproducible research on the two handwritten pages found with Ricky McCormick, who was found dead in St. Charles County, Missouri, on June 30, 1999.**

A [Clutch Justice](https://clutchjustice.com) research project led by Rita Williams, built on the methods of [Project Zodiac](https://github.com/Clutch-Justice/project-zodiac).

## Why

In March 2011 the FBI's Cryptanalysis and Racketeering Records Unit asked the public for help reading these notes. They remain unread, and the cause of Ricky McCormick's death was ruled undetermined. This project answers that request in the open, with rules fixed before results.

## What this project tests

1. Whether the notes behave like a consistent writing system at all.
2. What kind of system is compatible with them: a cipher, a personal shorthand, structured lists, a mix, or no consistent system.
3. Whether any reading can be distinguished from chance.

"No consistent system" and "not recoverable from two pages" are valid outcomes.

## What this project will not do

- Publish any reading that names, locates, or describes a real person or place. Those go privately to the FBI first. See [SENSITIVE_FINDINGS.md](SENSITIVE_FINDINGS.md).
- Name suspects or speculate about how Ricky died.
- Treat Ricky McCormick as anything other than a person.

## Status

All nine phases are finished. Classification: **SYSTEM NOT RECOVERABLE FROM AVAILABLE TEXT**. This label does not claim that a consistent system exists; see the [public summary](reports/public_summary.md) and the [technical report](reports/technical_report.md). Details are in [STATE.md](STATE.md).

## How the work runs

The protocol is in [CLAUDE.md](CLAUDE.md). Work runs in gated phases, scoring rules are committed in [PREREGISTRATION.md](PREREGISTRATION.md) before any decoding attempt, every configuration is logged in `registers/trial_ledger.csv`, and failed experiments are published alongside successes.

## Use of AI

An AI model (Claude) wrote the plans, code, transcription judgments and reports, under the direction of the principal investigator, who made the decisions at each gate. The Phase 8 review was done by four AI agents, not by people. No qualified human expert has reviewed this work yet. If you are one, please do.

## Get involved

Read [CONTRIBUTING.md](CONTRIBUTING.md) first. Especially useful: statistics, forensic linguistics, research on nonstandard and invented writing systems, classical cryptography, and careful transcription. If you have ever seen writing like Ricky's anywhere else, send it to the FBI (address in SENSITIVE_FINDINGS.md), not to this repository.

## License

Code: MIT ([LICENSE](LICENSE)). Writing and data tables: CC BY 4.0 ([LICENSE-DOCS.md](LICENSE-DOCS.md)). Source images keep their own terms; see `sources/SOURCES.md`.
