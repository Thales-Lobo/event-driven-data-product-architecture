"""OpenLineage projection: the operational lineage layer.

Why *both* PROV-O and OpenLineage, when they describe the same executions:

* **W3C PROV-O** is the semantic, standards-track serialization (a W3C
  Recommendation). It is what makes the provenance graph interoperable with the
  research-data and open-data ecosystems, and it can express things OpenLineage
  cannot -- notably ``prov:Plan`` and the qualified usage of an exact version.
* **OpenLineage** is the serialization the *industry* actually consumes: a
  Linux Foundation (LF AI & Data) project with native integrations in Airflow,
  dbt, Spark and Flink, and read by Marquez, DataHub, OpenMetadata and Purview.
  Emitting it means this platform's lineage shows up in existing tooling with no
  bespoke reader.

Both are generated from the same persisted record, so they cannot disagree, and
they share identity by construction: ``run.runId`` is the UUIDv5 of the PROV
activity URI (see ``identity.run_id``), and the output dataset carries a custom
facet pointing back at the PROV bundle.

Crucially, OpenLineage's ``Job`` / ``Run`` split is the *same* prospective /
retrospective distinction ProvONE makes -- the Job is the specification, the Run
is one execution of it. The dissertation's architecture produces both natively.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from datamesh.adapters.standards import identity
from datamesh.domain.metadata import CompositionLineageEntry

PRODUCER = "https://github.com/Thales-Lobo/event-driven-data-product-architecture"
_SPEC = "https://openlineage.io/spec/2-0-2/OpenLineage.json#/$defs/RunEvent"
#: The platform's own facets, published as JSON Schemas in docs/schemas/openlineage/. A
#: published version is never changed; a changed facet gets a new version directory.
CUSTOM_FACETS = (
    "https://raw.githubusercontent.com/Thales-Lobo/event-driven-data-product-architecture"
    "/main/docs/schemas/openlineage/1-0-0"
)


def _standard(name: str, version: str = "1-0-0") -> str:
    """The ``_schemaURL`` of a facet the spec defines.

    The spec asks for a JSON Pointer to the facet's definition, not only its document.
    Facets are versioned one by one: 1-0-0 is the first version of most of them, and
    ``JobTypeJobFacet`` first appeared at 2-0-2.
    """
    return f"https://openlineage.io/spec/facets/{version}/{name}.json#/$defs/{name}"


def _custom(name: str) -> str:
    """The ``_schemaURL`` of one of the platform's own facets."""
    return f"{CUSTOM_FACETS}/{name}.json#/$defs/{name}"


EventType = Literal["START", "COMPLETE", "FAIL", "ABORT"]


def _facet(schema: str, **fields: Any) -> dict[str, Any]:
    """Build a facet with the two keys the spec requires on every facet."""
    return {"_producer": PRODUCER, "_schemaURL": schema, **fields}


def _dataset(
    namespace: str, name: str, facets: dict[str, Any] | None = None, **extra: Any
) -> dict[str, Any]:
    dataset: dict[str, Any] = {"namespace": namespace, "name": name}
    if facets:
        dataset["facets"] = facets
    dataset.update(extra)
    return dataset


def _value_schema_facet(field_name: str, description: str) -> dict[str, Any]:
    """Schema facet: every asset here is a single named numeric observation."""
    return _facet(
        _standard("SchemaDatasetFacet"),
        fields=[
            {"name": field_name, "type": "double", "description": description},
            {
                "name": "reference_period",
                "type": "string",
                "description": "Period the observation refers to (YYYY-MM).",
            },
            {
                "name": "version",
                "type": "integer",
                "description": "Immutable revision of the observation.",
            },
        ],
    )


