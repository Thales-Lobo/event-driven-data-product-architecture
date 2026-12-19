"""Catalog HTTP routes: discovery, audit, and standards publication.

Every endpoint here is read-only. Three families of representation are served
from the *same* persisted records, which is what guarantees they cannot drift:

``/...``                  the platform's native JSON (unchanged from before)
``/...?profile=jsonld``   that identical payload plus a ``@context``
``/...(/dcat|/prov|/schema-org)``  idiomatic standard projections

The middle one is the dissertation's argument made executable: interoperability
was obtained by *declaring* what the existing keys mean, not by reshaping the
domain model. Diffing the two responses shows the payload is byte-identical
apart from the added JSON-LD keys.

JSON-LD responses are served as ``application/ld+json``: the media type is part
of the standard, and generic ``application/json`` would make the document
invisible to conformant consumers.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy.ext.asyncio import AsyncSession

from datamesh.adapters.standards import (
    datacube,
    dcat,
    identity,
    odcs,
    odps,
    openlineage,
    prov,
)
from datamesh.adapters.standards.json_schema import read_open, read_record
from datamesh.adapters.standards.namespaces import json_ld_context
from datamesh.application.catalog_service import CatalogService
from datamesh.config import get_settings
from datamesh.domain.metadata import (
    BaseDataMetadata,
    BusinessMetadata,
    DataProductMetadata,
    GovernanceMetadata,
)
from datamesh.infrastructure import metrics
from datamesh.infrastructure.database import get_session
from datamesh.infrastructure.models import BaseDataRecord, DataProductRecord

router = APIRouter()
_service = CatalogService()

#: Media type mandated by the JSON-LD specification.
LD_JSON = "application/ld+json"

Profile = Literal["native", "jsonld"]
SessionDep = Annotated[AsyncSession, Depends(get_session)]


def _base() -> str:
    return get_settings().catalog_base_uri


def _ld(document: dict[str, Any]) -> JSONResponse:
    return JSONResponse(content=document, media_type=LD_JSON)


def _base_data_payload(record: BaseDataRecord) -> dict[str, Any]:
    """The native representation this platform has always returned.

    The metadata is what this catalog's model reads in the record (ADR 0005). Another
    plane wrote it, so a member a newer writer added is not published until the catalog
    knows it, and what it does know is validated before it is served.
    """
    metadata = read_record(BaseDataMetadata, record)
    return {
        "base_data_id": record.base_data_id,
        "reference_period": record.reference_period,
        "version": record.version,
        "value": record.value,
        "metadata": metadata.model_dump(mode="json"),
        "created_at": record.created_at.isoformat(),
    }


def _product_payload(record: DataProductRecord) -> dict[str, Any]:
    metadata = read_record(DataProductMetadata, record).model_dump(mode="json")
    return {
        "product_id": record.product_id,
        "reference_period": record.reference_period,
        "version": record.version,
        "value": record.value,
        "composition_lineage": metadata["composition_lineage"],
        "metadata": metadata,
        "created_at": record.created_at.isoformat(),
    }


def _series_member(record: BaseDataRecord | DataProductRecord) -> dict[str, Any]:
    """What ``dcat.dataset_series`` needs of each version: its key and its date."""
    return {
        "reference_period": record.reference_period,
        "version": record.version,
        "created_at": record.created_at,
    }


# --- System -------------------------------------------------------------------


@router.get("/health", tags=["system"])
async def health() -> dict[str, str]:
    """Liveness probe used by docker-compose healthchecks."""
    return {"status": "ok"}


@router.get("/metrics", tags=["system"], include_in_schema=False)
async def prometheus_metrics() -> Response:
    """Expose the platform's Prometheus metrics for scraping."""
    return Response(generate_latest(metrics.REGISTRY), media_type=CONTENT_TYPE_LATEST)


@router.get("/context.jsonld", tags=["standards"])
async def context() -> JSONResponse:
    """Serve the platform's JSON-LD ``@context`` as a dereferenceable document.

    Published standalone so consumers resolve our term definitions instead of
    hard-coding them -- the same practice DCAT-AP follows for its own profile.
    """
    return _ld({"@context": json_ld_context(_base())})


# --- Discovery ----------------------------------------------------------------


