<!-- markdownlint-disable-file MD041 -->
<div align="center">

# 🌐 Event-Driven Data Product Platform

**A Data Mesh–inspired platform where metadata does not just describe data products:
it triggers them.**

[![CI](https://github.com/Thales-Lobo/event-driven-data-product-architecture/actions/workflows/ci.yml/badge.svg)](https://github.com/Thales-Lobo/event-driven-data-product-architecture/actions/workflows/ci.yml)
[![CodeQL](https://github.com/Thales-Lobo/event-driven-data-product-architecture/actions/workflows/github-code-scanning/codeql/badge.svg)](https://github.com/Thales-Lobo/event-driven-data-product-architecture/actions/workflows/github-code-scanning/codeql)
[![OpenSSF Scorecard](https://api.securityscorecards.dev/projects/github.com/Thales-Lobo/event-driven-data-product-architecture/badge)](https://scorecard.dev/viewer/?uri=github.com/Thales-Lobo/event-driven-data-product-architecture)
[![Python](https://img.shields.io/badge/python-3.12%2B-blue?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-async%20API-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Kafka](https://img.shields.io/badge/Kafka-event%20bus-231F20?logo=apachekafka&logoColor=white)](https://kafka.apache.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![uv](https://img.shields.io/badge/deps-uv-de3423)](https://docs.astral.sh/uv/)
[![Docker](https://img.shields.io/badge/deploy-docker%20compose-2496ED?logo=docker&logoColor=white)](https://docs.docker.com/compose/)
[![License](https://img.shields.io/badge/license-MIT-lightgrey)](./LICENSE)

</div>

---

## 🚀 What it is, and why

Organizations publish indicators computed from many heterogeneous, unevenly sensitive sources, and
often recompute them on batch schedules. Their lineage is a record of what already happened.
This repository is the reference implementation of a Master's dissertation that proposes the
opposite: **metadata as an active control plane**.

- **Base Data** keeps each source reading as an immutable version. **Data Products** compose
  those readings through versioned business rules, and are versioned in turn.
- When a source changes, an event reaches the control plane. It recomputes every product that
  depends on that source, for that reference period only. Each new product version records the
  exact input versions it was computed from (its *composition lineage*).
- A read-only catalog publishes every version through established vocabularies: DCAT 3, PROV-O,
  the RDF Data Cube, schema.org and OpenLineage. The domain model depends on none of them.

The architecture is general, and it is validated on public statistics, a demanding case: sources in
independent departments, constant retroactive revision, and openness in tension with privacy.
The case study is a monthly GDP indicator, a weighted average of industrial production and
services revenue, read from a CSV file, a TXT file and a mock REST API.

## 🧱 What it looks like

Three processes from one image, one per *plane*, so that ingestion, reaction and publication
change and scale independently:

```mermaid
flowchart LR
    SRC[("Sources<br/>CSV · TXT · REST")] --> API["api<br/>ingestion plane"]
    API -- "Base Data versions" --> PG[("Postgres<br/>versions + metadata")]
    API -- "base_data.updated" --> K{{Kafka}}
    K --> ORC["orchestrator<br/>control plane"]
    ORC -- "Data Product versions<br/>+ composition lineage" --> PG
    PG --> CAT["catalog<br/>publication plane"]
    CAT -- "JSON · DCAT 3 · PROV-O · schema.org" --> CONS(["Consumers, harvesters, auditors"])
    API & ORC -.->|"OpenLineage"| MQ["Marquez"]
    PG -.->|"governed views"| MB["Metabase"]
```

What each plane may and may not do, the write path and its ordering are in
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## ⚡ Run it

With Docker Compose v2 and [uv](https://docs.astral.sh/uv/) installed
([prerequisites](docs/DEPLOYMENT.md#prerequisites)):

```bash
uv sync                                         # host-side dependencies, pinned in uv.lock
docker compose up --build -d                    # the full stack
curl http://localhost:8000/health               # ingestion plane → {"status":"ok"}
curl http://localhost:8001/health               # catalog         → {"status":"ok"}
uv run python scripts/trigger_demo.py           # the GDP case, end to end
uv run python scripts/validate_standards.py     # the published documents are valid RDF
```

## 🧭 Where to go next

| If you want to… | Read |
|---|---|
| Follow the GDP case step by step, and see the test behind each step | [`docs/WALKTHROUGH.md`](docs/WALKTHROUGH.md) |
| Find the endpoint that answers your question | [`docs/API.md`](docs/API.md) |
| Watch it work: control-plane metrics, lineage, governed BI | [`docs/OBSERVABILITY.md`](docs/OBSERVABILITY.md) |
| Configure, reset or troubleshoot the stack | [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) |
| Understand how it is built, and why | [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md), [`docs/adr/`](docs/adr/) |
| See how the metadata maps onto DCAT 3, PROV-O and OpenLineage | [`docs/METADATA_STANDARDS.md`](docs/METADATA_STANDARDS.md) |
| Know what the tests prove | [`docs/TESTING.md`](docs/TESTING.md) |
| Trace the code back to the dissertation | [`docs/DISSERTATION_CONTEXT.md`](docs/DISSERTATION_CONTEXT.md), [`docs/DIVERGENCE_LOG.md`](docs/DIVERGENCE_LOG.md) |
| Develop, or find where a file lives | [`CONTRIBUTING.md`](CONTRIBUTING.md) |
| See every document, by reader | [`docs/README.md`](docs/README.md) |

## 📈 Where it stands

<!-- progress: generated by scripts/progress.py from GitHub's milestones. Never edit. -->

**Milestones completed: 2 of 7** `██░░░░░`

One cell per milestone, M0 to M6. Their number is fixed, so this bar never moves back.

| Milestone | Issues closed, of the issues known so far |
|---|---|
| M0 Baseline | `██████████` 8 of 8 |
| M1 Quality and CI | `██████████` 16 of 16 |
| M2 Metadata standards | `████████░░` 52 of 65 |
| M3 Pluggable ingestion | `░░░░░░░░░░` 0 of 9 |
| M4 Observability | `░░░░░░░░░░` 0 of 6 |
| M5 Security and resilience | `░░░░░░░░░░` 0 of 10 |
| M6 Evaluation | `░░░░░░░░░░` 0 of 12 |

A milestone gains issues as its work reveals them, so its bar can move back when one is filed.
Pull requests, and issues closed as not planned, are not counted. The counts are GitHub's when the last pull request merged.

<!-- progress: end -->

The working state, the next action and the order of the work are in [`docs/PLAN.md`](docs/PLAN.md).

## 🎓 Academic context

The reference implementation for the Master's dissertation *"Event-Driven Data Product
Architecture: Active Metadata and Federated Governance"*, Computer Science, Institute of
Mathematics and Statistics (IME), University of São Paulo, 2026.

**Author:** Thales Vieira e Silva Lobo de Almeida · **Advisor:** Prof.ª Dr.ª Kelly Rosa Braghetto

## 📄 License

[MIT](LICENSE). The qualification text in `docs/thesis/` is CC BY 4.0 ([`NOTICE`](NOTICE)).