def base_data_run_event(
    *,
    event_type: EventType,
    base: str,
    namespace: str,
    base_data_id: str,
    version: int,
    value: float,
    reference_period: str,
    source_system: str,
    owner_domain: str,
    description: str,
    occurred_at: datetime,
) -> dict[str, Any]:
    """OpenLineage ``RunEvent`` for one ingestion.

    The input is the *external* source system (modelled as a dataset in its own
    namespace) and the output is the Base Data asset, so Marquez renders the
    boundary between the outside world and the platform explicitly.
    """
    activity_uri = identity.ingestion_run_uri(
        base, base_data_id, reference_period, version
    )
    event: dict[str, Any] = {
        "eventType": event_type,
        "eventTime": occurred_at.isoformat(),
        "producer": PRODUCER,
        "schemaURL": _SPEC,
        "run": {
            "runId": identity.run_id(activity_uri),
            "facets": {
                "nominalTime": _facet(
                    _standard("NominalTimeRunFacet"),
                    nominalStartTime=occurred_at.isoformat(),
                ),
            },
        },
        "job": {
            "namespace": namespace,
            "name": f"ingest.{base_data_id}",
            "facets": {
                "documentation": _facet(
                    _standard("DocumentationJobFacet"),
                    description=f"Ingest {base_data_id} from {source_system}.",
                ),
                "jobType": _facet(
                    _standard("JobTypeJobFacet", "2-0-2"),
                    processingType="STREAMING",
                    integration="DATAMESH",
                    jobType="INGESTION",
                ),
                "ownership": _facet(
                    _standard("OwnershipJobFacet"),
                    owners=[{"name": owner_domain, "type": "DOMAIN"}],
                ),
            },
        },
        "inputs": [
            _dataset(
                f"source://{source_system}",
                base_data_id,
                {
                    "dataSource": _facet(
                        _standard("DatasourceDatasetFacet"),
                        name=source_system,
                        uri=f"source://{source_system}",
                    )
                },
            )
        ],
        "outputs": [],
    }
    if event_type == "COMPLETE":
        asset_uri = identity.base_data_version_uri(
            base, base_data_id, reference_period, version
        )
        event["outputs"] = [
            _dataset(
                namespace,
                f"base_data.{base_data_id}",
                {
                    "schema": _value_schema_facet(base_data_id, description),
                    "documentation": _facet(
                        _standard("DocumentationDatasetFacet"),
                        description=description,
                    ),
                    "version": _facet(
                        _standard("DatasetVersionDatasetFacet"),
                        datasetVersion=identity.dataset_version(
                            reference_period, version
                        ),
                    ),
                    "ownership": _facet(
                        _standard("OwnershipDatasetFacet"),
                        owners=[{"name": owner_domain, "type": "DOMAIN"}],
                    ),
                    # Custom facet: cross-links the operational serialization back
                    # to the semantic one, so a Marquez user can jump to PROV.
                    "datamesh_asset": _facet(
                        _custom("DatameshAssetDatasetFacet"),
                        assetUri=asset_uri,
                        provenanceUri=f"{asset_uri}/prov",
                        observationValue=value,
                        referencePeriod=reference_period,
                    ),
                },
                outputFacets={
                    "outputStatistics": _facet(
                        _standard("OutputStatisticsOutputDatasetFacet"),
                        rowCount=1,
                    )
                },
            )
        ]
    return event


