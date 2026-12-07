# ADR 0001: Baseline architecture

- Date: 2026-12-06
- Status: proposed. Recorded retroactively in M0; the decisions predate it (commit `301ebc6`). Awaiting
  the maintainer's review (R3 in `docs/PLAN.md`); not to be treated as approved until then.

## Context and problem statement

The code written before M0 embodies architectural decisions that were never recorded. The
dissertation needs their reasoning, and later ADRs (M2 standards, M4 observability, M5 resilience)
need a record to supersede. This ADR records them as they stand. The divergence log (D-0NN) records
how each one relates to the qualification text.

## Decision drivers

- The dissertation's claims (Base Data vs Data Product separation, active metadata, a reactive
  control plane, standards at the boundary) must be visible in the structure of the code.
- Traceability and auditability before raw performance.
- Prototype scope: one machine, Docker Compose, one developer.

## Decisions

1. **Layering: DDD with one dependency direction.** `domain/` imports only pydantic and the stdlib.
   Sources and standards are adapters, and processes are composition roots.
   - Considered: flat modules (rejected: the "standards required zero domain changes" claim would not
     be checkable); full hexagonal ports for every dependency (rejected: speculative abstraction at
     this size).
2. **Topology: three processes from one image, split by plane** (`api` ingestion, `orchestrator`
   control, `catalog` publication; D-001).
   - Considered: one process with the consumer in FastAPI's lifespan (rejected: couples request
     latency to reactivity and hides the control plane); two processes with reads served by `api`
     (rejected: read traffic contends with writes, and discovery depends on Kafka being up); one
     service per entity or domain (rejected: does not follow the scaling axes, and there is one
     domain).
3. **Broker: Apache Kafka** (D-002).
   - Considered: RabbitMQ (per-message requeue matches §4.6.2's retry wording, but there is no replay
     and no per-key ordering across scaled consumers); SNS/SQS (cloud-only); Postgres LISTEN/NOTIFY
     (not durable). Kafka gives keyed per-entity ordering, a replayable log and consumer groups.
4. **Persistence: PostgreSQL**, typed columns for identity, version and value, JSONB for the
   four-dimensional metadata, and append-only versions (D-003).
   - Considered: a separate metadata store such as a graph database or a catalog product (rejected:
     §4.7.2 consolidates the catalog in one system, and JSONB keeps it queryable through views and
     containment queries); a dedicated event store (rejected: more operational weight for no gain at
     this scale).
5. **Canonical model: Pydantic v2 with `extra="forbid"`.** Standards are projections in
   `adapters/standards/` (D-008, D-013).
   - Considered: RDF as the primary representation (rejected: loses JSONB queryability and the
     strict validation that *is* the governance claim); JSON-Schema-first with generated code
     (deferred: the models export JSON Schema in M2, #25).
6. **Write path: commit → Kafka → OpenLineage.** Lineage is fail-open, and the consumer commits
   offsets manually after processing (at-least-once; D-016).
   - Considered: publish before commit (rejected: phantom events); Kafka transactions (rejected:
     they do not cover the database); a transactional outbox (the right answer, deferred to M5, #48).
7. **Identity: stable URIs under `CATALOG_BASE_URI`, and derived run identifiers.** The OpenLineage
   `runId` is the UUIDv5 of the PROV run URI (D-014).
   - Considered: random run ids plus a mapping table (rejected: can drift, and re-emission would not
     be idempotent).

## Consequences

- Good: every claim has a structural counterpart. Planes scale and fail independently, and standards
  are added without touching `domain/`.
- Bad: three processes plus Kafka is heavy for a prototype. Commit-then-publish can lose an event on
  a crash (#48). Recalculation is latest-wins and ignores reference periods (D-010); ADR 0003
  replaces this with products per reference period (#37).
- The maintainer may reject any decision in review; a superseding ADR then records the change.

## Confirmation

Decisions 1 and 2 are checked on the import graph by `tests/unit/test_architecture.py` (#110):
each layer imports only the layers it may, the domain only pydantic and the standard library, and
no process imports another; nothing the catalog loads reaches Kafka code, nothing the api loads
reaches a Kafka consumer, and nothing the orchestrator loads reaches a web framework. A forbidden
import fails the unit suite. That the catalog never writes data is a property of what it runs,
not of what it imports: review checks it until each plane gets its own database role (#46).