@router.get("/catalog", tags=["standards"])
async def dcat_catalog(session: SessionDep) -> JSONResponse:
    """The whole node as a DCAT 3 ``Catalog`` -- one document for a harvester.

    This is what a data portal (CKAN, data.europa.eu, dados.gov.br) would consume
    to index everything this Data Mesh node publishes.
    """
    base = _base()
    series: list[dict[str, Any]] = []

    for summary in await _service.list_base_data(session):
        versions = await _service.list_base_data_versions(session, summary.asset_id)
        series.append(
            dcat.dataset_series(
                base=base,
                identifier=summary.asset_id,
                is_product=False,
                description=summary.description,
                versions=[_series_member(r) for r in versions],
                embed_context=False,
            )
        )

    for summary in await _service.list_products(session):
        product_versions = await _service.list_product_versions(session, summary.asset_id)
        series.append(
            dcat.dataset_series(
                base=base,
                identifier=summary.asset_id,
                is_product=True,
                description=summary.description,
                versions=[_series_member(r) for r in product_versions],
                embed_context=False,
            )
        )

    return _ld(
        dcat.catalog(
            base=base, publisher=get_settings().catalog_publisher_name, series=series
        )
    )


@router.get("/base-data", tags=["catalog"])
async def list_base_data(session: SessionDep) -> dict[str, list[dict[str, Any]]]:
    """List every Base Data asset with its latest version."""
    return {"assets": [vars(s) for s in await _service.list_base_data(session)]}


@router.get("/data-products", tags=["catalog"])
async def list_products(session: SessionDep) -> dict[str, list[dict[str, Any]]]:
    """List every Data Product that has at least one computed version."""
    return {"products": [vars(s) for s in await _service.list_products(session)]}


# --- Base Data ----------------------------------------------------------------


# A version is ``(reference_period, version)`` (ADR 0003), so it is addressed as
# ``.../periods/{P}/versions/{v}``, which is also its URI; ``.../periods/{P}`` is the
# period itself, the DCAT dataset its revisions are versions of.
_BASE_DATA_PERIOD = "/base-data/{base_data_id}/periods/{reference_period}"
_BASE_DATA_VERSION = f"{_BASE_DATA_PERIOD}/versions/{{version}}"


def _base_data_representation(record: BaseDataRecord, profile: Profile) -> Any:
    payload = _base_data_payload(record)
    if profile == "native":
        return payload
    return _ld(
        dcat.annotate(
            payload,
            base=_base(),
            resource_uri=identity.base_data_version_uri(
                _base(), record.base_data_id, record.reference_period, record.version
            ),
            types=["dcat:Dataset", "prov:Entity"],
        )
    )


async def _require_base_data(
    session: AsyncSession,
    base_data_id: str,
    reference_period: str | None = None,
    version: int | None = None,
) -> BaseDataRecord:
    record = await _service.get_base_data(
        session, base_data_id, reference_period, version
    )
    if record is None:
        raise HTTPException(status_code=404, detail="Base data not found.")
    return record


@router.get("/base-data/{base_data_id}", tags=["catalog"])
async def get_base_data(
    base_data_id: str,
    session: SessionDep,
    profile: Annotated[Profile, Query(description="native | jsonld")] = "native",
) -> Any:
    """Latest revision of the latest period, natively or as annotated JSON-LD."""
    record = await _require_base_data(session, base_data_id)
    return _base_data_representation(record, profile)


@router.get("/base-data/{base_data_id}/versions", tags=["catalog"])
async def list_base_data_versions(
    base_data_id: str, session: SessionDep
) -> list[dict[str, Any]]:
    """Full immutable version history of a Base Data asset, by period then revision."""
    records = await _service.list_base_data_versions(session, base_data_id)
    if not records:
        raise HTTPException(status_code=404, detail="Base data not found.")
    return [_base_data_payload(r) for r in records]


@router.get(_BASE_DATA_PERIOD, tags=["catalog"])
async def get_base_data_period(
    base_data_id: str,
    reference_period: str,
    session: SessionDep,
    profile: Annotated[Profile, Query(description="native | jsonld")] = "native",
) -> Any:
    """The latest revision of one period of a Base Data asset."""
    record = await _require_base_data(session, base_data_id, reference_period)
    return _base_data_representation(record, profile)


