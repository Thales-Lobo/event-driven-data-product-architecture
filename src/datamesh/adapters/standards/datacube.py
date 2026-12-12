"""W3C RDF Data Cube projection of a Data Product's series (ADR 0009).

DCAT already publishes every period and every revision (``dcat.py``). This is the view
a statistical reader expects instead: the series as it stands, one value per period, in
the SDMX content-oriented concepts that statistical agencies share.

- **One observation per period, at its current revision** (decision 1). The Data Cube
  vocabulary forbids two observations with the same dimension values (IC-12) and says
  nothing about revisions, so a period has one value here: its latest revision, the one
  DCAT marks ``dcat:hasCurrentVersion``. A naive reader charting the observations then
  counts no period twice.
- **Each observation names the version it shows** (decision 1, and the amendment the
  maintainer required on approval). The cube is latest-wins, the shape that F-001's
  first instance showed for products. That shape is safe here only because each
  observation links to its immutable revision with ``prov:wasDerivedFrom``. A cube
  downloaded today still says which version every value came from after a revision
  lands, and that version resolves on the catalog.
- **Nothing minted** (decision 2). The structure has one dimension,
  ``sdmx-dimension:refPeriod``, and one measure, ``sdmx-measure:obsValue``, used
  directly. A period is an ``xsd:gYearMonth`` (the key is ISO 8601 ``YYYY-MM``,
  already one), and a value an ``xsd:double``.
- **No unit of measure** until a product definition declares one (decision 4, #176).

The Recommendation's integrity constraints, run as SPARQL over this projection, are
the check that it is a well-formed cube (``tests/unit/test_datacube.py``).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from datamesh.adapters.standards import identity
from datamesh.adapters.standards.dcat import publisher
from datamesh.adapters.standards.namespaces import PREFIXES


def current_revisions(
    versions: Iterable[Mapping[str, Any]],
) -> list[Mapping[str, Any]]:
    """Each period's latest revision, one per period, in period order.

    ``versions`` are revisions with ``reference_period`` and ``version``. A correction
    of January is written after February, so the order of writes is not consulted.
    """
    latest: dict[str, Mapping[str, Any]] = {}
    for revision in versions:
        held = latest.get(revision["reference_period"])
        if held is None or revision["version"] > held["version"]:
            latest[revision["reference_period"]] = revision
    return [latest[period] for period in sorted(latest)]


def data_set(
    *,
    base: str,
    product_id: str,
    owner_domain: str,
    versions: Iterable[Mapping[str, Any]],
) -> dict[str, Any]:
    """Project a product's series as one ``qb:DataSet`` with its structure.

    ``versions`` are every revision of the product, each with ``reference_period``,
    ``version`` and ``value``.
    """
    cube = identity.product_cube_uri(base, product_id)
    structure = f"{cube}#structure"
    observations = [
        {
            "@id": f"{cube}#{revision['reference_period']}",
            "@type": "qb:Observation",
            "qb:dataSet": {"@id": cube},
            "sdmx-dimension:refPeriod": {
                "@value": revision["reference_period"],
                "@type": "xsd:gYearMonth",
            },
            "sdmx-measure:obsValue": {
                "@value": float(revision["value"]),
                "@type": "xsd:double",
            },
            "prov:wasDerivedFrom": {
                "@id": identity.product_version_uri(
                    base, product_id, revision["reference_period"], revision["version"]
                )
            },
        }
        for revision in current_revisions(versions)
    ]
    # One graph, the default one: an @id beside @graph would make it a named graph,
    # which a plain-Graph consumer reads as empty.
    return {
        "@context": {**PREFIXES},
        "@graph": [
            {
                "@id": cube,
                "@type": "qb:DataSet",
                # The Recommendation's section 9 asks for these. The rest of what it
                # lists, DCAT already states of the series this cube distributes.
                "dct:title": product_id,
                "dct:publisher": publisher(base, owner_domain),
                "qb:structure": {"@id": structure},
            },
            {
                "@id": structure,
                "@type": "qb:DataStructureDefinition",
                "qb:component": [
                    {
                        "@id": f"{cube}#refPeriod",
                        "@type": "qb:ComponentSpecification",
                        "qb:dimension": {"@id": "sdmx-dimension:refPeriod"},
                        "qb:order": 1,
                    },
                    {
                        "@id": f"{cube}#obsValue",
                        "@type": "qb:ComponentSpecification",
                        "qb:measure": {"@id": "sdmx-measure:obsValue"},
                    },
                ],
            },
            *observations,
        ],
    }
