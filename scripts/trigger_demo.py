"""End-to-end demo driver.

Sequentially triggers the heterogeneous connectors through the ingestion API and
prints the resulting GDP after the orchestrator reacts, then shows the same facts
re-served through established metadata standards. Run from the host once the
stack is up: ``uv run python scripts/trigger_demo.py``.

Note the two different base URLs: writes go to the ingestion container, reads to
the catalog container. That the demo cannot use one address for both is the
point -- the planes are genuinely separate processes.

The demo waits for the control plane the way any consumer of it would: it reads
``data_product.recalculated`` and goes on once the version it caused is announced,
never after a fixed sleep (CONTRIBUTING.md, "Waiting").
"""

from __future__ import annotations

import asyncio
import os
from typing import Any

import httpx
from aiokafka import AIOKafkaConsumer, TopicPartition

from datamesh.adapters.standards.cloudevents import parse
from datamesh.config import Settings
from datamesh.domain.events import DataProductRecalculatedEvent
from datamesh.infrastructure.kafka_topology import declared_topics

INGESTION = "http://localhost:8000"
CATALOG = "http://localhost:8001"
MARQUEZ = "http://localhost:5000"
#: The broker's listener for clients outside Compose (docker-compose.yml).
KAFKA = os.environ.get("KAFKA_BOOTSTRAP_SERVERS", "localhost:29092")
PRODUCT = "monthly_gdp"
#: How long the control plane may take to announce a recalculation.
REACTION_TIMEOUT = 30.0

#: A Base Data version's key: (base_data_id, reference_period, version).
Key = tuple[str, str, int]


class Recalculations:
    """The control plane's announcements, read from the moment the demo starts.

    An observer, not part of the pipeline: no consumer group, so it commits nothing and
    takes no partition from the orchestrator. ``start`` fixes every partition's position
    at its end before it returns, so nothing announced afterwards can be missed. The
    topic exists from startup: the topology is declared, not auto-created.
    """

    def __init__(self) -> None:
        settings = Settings()
        self._topic = next(
            spec
            for spec in declared_topics(settings)
            if spec.name == settings.topic_data_product_recalculated
        )
        self._consumer = AIOKafkaConsumer(
            bootstrap_servers=KAFKA, enable_auto_commit=False
        )

    async def start(self) -> None:
        await self._consumer.start()
        partitions = [
            TopicPartition(self._topic.name, partition)
            for partition in range(self._topic.partitions)
        ]
        self._consumer.assign(partitions)
        await self._consumer.seek_to_end(*partitions)
        for partition in partitions:
            await self._consumer.position(partition)

    async def stop(self) -> None:
        await self._consumer.stop()

    async def composing(self, period: str, reading: Key) -> dict[str, Any]:
        """The first version of the product's ``period`` announced with ``reading`` in its
        lineage. A version announced without it was caused by an earlier reading."""
        try:
            async with asyncio.timeout(REACTION_TIMEOUT):
                while True:
                    message = await self._consumer.getone()
                    event = parse(message.value, DataProductRecalculatedEvent)
                    if (event.product_id, event.reference_period) != (PRODUCT, period):
                        continue
                    version = _get(
                        f"/data-products/{PRODUCT}/periods/{period}"
                        f"/versions/{event.version}"
                    )
                    if reading in _lineage(version):
                        return version
        except TimeoutError:
            raise SystemExit(
                f"No {PRODUCT} {period} version composing {reading} was announced on"
                f" {self._topic.name} within {REACTION_TIMEOUT:.0f}s."
            ) from None


def _get(path: str) -> dict[str, Any]:
    resp = httpx.get(f"{CATALOG}{path}", timeout=30)
    resp.raise_for_status()
    data: dict[str, Any] = resp.json()
    return data


def _lineage(version: dict[str, Any]) -> list[Key]:
    return [
        (e["base_data_id"], e["reference_period"], e["version"])
        for e in version["composition_lineage"]
    ]


def _ingest(connector: str) -> Key:
    resp = httpx.post(f"{INGESTION}/ingest/{connector}", timeout=30)
    resp.raise_for_status()
    event = resp.json()
    # The event names the version written, not its value (§4.6).
    print(
        f"  ingested {event['base_data_id']} {event['reference_period']} "
        f"v{event['version']}"
    )
    return event["base_data_id"], event["reference_period"], event["version"]


def _print_gdp(label: str, period: str = "2026-01") -> None:
    # One period's current value, not the product's latest: once February has a GDP,
    # the latest is February's, and the story here is January's.
    resp = httpx.get(f"{CATALOG}/data-products/{PRODUCT}/periods/{period}", timeout=30)
    if resp.status_code == 404:
        print(f"  [{label}] no GDP for {period}")
        return
    _print_version(label, resp.json())


def _print_version(label: str, data: dict[str, Any]) -> None:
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


async def main() -> None:
    # The order of the qualification's evaluation scenario (§5.3), which the end-to-end
    # test and docs/WALKTHROUGH.md follow too.
    recalculations = Recalculations()
    await recalculations.start()
    try:
        await _scenario(recalculations)
    finally:
        await recalculations.stop()


async def _scenario(recalculations: Recalculations) -> None:
    print("1) Ingest industrial production (CSV) + services revenue (TXT)")
    _ingest("csv_industrial")
    services = _ingest("txt_services")
    product = await recalculations.composing("2026-01", services)
    _print_version("after first ingest", product)

    print("\n2) February industrial production, with no February services revenue yet")
    _ingest("api_industrial")
    print("  (nothing to wait for: a period missing an input is skipped, and a skip")
    print("   announces nothing; never a silent zero, never another period's input)")

    print("\n3) A revised January figure arrives via the mock API -> auto recalculation")
    revision = _ingest("api_industrial_revision")
    product = await recalculations.composing("2026-01", revision)
    _print_version("after the revision", product)
    # The revision has the February reading's key, so its partition: the orchestrator
    # handled February first, and its skip is settled now (ADR 0003).
    _print_gdp("February, handled before it", "2026-02")

    print("\n4) Full auditable history of the GDP indicator")
    hist = httpx.get(f"{CATALOG}/data-products/{PRODUCT}/history", timeout=30).json()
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
    asyncio.run(main())