@router.get(_BASE_DATA_VERSION, tags=["catalog"])
async def get_base_data_version(
    base_data_id: str,
    reference_period: str,
    version: int,
    session: SessionDep,
    profile: Annotated[Profile, Query(description="native | jsonld")] = "native",
) -> Any:
    """One specific, immutable Base Data version -- the citable unit for an audit."""
    record = await _require_base_data(session, base_data_id, reference_period, version)
    return _base_data_representation(record, profile)


@router.get("/base-data/{base_data_id}/dcat", tags=["standards"])
async def base_data_series(base_data_id: str, session: SessionDep) -> JSONResponse:
    """The asset as a DCAT 3 ``DatasetSeries`` of its reference periods."""
    records = await _service.list_base_data_versions(session, base_data_id)
    if not records:
        raise HTTPException(status_code=404, detail="Base data not found.")
    metadata = read_record(BaseDataMetadata, records[-1])
    return _ld(
        dcat.dataset_series(
            base=_base(),
            identifier=base_data_id,
            is_product=False,
            description=metadata.business.description,
            versions=[_series_member(r) for r in records],
        )
    )


@router.get("/base-data/{base_data_id}/odcs", tags=["standards"])
async def base_data_contract(base_data_id: str, session: SessionDep) -> JSONResponse:
    """The asset's data contract, in ODCS v3.2.0: what every version of it promises.

    Read from its latest version, as the series is. Usage and limitations are stated per
    version by ``/dcat``, which the contract names as its canonical description.
    """
    records = await _service.list_base_data_versions(session, base_data_id)
    if not records:
        raise HTTPException(status_code=404, detail="Base data not found.")
    return JSONResponse(
        odcs.contract(
            base=_base(),
            identifier=base_data_id,
            is_product=False,
            metadata=read_record(BaseDataMetadata, records[-1]),
        )
    )


@router.get(f"{_BASE_DATA_PERIOD}/dcat", tags=["standards"])
async def base_data_period_dcat(
    base_data_id: str, reference_period: str, session: SessionDep
) -> JSONResponse:
    """One period of a Base Data asset as the DCAT 3 ``Dataset`` its revisions version."""
    records = await _service.list_base_data_versions(
        session, base_data_id, reference_period
    )
    if not records:
        raise HTTPException(status_code=404, detail="Base data not found.")
    metadata = read_record(BaseDataMetadata, records[-1])
    return _ld(
        dcat.period_dataset(
            base=_base(),
            identifier=base_data_id,
            is_product=False,
            reference_period=reference_period,
            description=metadata.business.description,
            versions=[_series_member(r) for r in records],
        )
    )


@router.get(f"{_BASE_DATA_VERSION}/dcat", tags=["standards"])
async def base_data_version_dcat(
    base_data_id: str, reference_period: str, version: int, session: SessionDep
) -> JSONResponse:
    """One Base Data version as an idiomatic DCAT 3 ``Dataset``."""
    record = await _require_base_data(session, base_data_id, reference_period, version)
    return _ld(
        dcat.base_data_dataset(
            base=_base(),
            base_data_id=record.base_data_id,
            version=record.version,
            value=record.value,
            reference_period=record.reference_period,
            created_at=record.created_at,
            metadata=read_record(BaseDataMetadata, record),
        )
    )


def _base_data_prov(record: BaseDataRecord) -> JSONResponse:
    return _ld(
        prov.base_data_provenance(
            base=_base(),
            base_data_id=record.base_data_id,
            version=record.version,
            value=record.value,
            created_at=record.created_at,
            metadata=read_record(BaseDataMetadata, record),
        )
    )


@router.get("/base-data/{base_data_id}/prov", tags=["standards"])
async def base_data_latest_prov(base_data_id: str, session: SessionDep) -> JSONResponse:
    """W3C PROV-O bundle for the latest Base Data version (its ingestion execution)."""
    return _base_data_prov(await _require_base_data(session, base_data_id))


@router.get(f"{_BASE_DATA_VERSION}/prov", tags=["standards"])
async def base_data_version_prov(
    base_data_id: str, reference_period: str, version: int, session: SessionDep
) -> JSONResponse:
    """W3C PROV-O bundle for one Base Data version (its ingestion execution)."""
    return _base_data_prov(
        await _require_base_data(session, base_data_id, reference_period, version)
    )


