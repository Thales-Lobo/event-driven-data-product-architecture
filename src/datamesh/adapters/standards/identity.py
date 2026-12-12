"""Stable, dereferenceable identifiers for every published resource.

Standards are only interoperable if the things they describe have URIs. A
``dcat:Dataset`` or a ``prov:Entity`` is a *resource*, not a JSON blob, so each
immutable version must be addressable on its own -- that is what lets an auditor
cite "the value of monthly_gdp for 2026-01, v2" and have the citation still resolve
later.

Run identifiers are **derived**, not random: the URI of a run is a pure function
of the key of the version it produced, and its OpenLineage ``runId`` is the UUIDv5
of that same URI. One execution therefore carries the same identity in both
serializations (W3C PROV and OpenLineage) by construction, rather than by a
lookup table that could drift.

Every version is keyed ``(id, reference_period, version)`` (ADR 0003): a version
counts the revisions of one period, so January and February each have a v1.
Every identifier of a version therefore includes the period; without it, two
different readings would share a URI and two different runs a ``runId``. The
three levels are also the DCAT 3 shape: a series (the asset), one dataset per
period, and the revisions of that period.
"""

from __future__ import annotations

import uuid

#: UUIDv5 namespace for deriving OpenLineage run ids from run URIs.
_RUN_NAMESPACE = uuid.NAMESPACE_URL


def catalog_uri(base: str) -> str:
    """URI of the ``dcat:Catalog`` itself."""
    return f"{base.rstrip('/')}/catalog"


def base_data_series_uri(base: str, base_data_id: str) -> str:
    """URI of the ``dcat:DatasetSeries`` grouping every version of an asset."""
    return f"{base.rstrip('/')}/base-data/{base_data_id}"


def base_data_period_uri(base: str, base_data_id: str, reference_period: str) -> str:
    """URI of one period of an asset, the ``dcat:Dataset`` its revisions version."""
    return f"{base.rstrip('/')}/base-data/{base_data_id}/periods/{reference_period}"


def base_data_version_uri(
    base: str, base_data_id: str, reference_period: str, version: int
) -> str:
    """URI of one immutable Base Data version (a ``dcat:Dataset``/``prov:Entity``)."""
    return (
        f"{base.rstrip('/')}/base-data/{base_data_id}"
        f"/periods/{reference_period}/versions/{version}"
    )


def product_series_uri(base: str, product_id: str) -> str:
    """URI of the ``dcat:DatasetSeries`` grouping every version of a product."""
    return f"{base.rstrip('/')}/data-products/{product_id}"


def product_cube_uri(base: str, product_id: str) -> str:
    """URI of a product's ``qb:DataSet``, its series as statistics (ADR 0009)."""
    return f"{base.rstrip('/')}/data-products/{product_id}/cube"


def product_period_uri(base: str, product_id: str, reference_period: str) -> str:
    """URI of one period of a product, the ``dcat:Dataset`` its revisions version."""
    return f"{base.rstrip('/')}/data-products/{product_id}/periods/{reference_period}"


def product_version_uri(
    base: str, product_id: str, reference_period: str, version: int
) -> str:
    """URI of one immutable Data Product version."""
    return (
        f"{base.rstrip('/')}/data-products/{product_id}"
        f"/periods/{reference_period}/versions/{version}"
    )


def distribution_uri(asset_uri: str) -> str:
    """URI of the ``dcat:Distribution`` (the concrete, retrievable serialization)."""
    return f"{asset_uri}/distribution"


def ingestion_run_uri(
    base: str, base_data_id: str, reference_period: str, version: int
) -> str:
    """URI of the ``prov:Activity`` that produced a Base Data version."""
    return (
        f"{base.rstrip('/')}/runs/ingestion/{base_data_id}/{reference_period}/{version}"
    )


def recalculation_run_uri(
    base: str, product_id: str, reference_period: str, version: int
) -> str:
    """URI of the ``prov:Activity`` that produced a Data Product version."""
    return (
        f"{base.rstrip('/')}/runs/recalculation/{product_id}/{reference_period}/{version}"
    )


def control_plane_event_uri(
    base: str, event_type: str, entity_id: str, reference_period: str, version: int
) -> str:
    """URI of the control-plane message that announced a version.

    Derived from the key of the version it announces, as run URIs are. It is the
    CloudEvents ``id`` of the message and the ``prov:Entity`` a recalculation
    ``prov:wasStartedBy``, so the message on Kafka and the trigger in the provenance
    graph are one resource, and a re-sent notification of one version keeps its id.
    """
    return (
        f"{base.rstrip('/')}/events/{event_type}/{entity_id}/{reference_period}/{version}"
    )


def plan_uri(base: str, rule_id: str, rule_version: str) -> str:
    """URI of the ``prov:Plan`` -- the versioned business rule that was followed.

    The dissertation's rule that metadata stores the rule *identity* and never the
    formula is precisely PROV's Plan concept: the recipe is referenced, not inlined.
    """
    return f"{base.rstrip('/')}/plans/{rule_id}/{rule_version}"


def agent_uri(base: str, agent_slug: str) -> str:
    """URI of a ``prov:Agent`` (a service, or an external source system)."""
    return f"{base.rstrip('/')}/agents/{agent_slug}"


def dataset_version(reference_period: str, version: int) -> str:
    """OpenLineage ``datasetVersion`` of a period-keyed version, unique per dataset.

    OpenLineage names one dataset per series, so the version string has to carry
    the period for January v1 and February v1 to stay distinct versions of it.
    """
    return f"{reference_period}/v{version}"


def run_id(run_uri: str) -> str:
    """Deterministic OpenLineage ``runId`` (UUIDv5) for a PROV activity URI.

    Deriving instead of generating means re-emitting lineage for an already
    persisted version is idempotent -- Marquez sees the same run, not a duplicate.
    """
    return str(uuid.uuid5(_RUN_NAMESPACE, run_uri))
