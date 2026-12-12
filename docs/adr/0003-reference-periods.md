# ADR 0003: Data products per reference period

- Date: 2026-12-06
- Status: accepted. The maintainer decided the product key and the recalculation rule (R1 in
  `docs/PLAN.md`). Decision 2 (the Base Data key) and the details in decisions 5–8 are the agent's
  recommendations and may be rejected in review.
- Implementation: #37, scheduled first in M2. Verified by the end-to-end test #63 and the M6
  evaluation scenario #64.
- Replaces the "latest-wins" consequence of ADR 0001.

## Context and problem statement

The orchestrator recalculates a product from the latest version of each dependency, whatever its
`reference_period`. After the demo's third ingestion (the mock API reading), GDP v2 combines industrial production for
2026-02 with services revenue for 2026-01 (D-010). For a public-statistics indicator that value is
methodologically invalid. A retroactive correction of January is also indistinguishable from a new
reading: it becomes "the latest" and is mixed with whatever periods the other inputs happen to be
at.

The qualification gives Base Data a `provenance.reference_period` (Listing 4.1, p. 21), gives the
product none (Listing 4.2, pp. 21–22), and never says how inputs are aligned in time. It does
require that a retroactive correction be found through the lineage and trigger recalculation
(§4.4.2, p. 22; §4.7.1, p. 26), and it makes that the evaluation scenario (§5.3, p. 33).

## Decision drivers

- A valid indicator: every input of one product value refers to the same period.
- §5.3's scenario must be runnable, and its outcome explainable from the lineage alone.
- The invariants hold: immutable versions, `composition_lineage` with `min_length=1`, thin events
  keyed by entity id, no silent zeros.
- SDMX (M2, #27) identifies an observation by its series key plus `TIME_PERIOD`.

## Considered options

1. **Products per reference period** (chosen).
2. Latest-wins, documented as a simplification. Rejected by the maintainer: it publishes invalid
   indicators, and §5.3 could not be demonstrated.
3. Latest-wins plus a check that skips the product when its inputs disagree on period. Rejected:
   valid only by coincidence, no history per period, and a correction of an old period would be
   skipped instead of propagated.
4. Recompute every period on every event. Rejected: the cost grows with history, and it mints
   versions of periods whose inputs did not change, so the lineage would no longer explain why a
   version exists.

## Decision

1. **Product identity is `(product_id, reference_period, version)`.** `version` counts the revisions
   of one period of one product.
2. **Base Data identity is `(base_data_id, reference_period, version)`.** A correction of January is
   "January, revision 2", not the next number of a series-wide sequence. Considered: keep
   series-wide versions and select the highest version with period P. Rejected: a version number
   would say nothing about the period it revises, and lineage entries need the period anyway.
3. **Recalculation rule.** A `base_data.updated` event for period P recomputes period P only, for
   every product whose definition depends on the updated id. Each dependency contributes its latest
   version whose `reference_period == P`. If a dependency has no data for P, the product is skipped
   for P and counted in `datamesh_recalculations_skipped_total` (no silent zeros, as today).
4. **A retroactive correction is not a special case.** A revised January figure is a new version of
   January's Base Data. Its event yields a new version of January's product, whose
   `composition_lineage` names the revised input and whose `triggered_by` points at it. Comparing the
   lineage of January GDP v1 and v2 identifies the upstream revision that caused the change.
5. **Lineage entries carry `reference_period`** alongside `base_data_id`, `version` and
   `timestamp_used`; `min_length=1` is unchanged. A model validator requires every entry's period to
   equal the product's.
6. **Format.** `reference_period` is validated in the domain as `YYYY-MM`: the case study's monthly
   frequency, ISO 8601, and a valid SDMX `TIME_PERIOD`. Other granularities are added when a product
   needs one. Alignment is by equality; mixed-frequency products (quarterly from monthly) are out of
   scope.
7. **Unchanged.** The Kafka key is the entity id (the series), so ordering holds per series across
   periods. Events stay thin and carry `(id, reference_period, version)`. The write path stays
   commit → Kafka → OpenLineage.
8. **Identity and standards.** URIs gain a period segment (`.../data-products/{id}/periods/{P}/versions/{v}`).
   Run URIs stay derived, now from the full key. In DCAT 3 the product is a `dcat:DatasetSeries`,
   each period a member `dcat:Dataset` with `dct:temporal`, and each revision a version of it
   (`dcat:hasVersion`, `dcat:previousVersion`). SDMX maps the period to `TIME_PERIOD` (#27).
9. **Reset, no migration.** The key change breaks the schema. The prototype holds no data worth
   keeping, so the implementation documents a reset (`docker compose down -v`) instead of migrating.

## Consequences

- Good: every published value is methodologically valid. The §5.3 scenario becomes an end-to-end
  test (#63) and an evaluation scenario (#64).
- Good: lineage becomes load-bearing. It is the only way to explain why January GDP has a second
  version, which is the strongest demonstration of the auditability claim (AU, TR).
- Good: the SDMX projection gets its `TIME_PERIOD` dimension directly, and the JSON Schemas (#25) are
  exported once, with the final key.
- Bad: a breaking change to tables, URIs, events and the catalog API. Tests written in M1 change once;
  the M1 end-to-end test (#16) ingests same-period inputs to keep that change small.
- Bad: no cross-frequency alignment. A product mixing monthly and quarterly inputs needs a new ADR.
- Scheduling: first in M2, before CloudEvents, JSON Schemas and SDMX (#24–#27), so those are written
  once against the final key. At the start of M3, the first schema evolution after M2 sets the
  evolution rules would already be a breaking one.
- `CLAUDE.md`'s run-identifier rule ("a pure function of `(entity_id, version)`") is restated with
  the full key when #37 lands. What it protects, derived ids and idempotent re-emission, is
  unchanged.

## Amendments

- 2026-12-12 (#187): **Typo.** The second sentence of the "Scheduling" consequence is garbled. It
  meant: had the per-period key waited until the start of M3, it would have been the first schema
  change after M2 set the evolution rules, and already a breaking one. Scheduling it first in M2
  avoids that. Found by the cold-start test of the record (#173).