@router.get("/base-data/{base_data_id}/schema-org", tags=["standards"])
async def base_data_schema_org(base_data_id: str, session: SessionDep) -> JSONResponse:
    """The asset as a schema.org ``Dataset`` (what Google Dataset Search indexes)."""
    record = await _require_base_data(session, base_data_id)
    metadata = read_record(BaseDataMetadata, record)
    return _ld(
        dcat.schema_org_dataset(
            base=_base(),
            identifier=record.base_data_id,
            is_product=False,
            version=record.version,
            value=record.value,
            created_at=record.created_at,
            description=metadata.business.description,
            keywords=metadata.business.semantic_tags,
            owner_domain=metadata.governance.owner_domain,
            sensitivity_level=metadata.governance.sensitivity_level.value,
            reference_period=record.reference_period,
        )
    )


# --- Data Products ------------------------------------------------------------

_PRODUCT_PERIOD = "/data-products/{product_id}/periods/{reference_period}"
_PRODUCT_VERSION = f"{_PRODUCT_PERIOD}/versions/{{version}}"


async def _require_product(
    session: AsyncSession,
    product_id: str,
    reference_period: str | None = None,
    version: int | None = None,
) -> DataProductRecord:
    record = await _service.get_product(session, product_id, reference_period, version)
    if record is None:
        raise HTTPException(status_code=404, detail="Data product not yet computed.")
    return record


def _product_representation(record: DataProductRecord, profile: Profile) -> Any:
    payload = _product_payload(record)
    if profile == "native":
        return payload
    return _ld(
        dcat.annotate(
            payload,
            base=_base(),
            resource_uri=identity.product_version_uri(
                _base(), record.product_id, record.reference_period, record.version
            ),
            types=["dcat:Dataset", "prov:Entity"],
        )
    )


@router.get("/data-products/{product_id}", tags=["catalog"])
async def get_product(
    product_id: str,
    session: SessionDep,
    profile: Annotated[Profile, Query(description="native | jsonld")] = "native",
) -> Any:
    """Latest revision of the latest period, with its composition lineage."""
    return _product_representation(await _require_product(session, product_id), profile)


@router.get("/data-products/{product_id}/history", tags=["catalog"])
async def product_history(product_id: str, session: SessionDep) -> list[dict[str, Any]]:
    """Every computed version, by period then revision -- the indicator's audit trail."""
    records = await _service.list_product_versions(session, product_id)
    if not records:
        raise HTTPException(status_code=404, detail="Data product not yet computed.")
    rows = []
    for r in records:
        metadata = read_record(DataProductMetadata, r)
        rows.append(
            {
                "reference_period": r.reference_period,
                "version": r.version,
                "value": r.value,
                "composition_lineage": metadata.model_dump(mode="json")[
                    "composition_lineage"
                ],
                "triggered_by": metadata.triggered_by,
                "triggered_by_version": metadata.triggered_by_version,
                "created_at": r.created_at.isoformat(),
            }
        )
    return rows


@router.get(_PRODUCT_PERIOD, tags=["catalog"])
async def get_product_period(
    product_id: str,
    reference_period: str,
    session: SessionDep,
    profile: Annotated[Profile, Query(description="native | jsonld")] = "native",
) -> Any:
    """The current value of one period: its latest revision."""
    record = await _require_product(session, product_id, reference_period)
    return _product_representation(record, profile)


@router.get(_PRODUCT_VERSION, tags=["catalog"])
async def get_product_version(
    product_id: str,
    reference_period: str,
    version: int,
    session: SessionDep,
    profile: Annotated[Profile, Query(description="native | jsonld")] = "native",
) -> Any:
    """One specific, immutable Data Product version."""
    record = await _require_product(session, product_id, reference_period, version)
    return _product_representation(record, profile)


@router.get("/data-products/{product_id}/dcat", tags=["standards"])
async def product_series(product_id: str, session: SessionDep) -> JSONResponse:
    """The product as a DCAT 3 ``DatasetSeries`` of its reference periods."""
    records = await _service.list_product_versions(session, product_id)
    if not records:
        raise HTTPException(status_code=404, detail="Data product not yet computed.")
    metadata = read_record(DataProductMetadata, records[-1])
    return _ld(
        dcat.dataset_series(
            base=_base(),
            identifier=product_id,
            is_product=True,
            description=metadata.business.description,
            versions=[_series_member(r) for r in records],
        )
    )


