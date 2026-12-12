"""Verify that every published standard document is actually valid RDF.

Publishing JSON-LD that no conformant parser can read would make the
interoperability claim hollow, so this script checks it with an *independent*
implementation (rdflib) rather than trusting the serializer that produced it.

It also runs a SPARQL query over the published PROV graph, which is the real
test of the dissertation's traceability claim: an external consumer, holding
nothing but the HTTP response, must be able to answer "which exact upstream
versions, read at which instants, under which rule version, and triggered by
what, produced this value?"

Run with the stack up:  ``uv run python scripts/validate_standards.py``
"""

from __future__ import annotations

import sys
import urllib.error
import urllib.request

from rdflib import Graph
from rdflib.query import ResultRow

CATALOG = "http://localhost:8001"

#: Every endpoint that claims to publish a standard serialization.
ENDPOINTS: tuple[str, ...] = (
    "/context.jsonld",
    "/catalog",
    "/base-data/base_industrial_production/dcat",
    "/base-data/base_industrial_production/periods/2026-01/dcat",
    "/base-data/base_industrial_production/periods/2026-01/versions/1/dcat",
    "/base-data/base_industrial_production/prov",
    "/base-data/base_services_revenue/dcat",
    "/base-data/base_services_revenue/prov",
    "/data-products/monthly_gdp/dcat",
    "/data-products/monthly_gdp/periods/2026-01/dcat",
    "/data-products/monthly_gdp/periods/2026-01/versions/1/dcat",
    "/data-products/monthly_gdp/periods/2026-01/versions/1/prov",
    "/data-products/monthly_gdp/prov",
    "/data-products/monthly_gdp/definition",
    "/data-products/monthly_gdp/cube",
    "/data-products/monthly_gdp?profile=jsonld",
)

#: The traceability question, as a query an external auditor could run.
PROVENANCE_QUERY = """
PREFIX prov: <http://www.w3.org/ns/prov#>
PREFIX dcat: <http://www.w3.org/ns/dcat#>
SELECT ?used ?version ?at ?plan ?trigger WHERE {
    ?activity prov:qualifiedAssociation/prov:hadPlan ?plan ;
              prov:wasStartedBy ?trigger ;
              prov:qualifiedUsage ?usage .
    ?usage prov:entity ?used ;
           prov:atTime ?at ;
           dcat:version ?version .
} ORDER BY ?used
"""


def _fetch(path: str) -> str:
    with urllib.request.urlopen(f"{CATALOG}{path}", timeout=15) as response:
        return str(response.read().decode())


def main() -> int:
    print(f"Validating published standard documents against {CATALOG}\n")
    total = 0
    failures: list[str] = []

    for endpoint in ENDPOINTS:
        try:
            graph = Graph()
            graph.parse(data=_fetch(endpoint), format="json-ld")
        except (urllib.error.URLError, ValueError, SyntaxError) as exc:
            failures.append(f"{endpoint}: {type(exc).__name__}: {exc}")
            print(f"  FAIL           {endpoint}")
            continue
        total += len(graph)
        # A context document legitimately yields no triples; everything else
        # producing zero would mean the payload is unreadable to consumers.
        marker = "  " if len(graph) or endpoint.endswith("context.jsonld") else "! "
        if marker == "! ":
            failures.append(f"{endpoint}: parsed but produced 0 triples")
        print(f"{marker}{len(graph):5d} triples  {endpoint}")

    print(f"\n  Total: {total} triples parsed by an independent RDF implementation.")

    print("\nSPARQL over the published PROV-O graph (the auditor's question):")
    graph = Graph()
    graph.parse(data=_fetch("/data-products/monthly_gdp/prov"), format="json-ld")
    # A SELECT query yields only ResultRow; the isinstance narrows rdflib's wider union.
    rows = [row for row in graph.query(PROVENANCE_QUERY) if isinstance(row, ResultRow)]
    if not rows:
        failures.append("PROV query returned no rows")
        print("  FAIL: no provenance rows returned")
    for row in rows:
        asset = str(row.used).rsplit("/base-data/", 1)[-1]
        print(f"  used {asset} (v{row.version}) read at {str(row.at)[11:23]}")
        print(f"       plan    : {str(row.plan).rsplit('/plans/', 1)[-1]}")
        print(f"       started : {str(row.trigger).rsplit('/events/', 1)[-1]}")

    if failures:
        print("\nFAILURES:")
        for failure in failures:
            print(f"  - {failure}")
        return 1
    print("\nAll published documents are valid RDF and fully queryable.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
