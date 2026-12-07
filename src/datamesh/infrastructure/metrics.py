"""Prometheus instrumentation for the event-driven control plane.

These metrics exist to make the dissertation's architectural claims *measurable*
rather than merely asserted. In particular:

``datamesh_control_plane_latency_seconds``
    Wall-clock time from the moment a Base Data change occurred to the moment
    the dependent Data Product version was persisted. This is the quantitative
    counterpart of the "reactive instead of scheduled" claim: in a batch
    architecture this value is bounded below by the schedule interval.

``datamesh_event_consume_lag_seconds``
    Time an event waited in Kafka before the orchestrator picked it up --
    isolates broker/queueing delay from processing time in the metric above.

``datamesh_recalculations_skipped_total``
    Counts the deliberate "incomplete dependencies -> no silent zero" path, so
    the safety behaviour is observable instead of invisible.
"""

from __future__ import annotations

from prometheus_client import CollectorRegistry, Counter, Gauge, Histogram

#: Sub-second to a few seconds is the range of interest for a reactive control
#: plane, so the default Prometheus buckets (which top out coarsely) are replaced.
_LATENCY_BUCKETS = (0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0)

REGISTRY = CollectorRegistry(auto_describe=True)

INGESTIONS_TOTAL = Counter(
    "datamesh_ingestions_total",
    "Base Data versions successfully ingested.",
    ["base_data_id", "source_system"],
    registry=REGISTRY,
)

INGESTION_DURATION = Histogram(
    "datamesh_ingestion_duration_seconds",
    "Time to persist a Base Data version and publish its event.",
    ["base_data_id"],
    buckets=_LATENCY_BUCKETS,
    registry=REGISTRY,
)

RECALCULATIONS_TOTAL = Counter(
    "datamesh_recalculations_total",
    "Data Product versions produced by the reactive control plane.",
    ["product_id", "triggered_by"],
    registry=REGISTRY,
)

RECALCULATIONS_SKIPPED = Counter(
    "datamesh_recalculations_skipped_total",
    "Recalculations deliberately skipped (incomplete dependencies).",
    ["product_id", "reason"],
    registry=REGISTRY,
)

RECALCULATION_DURATION = Histogram(
    "datamesh_recalculation_duration_seconds",
    "Time to recompute and persist all products for one Base Data event.",
    ["base_data_id"],
    buckets=_LATENCY_BUCKETS,
    registry=REGISTRY,
)

CONTROL_PLANE_LATENCY = Histogram(
    "datamesh_control_plane_latency_seconds",
    "End-to-end latency: Base Data change -> dependent Data Product persisted.",
    ["product_id"],
    buckets=_LATENCY_BUCKETS,
    registry=REGISTRY,
)

EVENT_CONSUME_LAG = Histogram(
    "datamesh_event_consume_lag_seconds",
    "Delay between an event being produced and the orchestrator consuming it.",
    ["topic"],
    buckets=_LATENCY_BUCKETS,
    registry=REGISTRY,
)

EVENTS_PUBLISHED = Counter(
    "datamesh_events_published_total",
    "Events published to the control plane.",
    ["topic"],
    registry=REGISTRY,
)

EVENTS_FAILED = Counter(
    "datamesh_events_failed_total",
    "Events whose processing raised and whose offset was therefore not committed.",
    ["topic"],
    registry=REGISTRY,
)

# A version counts the revisions of one reference period (ADR 0003), so the series is per
# period: per asset alone, February's v1 written after January's v2 would move it back.
ASSET_VERSION = Gauge(
    "datamesh_asset_version",
    "Version last written of each asset's reference period: how many revisions it has.",
    ["kind", "asset_id", "reference_period"],
    registry=REGISTRY,
)

LINEAGE_EMISSIONS = Counter(
    "datamesh_lineage_emissions_total",
    "OpenLineage RunEvents emitted, by outcome.",
    ["event_type", "status"],
    registry=REGISTRY,
)
