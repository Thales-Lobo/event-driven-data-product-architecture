"""Each asset's data contract, in Bitol's Open Data Contract Standard (ODCS) v3.2.0 (#26).

ADR 0007, decision 4: a product is described by ODPS, and each of its ports by the ODCS
contract that governs it. This module builds the contracts: one per asset, a Base Data
series or a product, stating what every version of it promises. ``odps.py`` builds the
products that name them.

What the contract holds, and why:

- its ``id`` is its own URL on the catalog, so a port that names it can be followed to
  it, and two catalogs never mint the same id;
- ``schema`` describes a version as the catalog serves it: the period and the revision
  that key it (ADR 0003), and the value;
- ``team`` is the owner domain, and the ``frequency`` SLA property is the EU authority's
  concept that DCAT publishes for the same member;
- usage and limitations are not restated. Access rights, applicable laws and validity
  can differ between versions, and DCAT states them for each version; the contract names
  that description as its ``canonicalUrl``, so each fact is published once.

The descriptive members are read from the asset's latest version, as the DCAT series is
(``dcat.dataset_series``). The contract's ``version`` is :data:`CONTRACT_VERSION`, the
version of this promise: it changes, under Semantic Versioning, only when this module
changes what a contract promises, not when an asset gets a new version.
"""

from __future__ import annotations

from typing import Any, Final, get_args

from datamesh.adapters.standards import identity
from datamesh.adapters.standards.namespaces import FREQUENCY_MAP
from datamesh.domain.metadata import (
    BaseDataMetadata,
    DataProductMetadata,
    ReferencePeriod,
)

#: The ODCS release every contract is written in (its ``apiVersion``).
API_VERSION: Final = "v3.2.0"
#: The version of what a contract promises. A change that removes or narrows a promise is
#: a new major, one that adds a promise a new minor.
CONTRACT_VERSION: Final = "1.0.0"
#: The domain's own pattern for a period, so the contract cannot promise another format.
PERIOD_PATTERN: Final[str] = get_args(ReferencePeriod)[1].pattern


def series_uri(base: str, identifier: str, *, is_product: bool) -> str:
    """The asset's DCAT series: the description that states its usage, per version."""
    if is_product:
        return identity.product_series_uri(base, identifier)
    return identity.base_data_series_uri(base, identifier)


def contract_uri(base: str, identifier: str, *, is_product: bool) -> str:
    """The contract's id: the URL the catalog serves it at."""
    return f"{series_uri(base, identifier, is_product=is_product)}/odcs"


def _schema(identifier: str) -> dict[str, Any]:
    """A version as the catalog serves it, keyed by its period and its revision."""
    return {
        "name": identifier,
        "logicalType": "object",
        "description": (
            "One value per reference period and revision. A correction of a period is a "
            "new version of it, and its earlier versions stay served."
        ),
        "properties": [
            {
                "name": "reference_period",
                "logicalType": "string",
                "logicalTypeOptions": {"pattern": PERIOD_PATTERN},
                "primaryKey": True,
                "primaryKeyPosition": 1,
                "required": True,
                "description": "The month the value refers to, as YYYY-MM.",
            },
            {
                "name": "version",
                "logicalType": "integer",
                "logicalTypeOptions": {"minimum": 1},
                "primaryKey": True,
                "primaryKeyPosition": 2,
                "required": True,
                "description": "The revision of the period, counted from 1.",
            },
            {
                "name": "value",
                "logicalType": "number",
                "required": True,
                "description": "The value of the period at this revision.",
            },
        ],
    }


def contract(
    *,
    base: str,
    identifier: str,
    is_product: bool,
    metadata: BaseDataMetadata | DataProductMetadata,
) -> dict[str, Any]:
    """The asset's ODCS contract, from its latest version's metadata."""
    business = metadata.business
    document: dict[str, Any] = {
        "apiVersion": API_VERSION,
        "kind": "DataContract",
        "id": contract_uri(base, identifier, is_product=is_product),
        "version": CONTRACT_VERSION,
        "name": identifier,
        "status": "active",
        "domain": business.domain,
        "description": {"purpose": business.description},
        "team": {"name": metadata.governance.owner_domain},
        "schema": [_schema(identifier)],
        "slaProperties": [
            {
                "property": "frequency",
                "value": FREQUENCY_MAP[metadata.operational.update_frequency],
            }
        ],
        "authoritativeDefinitions": [
            {
                "type": "canonicalUrl",
                "url": series_uri(base, identifier, is_product=is_product),
                "description": (
                    "The DCAT 3 description of every version, with its access rights, "
                    "applicable laws and validity."
                ),
            }
        ],
    }
    if business.semantic_tags:
        document["tags"] = list(business.semantic_tags)
    return document
