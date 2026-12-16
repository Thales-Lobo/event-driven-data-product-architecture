# Threats to validity

**Question:** what could make the evaluation's conclusions wrong, or narrower than they look?
**Reader:** the author writing the evaluation chapter, and the committee looking for what it does not
show.

## How to use

- **Add a threat when it is found**, in the PR that raises it, not when the chapter is written.
- **Never delete one.** When it is answered, its state changes and names what answered it. A threat that
  was met is part of the argument.
- A limit of one finding stays in [`FINDINGS.md`](../FINDINGS.md), under that finding. This page holds
  what threatens the evaluation as a whole. What would refute one claim is in its row of
  [`CLAIMS.md`](CLAIMS.md).
- **State:** *open* (nothing answers it yet), *reduced* (something limits it), or *accepted* (it stays,
  and the dissertation says so).

## Construct validity

Does each measure measure what its name says?

| ID | Threat | What it puts in doubt | What answers it | State |
|---|---|---|---|---|
| C1 | The author defined the measures, and the author's harness takes them | Every number | The definitions and raw results are published, and anyone can rerun them (#204). Where an outside authority defines the check, it is used instead: W3C's Data Cube constraints, the OpenLineage and CloudEvents schemas | reduced |
| C2 | The latency metric stops when recalculation *starts*, though its help text says "persisted" | The event-to-product latency, which it understates | #114 corrects the definition before #52 measures it | open |
| C3 | `data_quality_score` is a constant: 99.0 for Base Data, 98.5 for products (D-011) | Any claim about quality. Until it is measured, only the member's presence is shown | #35 | open |
| C4 | Completeness is 1 by construction, until a source delivers many rows (ADR 0007) | The completeness descriptor as a measure, though not as a published term | The M3 connectors | open |
| C5 | A declaration is checked for presence and form, never for truth: the laws that apply, the reason for dropping one, the update frequency | Governance (GV). The platform shows that a domain answered, not that it answered rightly | Each declaration names its owner. Approval is undecided (#47) | accepted |
| C6 | A conformance constraint about a feature the document lacks passes without checking anything | "19 of 19 constraints hold" | Constraints are reported in two categories: for the Data Cube, seven verified by a negative control and twelve vacuously satisfied ([`TESTING.md`](../TESTING.md#conformance-is-reported-in-two-categories), #194) | reduced |
| C7 | The mutation score covers the layers with no I/O, and mutates function bodies, not the models' declarations | The score as a measure of the whole test suite | Stated beside every score ([`TESTING.md`](../TESTING.md#mutation-score)). Each PR's own mutation checks cover the rest | accepted |
| C8 | Onboarding effort is counted by the person who designed the connector interface | Organizational scalability (OS) | Files and lines are reported as what they are. An independent developer would be better evidence | accepted |

## Internal validity

Is the observed effect caused by what the evaluation says causes it?

| ID | Threat | What it puts in doubt | What answers it | State |
|---|---|---|---|---|
| I1 | One person wrote the platform, its tests, the experiments and their interpretation | The independence of every confirmation | Checks written by outside authorities, negative controls, and mutation checks, which fail whoever wrote the code | reduced |
| I2 | An AI coding agent wrote much of the code, the tests and this record, under the maintainer's review. A test and the code it checks can share one misunderstanding | That passing tests confirm the requirement, and not only the agent's reading of it | As I1. Also the cold-start reading of the record against the qualification (#173), which found requirements that tests and review had both missed | reduced |
| I3 | The planes, the broker, the database and the load generator share one host | Latency and throughput: they compete for the same CPU and disk, and no network separates them | The host and the load are reported with each figure. One clock times both ends, so there is no clock skew | accepted |
| I4 | The scenarios were chosen by someone who knew how the system behaves | That the system handles what it was not designed for | Faults injected while it works (#51), and a revision that really happened, if SEADE's series has one (#206) | open |

## External validity

Does it hold beyond this case?

| ID | Threat | What it puts in doubt | What answers it | State |
|---|---|---|---|---|
| E1 | One case study, with one indicator computed from two inputs | That the architecture fits other products | #38 composes products from products. The rest is argued | accepted |
| E2 | One institution, in one country | That another agency has the same requirements | They are taken from the literature (§2.7), not from the institution | accepted |
| E3 | The inputs are sample data, one value per period, not SEADE's series (D-006) | "Real data pipeline" (§5.3), and anything about volume or variety (DS) | #206, and the M3 connectors | open |
| E4 | No domain expert has reviewed the products | That the Base Data and product separation meets an institution's needs (§4.10.2) | #206 | open |
| E5 | One broker with replication factor 1, one orchestrator process, three partitions | Behaviour at scale and under failover | The topology is reported. No claim is made beyond it | accepted |
| E6 | One law in one jurisdiction: the LGPD | That the composition of laws (ADR 0011) holds for laws that differ in how an obligation ends | The set is closed and extensible. Only the LGPD is exercised | accepted |
