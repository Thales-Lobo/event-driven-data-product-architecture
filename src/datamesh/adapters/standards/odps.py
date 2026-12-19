"""Each product, in Bitol's Open Data Product Standard (ODPS) v1.1.0 (#26).

ADR 0007, decision 4: a product is described by ODPS, and each of its ports by the ODCS
contract that governs it (``odcs.py``). This module builds the product document from the
product's definition, the record the orchestrator executes, so the description cannot
drift from what runs, and it exists before the product is first computed.

- Each declared dependency is an input port whose ``contractId`` is that dependency's
  contract id, the URL the catalog serves it at. Following the ports from product to
  contract is the dependency map that §4.8's "Data Shop" needs, in a standard form.
  Dependencies are Base Data until products can depend on products (#38).
- The product's own versions are its one output port, governed by its own contract.
- ``version`` is left out. The standard recommends it, and nothing versions a definition
  yet: definitions are insert-only until #31. The rule and its version are named by the
  definition's ``prov:Plan``, linked as the transformation implementation.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Final

from datamesh.adapters.standards import odcs
from datamesh.domain.metadata import BusinessMetadata

#: The ODPS release every product document is written in (its ``apiVersion``).
API_VERSION: Final = "v1.1.0"


def document_uri(base: str, product_id: str) -> str:
    """The product document's id: the URL the catalog serves it at."""
    return f"{odcs.series_uri(base, product_id, is_product=True)}/odps"


def product(
    *,
    base: str,
    product_id: str,
    dependencies: Sequence[str],
    business: BusinessMetadata,
    owner_domain: str,
) -> dict[str, Any]:
    """The product's ODPS document, from its definition."""
    series = odcs.series_uri(base, product_id, is_product=True)
    document: dict[str, Any] = {
        "apiVersion": API_VERSION,
        "kind": "DataProduct",
        "id": document_uri(base, product_id),
        "name": product_id,
        "status": "active",
        "domain": business.domain,
        "description": {"purpose": business.description},
        "team": {"name": owner_domain},
        "inputPorts": [
            {
                "name": dependency,
                "version": odcs.CONTRACT_VERSION,
                "contractId": odcs.contract_uri(base, dependency, is_product=False),
            }
            for dependency in dependencies
        ],
        "outputPorts": [
            {
                "name": product_id,
                "description": "Every version of the product, by period and revision.",
                "version": odcs.CONTRACT_VERSION,
                "contractId": odcs.contract_uri(base, product_id, is_product=True),
            }
        ],
        "authoritativeDefinitions": [
            {"type": "canonicalUrl", "url": series},
            {
                "type": "transformationImplementation",
                "url": f"{series}/definition",
                "description": "The versioned rule and its declared inputs, as a Plan.",
            },
        ],
    }
    if business.semantic_tags:
        document["tags"] = list(business.semantic_tags)
    return document