def product_run_event(
    *,
    event_type: EventType,
    base: str,
    namespace: str,
    product_id: str,
    reference_period: str,
    version: int,
    value: float,
    rule_id: str,
    rule_version: str,
    owner_domain: str,
    description: str,
    lineage: list[CompositionLineageEntry],
    triggered_by: str,
    occurred_at: datetime,
) -> dict[str, Any]:
    """OpenLineage ``RunEvent`` for one Data Product recalculation.

    The exact upstream versions travel in a **custom facet** rather than being
    flattened away. That is deliberate: OpenLineage's input list identifies
    *which* datasets were read, but the dissertation's invariant is about *which
    immutable version* of each -- so we use the standard's documented extension
    mechanism to carry the invariant without leaving the standard.
    """
    activity_uri = identity.recalculation_run_uri(
        base, product_id, reference_period, version
    )
    inputs = [
        _dataset(
            namespace,
            f"base_data.{entry.base_data_id}",
            {
                "version": _facet(
                    _standard("DatasetVersionDatasetFacet"),
                    datasetVersion=identity.dataset_version(
                        entry.reference_period, entry.version
                    ),
                ),
                "datamesh_asset": _facet(
                    _custom("DatameshAssetDatasetFacet"),
                    assetUri=identity.base_data_version_uri(
                        base, entry.base_data_id, entry.reference_period, entry.version
                    ),
                    referencePeriod=entry.reference_period,
                    usedAt=entry.timestamp_used.isoformat(),
                ),
            },
        )
        for entry in lineage
    ]

    event: dict[str, Any] = {
        "eventType": event_type,
        "eventTime": occurred_at.isoformat(),
        "producer": PRODUCER,
        "schemaURL": _SPEC,
        "run": {
            "runId": identity.run_id(activity_uri),
            "facets": {
                "nominalTime": _facet(
                    _standard("NominalTimeRunFacet"),
                    nominalStartTime=occurred_at.isoformat(),
                ),
                # What *caused* this run. Batch schedulers cannot express this;
                # an event-driven control plane can, and the audit trail needs it.
                "datamesh_trigger": _facet(
                    _custom("DatameshTriggerRunFacet"),
                    triggeredBy=triggered_by,
                    triggerType="base_data.updated",
                ),
            },
        },
        "job": {
            "namespace": namespace,
            "name": f"recalculate.{product_id}",
            "facets": {
                "documentation": _facet(
                    _standard("DocumentationJobFacet"), description=description
                ),
                "jobType": _facet(
                    _standard("JobTypeJobFacet", "2-0-2"),
                    processingType="STREAMING",
                    integration="DATAMESH",
                    jobType="RECALCULATION",
                ),
                "ownership": _facet(
                    _standard("OwnershipJobFacet"),
                    owners=[{"name": owner_domain, "type": "DOMAIN"}],
                ),
                # The Job is the *prospective* side, so the versioned rule it
                # follows belongs here -- the OpenLineage equivalent of prov:Plan.
                "datamesh_rule": _facet(
                    _custom("DatameshRuleJobFacet"),
                    ruleId=rule_id,
                    ruleVersion=rule_version,
                    planUri=identity.plan_uri(base, rule_id, rule_version),
                ),
            },
        },
        "inputs": inputs,
        "outputs": [],
    }

    if event_type == "COMPLETE":
        asset_uri = identity.product_version_uri(
            base, product_id, reference_period, version
        )
        dataset_version = identity.dataset_version(reference_period, version)
        event["outputs"] = [
            _dataset(
                namespace,
                f"data_product.{product_id}",
                {
                    "schema": _value_schema_facet(product_id, description),
                    "documentation": _facet(
                        _standard("DocumentationDatasetFacet"),
                        description=description,
                    ),
                    "version": _facet(
                        _standard("DatasetVersionDatasetFacet"),
                        datasetVersion=dataset_version,
                    ),
                    "ownership": _facet(
                        _standard("OwnershipDatasetFacet"),
                        owners=[{"name": owner_domain, "type": "DOMAIN"}],
                    ),
                    "datamesh_asset": _facet(
                        _custom("DatameshAssetDatasetFacet"),
                        assetUri=asset_uri,
                        provenanceUri=f"{asset_uri}/prov",
                        observationValue=value,
                        referencePeriod=reference_period,
                        compositionLineage=[
                            {
                                "baseDataId": entry.base_data_id,
                                "referencePeriod": entry.reference_period,
                                "version": entry.version,
                                "timestampUsed": entry.timestamp_used.isoformat(),
                                "assetUri": identity.base_data_version_uri(
                                    base,
                                    entry.base_data_id,
                                    entry.reference_period,
                                    entry.version,
                                ),
                            }
                            for entry in lineage
                        ],
                    ),
                },
                outputFacets={
                    "outputStatistics": _facet(
                        _standard("OutputStatisticsOutputDatasetFacet"),
                        rowCount=1,
                    )
                },
            )
        ]
    return event