@router.get("/data-products/{product_id}/odcs", tags=["standards"])
async def product_contract(product_id: str, session: SessionDep) -> JSONResponse:
    """The product's data contract, in ODCS v3.2.0: what every version of it promises.

    Read from its latest version, as the series is, so it exists once the product has
    been computed. Usage and limitations are stated per version by ``/dcat``.
    """
    records = await _service.list_product_versions(session, product_id)
    if not records:
        raise HTTPException(status_code=404, detail="Data product not yet computed.")
    return JSONResponse(
        odcs.contract(
            base=_base(),
            identifier=product_id,
            is_product=True,
            metadata=read_record(DataProductMetadata, records[-1]),
        )
    )


@router.get("/data-products/{product_id}/cube", tags=["standards"])
async def product_cube(product_id: str, session: SessionDep) -> JSONResponse:
    """The product as a W3C RDF Data Cube (ADR 0009).

    One observation per period, valued by its current revision and naming that revision.
    """
    records = await _service.list_product_versions(session, product_id)
    if not records:
        raise HTTPException(status_code=404, detail="Data product not yet computed.")
    metadata = read_record(DataProductMetadata, records[-1])
    return _ld(
        datacube.data_set(
            base=_base(),
            product_id=product_id,
            owner_domain=metadata.governance.owner_domain,
            versions=[{**_series_member(r), "value": r.value} for r in records],
        )
    )


@router.get(f"{_PRODUCT_PERIOD}/dcat", tags=["standards"])
async def product_period_dcat(
    product_id: str, reference_period: str, session: SessionDep
) -> JSONResponse:
    """One period of a product as the DCAT 3 ``Dataset`` its revisions version."""
    records = await _service.list_product_versions(session, product_id, reference_period)
    if not records:
        raise HTTPException(status_code=404, detail="Data product not yet computed.")
    metadata = read_record(DataProductMetadata, records[-1])
    return _ld(
        dcat.period_dataset(
            base=_base(),
            identifier=product_id,
            is_product=True,
            reference_period=reference_period,
            description=metadata.business.description,
            versions=[_series_member(r) for r in records],
        )
    )


@router.get(f"{_PRODUCT_VERSION}/dcat", tags=["standards"])
async def product_version_dcat(
    product_id: str, reference_period: str, version: int, session: SessionDep
) -> JSONResponse:
    """One Data Product version as an idiomatic DCAT 3 ``Dataset``.

    Its completeness reads the product's definition, and its validity the versions
    its lineage names (ADR 0007, decision 6).
    """
    record = await _require_product(session, product_id, reference_period, version)
    metadata = read_record(DataProductMetadata, record)
    definition = await _service.get_definition(session, record.product_id)
    inputs = []
    for entry in metadata.composition_lineage:
        upstream = await _service.get_base_data(
            session, entry.base_data_id, entry.reference_period, entry.version
        )
        if upstream is not None:
            inputs.append(read_record(BaseDataMetadata, upstream).operational)
    return _ld(
        dcat.product_dataset(
            base=_base(),
            product_id=record.product_id,
            version=record.version,
            value=record.value,
            created_at=record.created_at,
            metadata=metadata,
            dependencies=definition.dependencies if definition else None,
            inputs=inputs,
        )
    )


async def _product_prov(session: AsyncSession, record: DataProductRecord) -> JSONResponse:
    metadata = read_record(DataProductMetadata, record)
    definition = await _service.get_definition(session, record.product_id)
    return _ld(
        prov.product_provenance(
            base=_base(),
            product_id=record.product_id,
            version=record.version,
            value=record.value,
            created_at=record.created_at,
            metadata=metadata,
            dependencies=definition.dependencies if definition else None,
            triggered_by=metadata.triggered_by,
            trigger_version=metadata.triggered_by_version,
        )
    )


@router.get("/data-products/{product_id}/prov", tags=["standards"])
async def product_latest_prov(product_id: str, session: SessionDep) -> JSONResponse:
    """W3C PROV-O bundle for the execution that produced the latest version."""
    return await _product_prov(session, await _require_product(session, product_id))


