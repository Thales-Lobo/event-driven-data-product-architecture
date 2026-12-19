"""The publication plane's HTTP routes, in-process against real Postgres (#119).

The end-to-end tests reach the catalog through its container, which coverage cannot
measure, and they check what a scenario needs rather than what each route promises. These
tests call the same FastAPI app in-process, over httpx's ASGI transport, against the
period-keyed history of ``conftest.history``, and check what a client relies on:

- the media type: a JSON-LD document is ``application/ld+json``, which the JSON-LD
  specification registers and conformant consumers look for;
- the status: an unknown asset, an empty period and an unwritten version are 404s, never
  a 200 with an empty or a neighbouring answer;
- the version a path resolves to: the latest period, not the latest write.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import httpx
import pytest
from jsonschema import Draft201909Validator
from prometheus_client import CONTENT_TYPE_LATEST
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import col

from datamesh.adapters.standards.json_schema import (
    SCHEMAS,
    UnknownSchemaError,
    schema_id,
)
from datamesh.catalog.main import app
from datamesh.infrastructure.database import get_session
from datamesh.infrastructure.models import BaseDataRecord

from .conftest import FEB, GDP, JAN, I, S, SessionFactory

LD_JSON = "application/ld+json"
JSON = "application/json"

B = f"/base-data/{I}"
P = f"/data-products/{GDP}"

#: Every route that publishes a standard document, at every level it is served.
STANDARDS = [
    "/context.jsonld",
    "/catalog",
    f"{B}/dcat",
    f"{B}/periods/{JAN}/dcat",
    f"{B}/periods/{JAN}/versions/1/dcat",
    f"{B}/prov",
    f"{B}/periods/{JAN}/versions/1/prov",
    f"{B}/schema-org",
    f"{B}?profile=jsonld",
    f"{B}/periods/{JAN}?profile=jsonld",
    f"{B}/periods/{JAN}/versions/1?profile=jsonld",
    f"{P}/dcat",
    f"{P}/periods/{JAN}/dcat",
    f"{P}/periods/{JAN}/versions/1/dcat",
    f"{P}/prov",
    f"{P}/periods/{JAN}/versions/1/prov",
    f"{P}/schema-org",
    f"{P}/definition",
    f"{P}/cube",
    f"{P}/openlineage",
    f"{P}?profile=jsonld",
    f"{P}/periods/{JAN}?profile=jsonld",
    f"{P}/periods/{JAN}/versions/1?profile=jsonld",
]

#: Every route that serves the platform's own JSON.
NATIVE = [
    "/health",
    "/base-data",
    "/data-products",
    B,
    f"{B}/versions",
    f"{B}/periods/{JAN}",
    f"{B}/periods/{JAN}/versions/1",
    P,
    f"{P}/history",
    f"{P}/periods/{JAN}",
    f"{P}/periods/{JAN}/versions/1",
]

#: Every asset's data contract (ODCS, #26), as plain JSON: the standard is not JSON-LD.
CONTRACTS = [f"{B}/odcs", f"{P}/odcs"]
#: Bitol's schemas, pinned by ``scripts/pin_bitol_schemas.py``.
BITOL = Path(__file__).parents[1] / "unit" / "bitol_schemas"
#: Bitol's schema, pinned by ``scripts/pin_bitol_schemas.py``.
ODCS_SCHEMA = (
    Path(__file__).parents[1]
    / "unit"
    / "bitol_schemas"
    / "odcs-json-schema-v3.2.0-20261029.json"
)

NO_BASE_DATA = "Base data not found."
NO_PRODUCT = "Data product not yet computed."

#: What is absent, by the route that resolves it, and the reason the 404 gives.
ABSENT = {
    # An asset that was never ingested, on every route that resolves one.
    **{
        f"/base-data/unknown{rest}": NO_BASE_DATA
        for rest in (
            "",
            "/versions",
            "/dcat",
            "/odcs",
            "/prov",
            "/schema-org",
            f"/periods/{JAN}",
            f"/periods/{JAN}/dcat",
            f"/periods/{JAN}/versions/1",
            f"/periods/{JAN}/versions/1/dcat",
            f"/periods/{JAN}/versions/1/prov",
        )
    },
    **{
        f"/data-products/unknown{rest}": NO_PRODUCT
        for rest in (
            "",
            "/history",
            "/dcat",
            "/odcs",
            "/prov",
            "/schema-org",
            "/openlineage",
            "/cube",
            f"/periods/{JAN}",
            f"/periods/{JAN}/dcat",
            f"/periods/{JAN}/versions/1",
            f"/periods/{JAN}/versions/1/dcat",
            f"/periods/{JAN}/versions/1/prov",
        )
    },
    "/data-products/unknown/definition": "Product definition not found.",
    "/data-products/unknown/odps": "Product definition not found.",
    # A period with nothing in it: not the nearest period's data.
    f"{B}/periods/2025-12": NO_BASE_DATA,
    f"{B}/periods/2025-12/dcat": NO_BASE_DATA,
    f"{B}/periods/2025-12/versions/1": NO_BASE_DATA,
    f"{P}/periods/2025-12": NO_PRODUCT,
    f"{P}/periods/2025-12/dcat": NO_PRODUCT,
    f"{P}/periods/2025-12/versions/1": NO_PRODUCT,
    # A revision not written yet: not the latest one. January has two, February one.
    f"{B}/periods/{JAN}/versions/3": NO_BASE_DATA,
    f"{B}/periods/{JAN}/versions/3/dcat": NO_BASE_DATA,
    f"{B}/periods/{JAN}/versions/3/prov": NO_BASE_DATA,
    f"{P}/periods/{FEB}/versions/2": NO_PRODUCT,
    f"{P}/periods/{FEB}/versions/2/dcat": NO_PRODUCT,
    f"{P}/periods/{FEB}/versions/2/prov": NO_PRODUCT,
}


@pytest.fixture
async def client(session_factory: SessionFactory) -> AsyncIterator[httpx.AsyncClient]:
    """The catalog app, in-process, reading the test database.

    The transport does not run the app's lifespan; ``session_factory`` has already
    created the schema, and no route here reads the consumption views.
    """

    async def session() -> AsyncIterator[AsyncSession]:
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = session
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://catalog.test"
        ) as client:
            yield client
    finally:
        app.dependency_overrides.clear()


async def _served(client: httpx.AsyncClient, path: str) -> tuple[int, str]:
    response = await client.get(path)
    return response.status_code, response.headers["content-type"].split(";")[0]


async def _get(client: httpx.AsyncClient, path: str) -> Any:
    response = await client.get(path)
    assert response.status_code == 200, (path, response.text)
    return response.json()


@pytest.mark.usefixtures("history")
async def test_every_standard_document_is_served_as_json_ld(
    client: httpx.AsyncClient,
) -> None:
    served = {path: await _served(client, path) for path in STANDARDS}
    assert served == dict.fromkeys(STANDARDS, (200, LD_JSON))


@pytest.mark.usefixtures("history")
async def test_the_native_representation_is_plain_json(
    client: httpx.AsyncClient,
) -> None:
    served = {path: await _served(client, path) for path in NATIVE}
    assert served == dict.fromkeys(NATIVE, (200, JSON))

    metrics = await client.get("/metrics")
    assert metrics.status_code == 200
    assert metrics.headers["content-type"] == CONTENT_TYPE_LATEST


@pytest.mark.usefixtures("history")
async def test_what_was_never_written_is_a_404(client: httpx.AsyncClient) -> None:
    answered = {}
    for path in ABSENT:
        response = await client.get(path)
        answered[path] = (response.status_code, response.json().get("detail"))
    assert answered == {path: (404, detail) for path, detail in ABSENT.items()}


@pytest.mark.usefixtures("history")
async def test_each_observation_of_the_cube_resolves_to_the_revision_it_shows(
    client: httpx.AsyncClient,
) -> None:
    # ADR 0009's amendment: a downloaded cube names the version behind every value, and
    # that version resolves here, so a citation of the cube survives a later revision.
    cube = await _get(client, f"{P}/cube")
    shown = {}
    for node in cube["@graph"]:
        if node.get("@type") != "qb:Observation":
            continue
        source = await _get(client, urlsplit(node["prov:wasDerivedFrom"]["@id"]).path)
        period = node["sdmx-dimension:refPeriod"]["@value"]
        assert source["reference_period"] == period
        assert source["value"] == node["sdmx-measure:obsValue"]["@value"]
        shown[period] = source["version"]
    # January was corrected after February was computed: its one observation is v2.
    assert shown == {JAN: 2, FEB: 1}


@pytest.mark.usefixtures("history")
async def test_each_path_resolves_the_version_it_names(
    client: httpx.AsyncClient,
) -> None:
    async def key(path: str) -> tuple[str, int, float]:
        body = await _get(client, path)
        return body["reference_period"], body["version"], body["value"]

    # January's correction was written last; February is still the current reading.
    assert await key(B) == (FEB, 1, 121.7)
    assert await key(f"{B}/periods/{JAN}") == (JAN, 2, 113.0)
    # A version is immutable: the correction did not change v1.
    assert await key(f"{B}/periods/{JAN}/versions/1") == (JAN, 1, 112.5)
    assert [
        (v["reference_period"], v["version"]) for v in await _get(client, f"{B}/versions")
    ] == [(JAN, 1), (JAN, 2), (FEB, 1)]

    assert await key(P) == (FEB, 1, 259.94)
    assert await key(f"{P}/periods/{JAN}/versions/1") == (JAN, 1, 249.48)
    corrected = await _get(client, f"{P}/periods/{JAN}")
    assert (corrected["version"], corrected["value"]) == (2, 249.68)
    # The correction names the revised input and the input it did not revise.
    assert sorted(
        (e["base_data_id"], e["reference_period"], e["version"])
        for e in corrected["composition_lineage"]
    ) == [(I, JAN, 2), (S, JAN, 1)]
    assert [
        (h["reference_period"], h["version"], h["triggered_by"])
        for h in await _get(client, f"{P}/history")
    ] == [(JAN, 1, S), (JAN, 2, I), (FEB, 1, I)]


@pytest.mark.usefixtures("history")
async def test_discovery_lists_every_asset_at_its_latest_period(
    client: httpx.AsyncClient,
) -> None:
    assets = (await _get(client, "/base-data"))["assets"]
    products = (await _get(client, "/data-products"))["products"]
    assert {(a["asset_id"], a["latest_reference_period"]) for a in assets} == {
        (I, FEB),
        (S, FEB),
    }
    assert [(p["asset_id"], p["latest_reference_period"]) for p in products] == [
        (GDP, FEB)
    ]


@pytest.mark.usefixtures("history")
@pytest.mark.parametrize(
    "path", [B, f"{B}/periods/{JAN}", f"{P}/periods/{JAN}/versions/2"]
)
async def test_the_json_ld_profile_is_the_native_payload_plus_its_context(
    client: httpx.AsyncClient, path: str
) -> None:
    # The dissertation's claim made executable: the standard is adopted by declaring
    # what the existing keys mean, so no native key is renamed, dropped or changed.
    native = await _get(client, path)
    annotated = await _get(client, f"{path}?profile=jsonld")

    assert {k: v for k, v in annotated.items() if not k.startswith("@")} == native
    assert set(annotated) - set(native) == {"@context", "@id", "@type"}
    # The @id is the version the path resolved to, not the path that was asked for.
    version = f"/periods/{native['reference_period']}/versions/{native['version']}"
    assert annotated["@id"].endswith(path.split("/periods/")[0] + version)


@pytest.mark.usefixtures("history")
async def test_an_unknown_profile_is_rejected(client: httpx.AsyncClient) -> None:
    response = await client.get(f"{B}?profile=xml")
    assert response.status_code == 422


@pytest.mark.usefixtures("history")
async def test_a_record_from_a_newer_writer_is_read_openly(
    client: httpx.AsyncClient, session_factory: SessionFactory
) -> None:
    # ADR 0005: the catalog reads what another plane wrote, so a member added by a newer
    # writer is discarded, never a 500. What it knows is still validated and published.
    newer = "base_from_a_newer_writer"
    async with session_factory() as session:
        [original] = (
            await session.execute(
                select(BaseDataRecord).where(
                    col(BaseDataRecord.base_data_id) == I,
                    col(BaseDataRecord.reference_period) == JAN,
                    col(BaseDataRecord.version) == 1,
                )
            )
        ).scalars()
        metadata = {
            **original.asset_metadata,
            "lineage_hint": "added by a newer writer",
            "technical": {**original.asset_metadata["technical"], "checksum": "sha256:0"},
        }
        session.add(
            BaseDataRecord(
                base_data_id=newer,
                reference_period=JAN,
                version=1,
                value=original.value,
                asset_metadata=metadata,
                metadata_schema=original.metadata_schema,
                created_at=original.created_at,
            )
        )
        await session.commit()

    path = f"/base-data/{newer}/periods/{JAN}/versions/1"
    served = await _get(client, path)
    original_served = await _get(client, f"{B}/periods/{JAN}/versions/1")
    assert served["metadata"] == original_served["metadata"]
    assert "lineage_hint" not in served["metadata"]
    assert "checksum" not in served["metadata"]["technical"]
    assert (await client.get(f"{path}/dcat")).status_code == 200


@pytest.mark.usefixtures("history")
async def test_a_record_of_a_major_the_catalog_does_not_read_is_refused(
    client: httpx.AsyncClient, session_factory: SessionFactory
) -> None:
    # ADR 0005, decision 5: the record names its schema, and the catalog refuses another
    # major before reading a member, even one whose metadata it could still parse.
    # Unhandled, as docs/SPEC.md's refusal table says, until #179.
    later = SCHEMAS["BaseDataMetadata"].major + 1
    newer = "base_from_a_later_major"
    async with session_factory() as session:
        [original] = (
            await session.execute(
                select(BaseDataRecord).where(
                    col(BaseDataRecord.base_data_id) == I,
                    col(BaseDataRecord.reference_period) == JAN,
                    col(BaseDataRecord.version) == 1,
                )
            )
        ).scalars()
        session.add(
            BaseDataRecord(
                base_data_id=newer,
                reference_period=JAN,
                version=1,
                value=original.value,
                asset_metadata=original.asset_metadata,
                metadata_schema=schema_id("BaseDataMetadata", f"{later}.0.0"),
                created_at=original.created_at,
            )
        )
        await session.commit()

    with pytest.raises(UnknownSchemaError, match="this reader knows major"):
        await client.get(f"/base-data/{newer}/periods/{JAN}/versions/1")


@pytest.mark.usefixtures("history")
async def test_a_products_descriptors_read_its_definition_and_its_inputs(
    client: httpx.AsyncClient,
) -> None:
    # ADR 0007, decision 6: the route reads beyond the version. Completeness is measured
    # against the product's definition, and validity ends with the earliest-ending input,
    # as each input's own published interval states it.
    product = await _get(client, f"{P}/periods/{JAN}/versions/2/dcat")
    ends = [
        (await _get(client, f"{urlsplit(source['@id']).path}/dcat"))["dct:valid"]
        for source in product["prov:wasDerivedFrom"]
    ]
    start, end = product["dct:valid"].split("/")
    assert len(ends) == 2
    assert datetime.fromisoformat(end) == min(
        datetime.fromisoformat(interval.split("/")[1]) for interval in ends
    )
    assert datetime.fromisoformat(start) < datetime.fromisoformat(end)
    [completeness] = [
        measurement["dqv:value"]
        for measurement in product["dqv:hasQualityMeasurement"]
        if measurement["dqv:isMeasurementOf"]["@id"] == "edp:completenessMetric"
    ]
    assert completeness == 1.0


@pytest.mark.usefixtures("history")
async def test_each_assets_contract_is_valid_odcs_served_where_its_id_says(
    client: httpx.AsyncClient,
) -> None:
    validator = Draft201909Validator(json.loads(ODCS_SCHEMA.read_text(encoding="utf-8")))
    for path in CONTRACTS:
        assert await _served(client, path) == (200, JSON), path
        contract = await _get(client, path)
        assert [e.message for e in validator.iter_errors(contract)] == [], path
        # A port that names this contract can be followed to it (#26).
        assert urlsplit(contract["id"]).path == path


@pytest.mark.usefixtures("history")
async def test_every_port_of_a_product_leads_to_the_contract_it_names(
    client: httpx.AsyncClient,
) -> None:
    # The dependency map of #26: from the product's ODPS document, each port's contract id
    # is followed on the catalog, with nothing but HTTP, to the contract that carries it.
    schema = json.loads(
        (BITOL / "odps-json-schema-v1.1.0.json").read_text(encoding="utf-8")
    )
    assert await _served(client, f"{P}/odps") == (200, JSON)
    document = await _get(client, f"{P}/odps")
    assert [e.message for e in Draft201909Validator(schema).iter_errors(document)] == []
    assert urlsplit(document["id"]).path == f"{P}/odps"
    ports = document["inputPorts"] + document["outputPorts"]
    assert {port["name"] for port in ports} == {I, S, GDP}
    for port in ports:
        contract = await _get(client, urlsplit(port["contractId"]).path)
        assert contract["id"] == port["contractId"]
        assert contract["name"] == port["name"]
