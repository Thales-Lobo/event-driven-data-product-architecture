"""End-to-end demo driver.

Sequentially triggers the heterogeneous connectors through the ingestion API and
prints the resulting GDP after the orchestrator reacts, then shows the same facts
re-served through established metadata standards. Run from the host once the
stack is up: ``uv run python scripts/trigger_demo.py``.

Note the two different base URLs: writes go to the ingestion container, reads to
the catalog container. That the demo cannot use one address for both is the
point -- the planes are genuinely separate processes.
"""

from __future__ import annotations

import time

import httpx

INGESTION = "http://localhost:8000"
CATALOG = "http://localhost:8001"
MARQUEZ = "http://localhost:5000"


def _ingest(connector: str) -> None:
    resp = httpx.post(f"{INGESTION}/ingest/{connector}", timeout=30)
    resp.raise_for_status()
    event = resp.json()
    # The event names the version written, not its value (§4.6).
    print(
        f"  ingested {event['base_data_id']} {event['reference_period']} "
        f"v{event['version']}"
    )


def _print_gdp(label: str, period: str = "2026-01") -> None:
    # One period's current value, not the product's latest: once February has a GDP,
    # the latest is February's, and the story here is January's.
    resp = httpx.get(f"{CATALOG}/data-products/monthly_gdp/periods/{period}", timeout=30)
    if resp.status_code == 404:
        print(f"  [{label}] no GDP for {period}")
        return
    data = resp.json()
    lineage = ", ".join(
        f"{e['base_data_id']}@{e['reference_period']}/v{e['version']}"
        for e in data["composition_lineage"]
    )
    print(
        f"  [{label}] GDP {data['reference_period']} v{data['version']} = "
        f"{data['value']}  (lineage: {lineage})"
    )


def _print_standards() -> None:
    """Show the same version described through each published standard."""
    jsonld = httpx.get(
        f"{CATALOG}/data-products/monthly_gdp", params={"profile": "jsonld"}, timeout=30
    ).json()
    print(f"  JSON-LD    @id      : {jsonld['@id']}")
    print(f"             @type    : {', '.join(jsonld['@type'])}")
    # The proof that nothing was reshaped: the native keys are all still there.
    native = httpx.get(f"{CATALOG}/data-products/monthly_gdp", timeout=30).json()
    added = set(jsonld) - set(native)
    print(f"             keys added to the native payload: {sorted(added)}")

    dcat = httpx.get(f"{CATALOG}/data-products/monthly_gdp/dcat", timeout=30).json()
    print(
        f"  DCAT 3     series   : {dcat['@type']} of {dcat['edp:periodCount']} "
        f"period(s), {dcat['edp:versionCount']} version(s) in all"
    )

    prov = httpx.get(f"{CATALOG}/data-products/monthly_gdp/prov", timeout=30).json()
    activity = next(
        n for n in prov["@graph"] if "provone:Execution" in n.get("@type", [])
    )
    used = [
        u["prov:entity"]["@id"].split("/base-data/", 1)[-1]
        for u in activity["prov:qualifiedUsage"]
    ]
    print(f"  PROV-O     activity : {activity['@id'].split('/runs/', 1)[-1]}")
    print(f"             used     : {', '.join(used)}")
    plan = activity["prov:qualifiedAssociation"]["prov:hadPlan"]["@id"]
    print(f"             hadPlan  : {plan}")
    started_by = activity.get("prov:wasStartedBy", {}).get("@id", "n/a")
    print(f"             startedBy: {started_by}")

    ol = httpx.get(f"{CATALOG}/data-products/monthly_gdp/openlineage", timeout=30).json()
    print(f"  OpenLineage job     : {ol['job']['namespace']}/{ol['job']['name']}")
    print(f"             runId    : {ol['run']['runId']}")


def _print_marquez() -> None:
    """Confirm the orchestrator's lineage actually reached the Marquez backend."""
    try:
        jobs = httpx.get(f"{MARQUEZ}/api/v1/namespaces/datamesh/jobs", timeout=10).json()
        for job in jobs.get("jobs", []):
            inputs = ", ".join(d["name"] for d in job.get("inputs", []))
            outputs = ", ".join(d["name"] for d in job.get("outputs", []))
            print(f"  {job['name']}: [{inputs}] -> [{outputs}]")
    except httpx.HTTPError as exc:
        print(f"  Marquez unreachable ({exc}); lineage emission is fail-open by design.")


def main() -> None:
    # The order of the qualification's evaluation scenario (§5.3), which the end-to-end
    # test and docs/WALKTHROUGH.md follow too.
    print("1) Ingest industrial production (CSV) + services revenue (TXT)")
    _ingest("csv_industrial")
    _ingest("txt_services")
    time.sleep(2)  # allow the orchestrator to react
    _print_gdp("after first ingest")

    print("\n2) February industrial production, with no February services revenue yet")
    _ingest("api_industrial")
    time.sleep(2)
    _print_gdp("after February", "2026-02")
    print("  (a period missing an input is skipped, never mixed with another; ADR 0003)")
    _print_gdp("January, untouched")

    print("\n3) A revised January figure arrives via the mock API -> auto recalculation")
    _ingest("api_industrial_revision")
    time.sleep(2)
    _print_gdp("after the revision")

    print("\n4) Full auditable history of the GDP indicator")
    hist = httpx.get(f"{CATALOG}/data-products/monthly_gdp/history", timeout=30).json()
    for row in hist:
        trigger = row.get("triggered_by") or "-"
        print(
            f"  {row['reference_period']} v{row['version']} = {row['value']} "
            f"@ {row['created_at']} (trigger: {trigger})"
        )

    print("\n5) The same version, described in established standards")
    _print_standards()

    print("\n6) Lineage as received by Marquez (OpenLineage backend)")
    _print_marquez()


if __name__ == "__main__":
    main()
