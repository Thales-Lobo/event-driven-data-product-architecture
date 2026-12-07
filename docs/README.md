# Documentation

Markdown in this folder is the only source of truth for documentation, and English is canonical.
Rendered HTML or PDF is never committed (`.gitignore`); the one PDF here is the qualification, which is
a source.

## Start here

| Document | What it is for |
|---|---|
| [`PLAN.md`](PLAN.md) | Current state, next action, milestone queues, open requests to the maintainer |
| [`DISSERTATION_CONTEXT.md`](DISSERTATION_CONTEXT.md) | The specification, distilled from the qualification with section and page references |
| [`thesis/qualification.pdf`](thesis/qualification.pdf) | The approved qualification text (CC BY 4.0, see `NOTICE`) |
| [`DIVERGENCE_LOG.md`](DIVERGENCE_LOG.md) | Where the implementation departs from the qualification, row by row, for the dissertation |
| [`ARCHITECTURE.md`](ARCHITECTURE.md) | Planes, layers, data and metadata, write path, identity, observability |
| [`WALKTHROUGH.md`](WALKTHROUGH.md) | The GDP case step by step: what the platform does when a source changes, and the test behind each step |
| [`API.md`](API.md) | Every endpoint on both planes, grouped by the question it answers |
| [`OBSERVABILITY.md`](OBSERVABILITY.md) | Watching the platform work: control-plane metrics in Grafana, lineage in Marquez, governed BI in Metabase, the VS Code workflow |
| [`METADATA_STANDARDS.md`](METADATA_STANDARDS.md) | How the metadata maps onto DCAT 3, PROV-O, OpenLineage and the rest, and where it deliberately does not |
| [`adr/`](adr/) | Architecture decision records (MADR), numbered |
| [`TESTING.md`](TESTING.md) | The three test layers, how to run each, mutation checks, the coverage ratchet |
| [`DEPENDENCIES.md`](DEPENDENCIES.md) | Every dependency and image with its reason; the update policy |
| [`DEPLOYMENT.md`](DEPLOYMENT.md) | Running the stack: containers, ports, environment, resets, troubleshooting |

The repository [`README.md`](../README.md) keeps the quick start.

## Planned

Each arrives with the milestone that needs it.

| Document | Issue |
|---|---|
| `SPEC.md`: metadata model specification | #28 (M2) |
| `schemas/`: versioned JSON Schemas, validated in CI | #25 (M2) |
| `DESIGN.md`: catalog and lineage explorer | #43 (M4) |
| `SECURITY_MODEL.md`: threat model | #44 (M5) |
| `evaluation/`: experiments and results | #52–#54, #64 (M6) |
