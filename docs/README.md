# Documentation

**Question:** which document answers my question? **Reader:** anyone past the repository
[`README.md`](../README.md). Each document opens with the one question it answers and its reader.
"Feeds" names the part of the dissertation it is source material for, by the qualification's
section ([`DISSERTATION_CONTEXT.md`](DISSERTATION_CONTEXT.md)).

## Using the platform

| Document | Answers | Feeds |
|---|---|---|
| [`WALKTHROUGH.md`](WALKTHROUGH.md) | What does the platform do, step by step, when a source changes, and which test proves each step? | The GDP case study (§5.3) |
| [`API.md`](API.md) | Which endpoint answers which question, on which plane? | Discovery (§4.8) |
| [`OBSERVABILITY.md`](OBSERVABILITY.md) | How do I watch it work: its speed, its lineage, its governed numbers? | The event-to-product latency (§4.10) |
| [`DEPLOYMENT.md`](DEPLOYMENT.md) | How do I run, configure and reset the stack, and fix it when it misbehaves? | — |

## Understanding the design

| Document | Answers | Feeds |
|---|---|---|
| [`ARCHITECTURE.md`](ARCHITECTURE.md) | How is the platform built, and why that way? | The proposed architecture (Ch. 4) |
| [`METADATA_STANDARDS.md`](METADATA_STANDARDS.md) | How does the metadata map onto established standards, and where does it deliberately not? | Standards and the metadata model (§2.5, §4.4) |
| [`PROFILE.md`](PROFILE.md) | What must a published version state about its completeness, validity and usage restrictions, and how is that checked? | Contribution 2 (§1.3, §2.5) |
| [`schemas/`](schemas/) | Which JSON Schemas does a record, a payload or an event follow, at which version? | Validation (§4.4.4) |
| [`SPEC.md`](SPEC.md) | What exactly must a record, a payload or an event be to be valid, and which schema changes break which reader? | Validation (§4.4.4); the metadata model (§4.4) with #28 |
| [`adr/`](adr/) | Which decision was taken, against which alternatives, and what fails if it is broken? | The decisions each chapter cites |

## The dissertation

| Document | Answers | Feeds |
|---|---|---|
| [`DISSERTATION_CONTEXT.md`](DISSERTATION_CONTEXT.md) | What does the qualification specify? | — (it is the specification) |
| [`thesis/qualification.pdf`](thesis/qualification.pdf) | The approved qualification text itself (CC BY 4.0, see `NOTICE`) | — |
| [`THESIS_MAP.md`](THESIS_MAP.md) | Which research question does each part of the work answer, and where does it go in the dissertation? | Every chapter: start a section here |
| [`DIVERGENCE_LOG.md`](DIVERGENCE_LOG.md) | Where does the implementation depart from the qualification, and what must the text say instead? | Every chapter: each row names the section to rewrite |
| [`DIVERGENCES_IN_FORCE.md`](DIVERGENCES_IN_FORCE.md) | What holds now, once later rows have superseded or corrected earlier ones? Generated from the log | Every chapter: read a section's rows in force here |
| [`FINDINGS.md`](FINDINGS.md) | What did building the platform show that was not known, or chosen, beforehand? | The results and discussion |
| [`evaluation/`](evaluation/README.md) | What does each part of the evaluation measure, and what may its result claim? | The evaluation (§4.10, §5.3) |
| [`evaluation/metrics.csv`](evaluation/README.md#measures-over-time) | How did coverage, mutation score and conformance move, milestone by milestone? | The evaluation's test adequacy |
| [`evaluation/CLAIMS.md`](evaluation/CLAIMS.md) | What does the dissertation claim, what supports each claim, and what would refute it? | Every chapter: a sentence that asserts something has a row here |
| [`evaluation/THREATS.md`](evaluation/THREATS.md) | What could make the evaluation's conclusions wrong, or narrower than they look? | The evaluation's threats to validity |

## Developing

| Document | Answers | Feeds |
|---|---|---|
| [`CONTRIBUTING.md`](../CONTRIBUTING.md) | How is the project developed, and where does everything live? | — |
| [`TESTING.md`](TESTING.md) | How do we know the code does what the dissertation claims? | The evaluation's test adequacy |
| [`DEPENDENCIES.md`](DEPENDENCIES.md) | Why is each dependency here, and how is it kept pinned, safe and current? | — |
| [`PLAN.md`](PLAN.md) | Where does the work stand, and what happens next? | — |
| [`CLAUDE.md`](../CLAUDE.md) | The invariants and working protocol, as the agent's always-loaded instructions; it restates the plane rules on purpose and points here for the rest | — |
| [`SECURITY.md`](../SECURITY.md) | How do I report a vulnerability? | — |

## Planned

Each arrives with the milestone that needs it.

| Document | Answers | Feeds | Issue |
|---|---|---|---|
| `SPEC.md`, the model | The metadata model field by field, in [`SPEC.md`](SPEC.md) | The metadata model (§4.4) | #28 (M2) |
| `DESIGN.md` | How is the catalog and lineage explorer designed? | Discovery and the web UI (§4.8) | #43 (M4) |
| `SECURITY_MODEL.md` | What are the threats, and what mitigates each? | Access control (§4.4.3), requirement SE | #44 (M5) |
| `evaluation/`, the results | What did the experiments find? Generated, with one command, from raw results | The evaluation (§4.10, §5.3) | #204, then #52–#54, #64, #152, #226 (M6) |

Markdown here is the only source of truth for documentation, and English is canonical. Rendered
HTML or PDF is never committed (`.gitignore`); the qualification PDF is the one exception, because
it is a source.
