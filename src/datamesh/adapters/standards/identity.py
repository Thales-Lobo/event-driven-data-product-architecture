"""Stable, dereferenceable identifiers for every published resource.

Standards are only interoperable if the things they describe have URIs. A
``dcat:Dataset`` or a ``prov:Entity`` is a *resource*, not a JSON blob, so each
immutable version must be addressable on its own -- that is what lets an auditor
cite "the value of monthly_gdp v2" and have the citation still resolve later.

Run identifiers are **derived**, not random: the URI of a recalculation is a pure
function of ``(product_id, version)``, and its OpenLineage ``runId`` is the UUIDv5
of that same URI. One execution therefore carries the same identity in both
serializations (W3C PROV and OpenLineage) by construction, rather than by a
lookup table that could drift.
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


def base_data_version_uri(base: str, base_data_id: str, version: int) -> str:
    """URI of one immutable Base Data version (a ``dcat:Dataset``/``prov:Entity``)."""
    return f"{base.rstrip('/')}/base-data/{base_data_id}/versions/{version}"


def product_series_uri(base: str, product_id: str) -> str:
    """URI of the ``dcat:DatasetSeries`` grouping every version of a product."""
    return f"{base.rstrip('/')}/data-products/{product_id}"


def product_version_uri(base: str, product_id: str, version: int) -> str:
    """URI of one immutable Data Product version."""
    return f"{base.rstrip('/')}/data-products/{product_id}/versions/{version}"


def distribution_uri(asset_uri: str) -> str:
    """URI of the ``dcat:Distribution`` (the concrete, retrievable serialization)."""
    return f"{asset_uri}/distribution"


def ingestion_run_uri(base: str, base_data_id: str, version: int) -> str:
    """URI of the ``prov:Activity`` that produced a Base Data version."""
    return f"{base.rstrip('/')}/runs/ingestion/{base_data_id}/{version}"


def recalculation_run_uri(base: str, product_id: str, version: int) -> str:
    """URI of the ``prov:Activity`` that produced a Data Product version."""
    return f"{base.rstrip('/')}/runs/recalculation/{product_id}/{version}"


def plan_uri(base: str, rule_id: str, rule_version: str) -> str:
    """URI of the ``prov:Plan`` -- the versioned business rule that was followed.

    The dissertation's rule that metadata stores the rule *identity* and never the
    formula is precisely PROV's Plan concept: the recipe is referenced, not inlined.
    """
    return f"{base.rstrip('/')}/plans/{rule_id}/{rule_version}"


def agent_uri(base: str, agent_slug: str) -> str:
    """URI of a ``prov:Agent`` (a service, or an external source system)."""
    return f"{base.rstrip('/')}/agents/{agent_slug}"


def run_id(run_uri: str) -> str:
    """Deterministic OpenLineage ``runId`` (UUIDv5) for a PROV activity URI.

    Deriving instead of generating means re-emitting lineage for an already
    persisted version is idempotent -- Marquez sees the same run, not a duplicate.
    """
    return str(uuid.uuid5(_RUN_NAMESPACE, run_uri))