@router.get(f"{_PRODUCT_VERSION}/prov", tags=["standards"])
async def product_version_prov(
    product_id: str, reference_period: str, version: int, session: SessionDep
) -> JSONResponse:
    """W3C PROV-O bundle for one specific execution of a Data Product.

    Answers the auditor's question directly: which exact upstream versions, read
    at which instants, under which rule version, triggered by which event,
    produced this value?
    """
    record = await _require_product(session, product_id, reference_period, version)
    return await _product_prov(session, record)


@router.get("/data-products/{product_id}/definition", tags=["standards"])
async def product_definition(product_id: str, session: SessionDep) -> JSONResponse:
    """The **prospective** provenance: the specification, before any execution.

    Serialized as ``prov:Plan`` / ``provone:Program`` with its declared input
    ports. Contrast with ``/prov``, which describes one retrospective execution
    of this very plan -- the distinction ProvONE introduced and that this
    architecture already enforces structurally.
    """
    definition = await _service.get_definition(session, product_id)
    if definition is None:
        raise HTTPException(status_code=404, detail="Product definition not found.")
    return _ld(
        {
            "@context": json_ld_context(_base()),
            **prov.plan(
                base=_base(),
                rule_id=definition.rule_id,
                rule_version=definition.rule_version,
                product_id=definition.product_id,
                dependencies=definition.dependencies,
            ),
        }
    )


@router.get("/data-products/{product_id}/odps", tags=["standards"])
async def product_odps(product_id: str, session: SessionDep) -> JSONResponse:
    """The product in ODPS v1.1.0, from its definition: what it consumes and offers.

    Each input port names a dependency's ODCS contract by the URL it is served at, so
    following the ports is the dependency map. The definition is another plane's output,
    so its members are read openly (ADR 0005).
    """
    definition = await _service.get_definition(session, product_id)
    if definition is None:
        raise HTTPException(status_code=404, detail="Product definition not found.")
    governance = read_open(GovernanceMetadata, definition.governance_metadata)
    return JSONResponse(
        odps.product(
            base=_base(),
            product_id=definition.product_id,
            dependencies=definition.dependencies,
            business=read_open(BusinessMetadata, definition.business_metadata),
            owner_domain=governance.owner_domain,
        )
    )


@router.get("/data-products/{product_id}/schema-org", tags=["standards"])
async def product_schema_org(product_id: str, session: SessionDep) -> JSONResponse:
    """The product as a schema.org ``Dataset``, with lineage as ``isBasedOn``."""
    record = await _require_product(session, product_id)
    metadata = read_record(DataProductMetadata, record)
    return _ld(
        dcat.schema_org_dataset(
            base=_base(),
            identifier=record.product_id,
            is_product=True,
            version=record.version,
            value=record.value,
            created_at=record.created_at,
            description=metadata.business.description,
            keywords=metadata.business.semantic_tags,
            owner_domain=metadata.governance.owner_domain,
            sensitivity_level=metadata.governance.sensitivity_level.value,
            reference_period=record.reference_period,
            derived_from=[
                identity.base_data_version_uri(
                    _base(), e.base_data_id, e.reference_period, e.version
                )
                for e in metadata.composition_lineage
            ],
        )
    )


@router.get("/data-products/{product_id}/openlineage", tags=["standards"])
async def product_openlineage(product_id: str, session: SessionDep) -> JSONResponse:
    """The exact OpenLineage ``RunEvent`` emitted for the latest execution.

    Served for inspection and for the dissertation's figures: the same document
    the orchestrator posts to Marquez, reproducible without needing the backend
    running (the ``runId`` is derived from the run URI, so it is identical).
    """
    record = await _require_product(session, product_id)
    metadata = read_record(DataProductMetadata, record)
    settings = get_settings()
    return _ld(
        openlineage.product_run_event(
            event_type="COMPLETE",
            base=_base(),
            namespace=settings.openlineage_namespace,
            product_id=record.product_id,
            reference_period=record.reference_period,
            version=record.version,
            value=record.value,
            rule_id=metadata.rule_id,
            rule_version=metadata.rule_version,
            owner_domain=metadata.governance.owner_domain,
            description=metadata.business.description,
            lineage=metadata.composition_lineage,
            triggered_by=metadata.triggered_by or "unknown",
            occurred_at=record.created_at,
        )
    )
