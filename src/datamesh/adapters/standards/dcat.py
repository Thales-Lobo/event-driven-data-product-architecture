"""DCAT 3 / Dublin Core / schema.org projections of the internal model.

Three distinct products are built here, and the distinction matters for the
dissertation's argument:

1. :func:`annotate` -- the *zero-restructuring* projection. It takes the exact
   JSON the API has always returned and adds ``@context``/``@id``/``@type``.
   Nothing is reshaped. This is the demonstration that interoperability was
   achieved by *declaring* meaning, not by rewriting the domain model.
2. :func:`base_data_dataset` / :func:`product_dataset` -- the idiomatic DCAT 3
   projection, for consumers that expect standard shapes (CKAN, data portals).
3. :func:`schema_org_dataset` -- the web-discovery projection (Google Dataset
   Search indexes schema.org ``Dataset``, not DCAT).

DCAT 3 is used rather than DCAT 2 specifically for ``dcat:DatasetSeries`` and its
versioning terms, which model exactly what this platform produces (ADR 0003,
decision 8). Each asset has three levels:

* the asset is a ``dcat:DatasetSeries``, one member per reference period
  (``dcat:seriesMember``, ``dcat:first``, ``dcat:last``);
* a period is a ``dcat:Dataset`` with ``dct:temporal``, whose revisions are its
  versions (``dcat:hasVersion``, ``dcat:hasCurrentVersion``);
* a revision is an immutable, individually citable ``dcat:Dataset``
  (``dct:isVersionOf`` its period, ``dcat:previousVersion`` the revision before).
"""

from __future__ import annotations

import calendar
from collections.abc import Collection, Sequence
from datetime import datetime, timedelta
from typing import Any

from datamesh.adapters.standards import identity
from datamesh.adapters.standards.namespaces import (
    ACCESS_RIGHTS_MAP,
    DATA_CUBE_RECOMMENDATION,
    FREQUENCY_MAP,
    LAW_MAP,
    METRIC_DIMENSIONS,
    PREFIXES,
    json_ld_context,
    theme_uri,
)
from datamesh.domain.metadata import (
    BaseDataMetadata,
    DataProductMetadata,
    LawNotInherited,
    OperationalMetadata,
    UpdateFrequency,
)

#: ``storage_format`` -> IANA media type IRI. DCAT expects an IRI here, not the
#: bare string, so that "json" from two catalogs is provably the same thing.
_MEDIA_TYPES: dict[str, str] = {
    "json": "https://www.iana.org/assignments/media-types/application/json",
    "jsonld": "https://www.iana.org/assignments/media-types/application/ld+json",
    "csv": "https://www.iana.org/assignments/media-types/text/csv",
    "txt": "https://www.iana.org/assignments/media-types/text/plain",
    "parquet": "https://www.iana.org/assignments/media-types/application/vnd.apache.parquet",
}


def _iso(value: datetime) -> str:
    """Serialize a datetime as an ``xsd:dateTime`` literal."""
    return value.isoformat()


def _typed(value: datetime) -> dict[str, str]:
    """Wrap a datetime as an explicitly typed JSON-LD value node."""
    return {"@type": "xsd:dateTime", "@value": _iso(value)}


def _media_type(storage_format: str) -> str:
    return _MEDIA_TYPES.get(storage_format.lower(), f"edp:format/{storage_format}")


def _theme(base: str, domain: str) -> dict[str, Any]:
    """A domain becomes a ``skos:Concept``, not a free-text string.

    Free strings do not federate: two catalogs cannot agree that they mean the
    same theme. A concept with a URI can be aligned later without reprocessing.
    """
    return {
        "@id": theme_uri(base, domain),
        "@type": "skos:Concept",
        "skos:prefLabel": domain,
    }


def publisher(base: str, owner_domain: str) -> dict[str, Any]:
    """The owning domain as an agent: the publisher of what it owns."""
    return {
        "@id": identity.agent_uri(base, f"domain/{owner_domain}"),
        "@type": ["foaf:Agent", "prov:Organization"],
        "foaf:name": owner_domain,
    }


def _policy(
    base: str, asset_uri: str, access_control: str, owner_domain: str
) -> dict[str, Any]:
    """Express ``access_control`` as an ODRL policy.

    DCAT-AP models access conditions with ``odrl:hasPolicy``. The policy's declared
    name is its ``dct:identifier``, so nothing inside the profiled policy is the
    platform's own term (ADR 0007, decision 6); the ODRL rendering does not claim to
    say everything the name stands for.
    """
    return {
        "@id": f"{asset_uri}/policy",
        "@type": "odrl:Set",
        "odrl:permission": [
            {
                "@type": "odrl:Permission",
                "odrl:action": {"@id": "odrl:read"},
                "odrl:assigner": {
                    "@id": identity.agent_uri(base, f"domain/{owner_domain}")
                },
                "odrl:target": {"@id": asset_uri},
            }
        ],
        "dct:identifier": access_control,
    }


def _quality(score: float | None, status: str) -> dict[str, Any] | None:
    """Project the operational dimension's quality signals onto W3C DQV.

    DQV is a W3C *Note*, not a Recommendation -- adopted here because DCAT-AP
    uses it, while acknowledging it is the weakest standard in the stack.
    """
    if score is None:
        return None
    return {
        "@type": "dqv:QualityMeasurement",
        "dqv:isMeasurementOf": {
            "@id": "edp:dataQualityScoreMetric",
            "@type": "dqv:Metric",
            "skos:prefLabel": "Platform data quality score (0-100)",
        },
        "dqv:value": score,
        "edp:qualityStatus": status,
    }


def _share(required: Collection[str], present: Collection[str]) -> float | None:
    """The share of what is required that is present; none when nothing is required."""
    if not required:
        return None
    return len(set(required) & set(present)) / len(set(required))


def _completeness(share: float) -> dict[str, Any]:
    """Completeness (ADR 0007, decision 6): a DQV measurement of the platform's metric."""
    return {
        "@type": "dqv:QualityMeasurement",
        "dqv:isMeasurementOf": {
            "@id": "edp:completenessMetric",
            "@type": "dqv:Metric",
            "dqv:inDimension": {"@id": METRIC_DIMENSIONS["completenessMetric"]},
        },
        "dqv:value": share,
    }


#: One update period of each frequency that has one, as (months, days). ``AS_NEEDED``,
#: ``CONT`` and ``IRREG`` have none: a version under them is current until it is replaced.
_PERIODS: dict[UpdateFrequency, tuple[int, int]] = {
    "daily": (0, 1),
    "weekly": (0, 7),
    "monthly": (1, 0),
    "quarterly": (3, 0),
    "annual": (12, 0),
}


def _add_months(moment: datetime, months: int) -> datetime:
    """Calendar months later, on the same day or the month's last (31 Jan -> 28 Feb)."""
    index = moment.month - 1 + months
    year, month = moment.year + index // 12, index % 12 + 1
    return moment.replace(
        year=year, month=month, day=min(moment.day, calendar.monthrange(year, month)[1])
    )


def valid_until(operational: OperationalMetadata) -> datetime | None:
    """When a version stops being current: one update period after its refresh.

    ``None`` without a refresh or a period, and the interval's end is then missing.
    """
    period = _PERIODS.get(operational.update_frequency)
    if operational.last_refresh is None or period is None:
        return None
    months, days = period
    return _add_months(operational.last_refresh, months) + timedelta(days=days)


def _validity(
    operational: OperationalMetadata, inputs: Sequence[OperationalMetadata]
) -> str | None:
    """``dct:valid`` (ADR 0007, decision 6): the ISO 8601 interval a version is current.

    It starts at the refresh and ends one update period later. A product's interval
    also ends when its earliest-ending input's does, since an indicator is current only
    while all its inputs are; an input with no end does not bound it. A product computed
    from an input already out of date was never current: its interval ends as it
    starts. With no end at all, the end is missing, which DCMI allows for ``dct:date``,
    of which ``dct:valid`` is a refinement: "Either the start or end date may be missing".
    """
    start = operational.last_refresh
    if start is None:
        return None
    ends = [end for end in map(valid_until, (operational, *inputs)) if end is not None]
    end = max(start, min(ends)) if ends else None
    return f"{_iso(start)}/{_iso(end) if end is not None else ''}"


def _distribution(
    asset_uri: str, storage_format: str, download_url: str
) -> dict[str, Any]:
    return {
        "@id": identity.distribution_uri(asset_uri),
        "@type": "dcat:Distribution",
        "dcat:mediaType": {"@id": _media_type(storage_format)},
        "dcat:accessURL": {"@id": asset_uri},
        "dcat:downloadURL": {"@id": download_url},
    }


# --- 1. Zero-restructuring projection -----------------------------------------


def annotate(
    payload: dict[str, Any], *, base: str, resource_uri: str, types: list[str]
) -> dict[str, Any]:
    """Return ``payload`` unchanged, plus the JSON-LD keys that give it meaning.

    The whole point: no field is renamed, removed or reordered. The document that
    was already being served becomes RDF because ``@context`` says what its keys
    mean. This is the cheapest possible path to interoperability and the one the
    dissertation argues for.
    """
    return {
        "@context": json_ld_context(base),
        "@id": resource_uri,
        "@type": types,
        **payload,
    }


# --- 2. Idiomatic DCAT 3 projection -------------------------------------------


def _series_uri(base: str, identifier: str, is_product: bool) -> str:
    if is_product:
        return identity.product_series_uri(base, identifier)
    return identity.base_data_series_uri(base, identifier)


def _period_uri(base: str, identifier: str, is_product: bool, period: str) -> str:
    if is_product:
        return identity.product_period_uri(base, identifier, period)
    return identity.base_data_period_uri(base, identifier, period)


def _version_uri(
    base: str, identifier: str, is_product: bool, period: str, version: int
) -> str:
    if is_product:
        return identity.product_version_uri(base, identifier, period, version)
    return identity.base_data_version_uri(base, identifier, period, version)


def _temporal(period: str) -> dict[str, str]:
    return {"@type": "dct:PeriodOfTime", "skos:prefLabel": period}


def _common_dataset_fields(
    *,
    base: str,
    identifier: str,
    is_product: bool,
    reference_period: str,
    version: int,
    value: float,
    created_at: datetime,
    technical: Any,
    operational: Any,
    business: Any,
    governance: Any,
    completeness: float | None,
    inputs: Sequence[OperationalMetadata] = (),
) -> dict[str, Any]:
    """Fields shared by the Base Data and Data Product DCAT projections of a revision."""
    asset_uri = _version_uri(base, identifier, is_product, reference_period, version)
    measurements = [
        measurement
        for measurement in (
            None if completeness is None else _completeness(completeness),
            _quality(operational.data_quality_score, operational.quality_status.value),
        )
        if measurement is not None
    ]
    valid = _validity(operational, inputs)
    fields: dict[str, Any] = {
        "@id": asset_uri,
        "@type": ["dcat:Dataset", "prov:Entity"],
        "dct:identifier": identifier,
        "dct:title": f"{identifier} {reference_period} (v{version})",
        "dct:description": business.description,
        "dcat:version": str(version),
        # DCAT 3: this revision is a version of its period's dataset, which is the
        # series member; revisions of one period never mix with another's.
        "dct:isVersionOf": {
            "@id": _period_uri(base, identifier, is_product, reference_period)
        },
        "dct:temporal": _temporal(reference_period),
        "dct:issued": _typed(created_at),
        "dct:publisher": publisher(base, governance.owner_domain),
        "dcat:theme": _theme(base, business.domain),
        "dcat:keyword": business.semantic_tags,
        "dct:accessRights": {
            "@id": ACCESS_RIGHTS_MAP[governance.sensitivity_level.value]
        },
        "dct:accrualPeriodicity": {"@id": FREQUENCY_MAP[operational.update_frequency]},
        "dct:conformsTo": {
            "@id": f"{base.rstrip('/')}/schemas/{identifier}/{technical.schema_version}"
        },
        "dct:source": technical.source_system,
        "odrl:hasPolicy": _policy(
            base, asset_uri, governance.access_control, governance.owner_domain
        ),
        "dcat:distribution": [
            _distribution(asset_uri, technical.storage_format, asset_uri)
        ],
        # The measured value itself has no DCAT equivalent (DCAT describes
        # datasets, not observations), so it stays in our own namespace.
        "edp:observationValue": value,
        # Which laws bind the version, never that they are met (ADR 0010).
        "dpv:hasApplicableLaw": [
            {"@id": LAW_MAP[law]} for law in governance.applicable_laws
        ],
    }
    if operational.last_refresh is not None:
        fields["dct:modified"] = _typed(operational.last_refresh)
    if measurements:
        fields["dqv:hasQualityMeasurement"] = measurements
    if valid is not None:
        fields["dct:valid"] = valid
    if version > 1:
        fields["dcat:previousVersion"] = {
            "@id": _version_uri(
                base, identifier, is_product, reference_period, version - 1
            )
        }
    return fields


def base_data_dataset(
    *,
    base: str,
    base_data_id: str,
    version: int,
    value: float,
    reference_period: str,
    created_at: datetime,
    metadata: BaseDataMetadata,
    embed_context: bool = True,
) -> dict[str, Any]:
    """Project one immutable Base Data version as a DCAT 3 ``Dataset``."""
    # The observation's required fields. The model admits no observation without them,
    # so the share is 1 until a source delivers many rows (M3, #35).
    observation = {"value": value, "reference_period": reference_period}
    dataset = _common_dataset_fields(
        base=base,
        identifier=base_data_id,
        is_product=False,
        reference_period=reference_period,
        version=version,
        value=value,
        created_at=created_at,
        technical=metadata.technical,
        operational=metadata.operational,
        business=metadata.business,
        governance=metadata.governance,
        completeness=_share(
            observation,
            [name for name, field in observation.items() if field is not None],
        ),
    )
    # Provenance: a Base Data version was produced by an ingestion run and is
    # attributed to the external system it came from -- not to this platform.
    dataset["prov:wasGeneratedBy"] = {
        "@id": identity.ingestion_run_uri(base, base_data_id, reference_period, version)
    }
    dataset["prov:generatedAtTime"] = _typed(metadata.provenance.extraction_timestamp)
    dataset["prov:wasAttributedTo"] = {
        "@id": identity.agent_uri(base, f"source/{metadata.technical.source_system}")
    }
    dataset["prov:atLocation"] = {"@id": metadata.provenance.raw_data_pointer}
    return _with_context(dataset) if embed_context else dataset


def _not_applicable(item: LawNotInherited) -> dict[str, Any]:
    """A law an input carries and the product does not, with the reason, in DPV's terms.

    Published beside ``dpv:hasApplicableLaw``, so a reader of the catalog who follows the
    lineage to an input under a law finds why it stops here (ADR 0011, decision 9).
    """
    return {
        "@type": "dpv:NotApplicable",
        "dct:subject": {"@id": LAW_MAP[item.law]},
        "dpv:hasJustification": {
            "@type": "dpv:Justification",
            "dct:description": item.reason,
        },
    }


def product_dataset(
    *,
    base: str,
    product_id: str,
    version: int,
    value: float,
    created_at: datetime,
    metadata: DataProductMetadata,
    dependencies: Sequence[str] | None = None,
    inputs: Sequence[OperationalMetadata] = (),
    embed_context: bool = True,
) -> dict[str, Any]:
    """Project one immutable Data Product version as a DCAT 3 ``Dataset``.

    ``dependencies`` are its definition's, which completeness is measured against: a
    definition is inserted once and never updated, so the share is fixed for the
    version (ADR 0007, decision 6). ``inputs`` are the operational metadata of the
    versions its lineage names, which bound its validity.
    """
    period = metadata.reference_period
    dataset = _common_dataset_fields(
        base=base,
        identifier=product_id,
        is_product=True,
        reference_period=period,
        version=version,
        value=value,
        created_at=created_at,
        technical=metadata.technical,
        operational=metadata.operational,
        business=metadata.business,
        governance=metadata.governance,
        completeness=_share(
            dependencies or (),
            [entry.base_data_id for entry in metadata.composition_lineage],
        ),
        inputs=inputs,
    )
    # The composition lineage is the product's defining property, so it is
    # expressed with the strongest available DCAT/PROV terms rather than a note.
    upstream = [
        identity.base_data_version_uri(
            base, entry.base_data_id, entry.reference_period, entry.version
        )
        for entry in metadata.composition_lineage
    ]
    dataset["prov:wasDerivedFrom"] = [{"@id": uri} for uri in upstream]
    dataset["dct:source"] = [{"@id": uri} for uri in upstream]
    dataset["prov:wasGeneratedBy"] = {
        "@id": identity.recalculation_run_uri(base, product_id, period, version)
    }
    dataset["prov:generatedAtTime"] = _typed(created_at)
    dataset["prov:wasAttributedTo"] = {"@id": identity.agent_uri(base, "orchestrator")}
    if metadata.laws_not_inherited:
        dataset["dpv:hasApplicability"] = [
            _not_applicable(item) for item in metadata.laws_not_inherited
        ]
    return _with_context(dataset) if embed_context else dataset


def _span(versions: list[dict[str, Any]], fields: dict[str, Any]) -> dict[str, Any]:
    """Issued at the first creation, modified at the last, whatever the member order.

    Members are ordered by period, but a correction of January is created after
    February, so the order of members is not the order of creation.
    """
    if versions:
        created = [v["created_at"] for v in versions]
        fields["dct:issued"] = _typed(min(created))
        fields["dct:modified"] = _typed(max(created))
    return fields


def period_dataset(
    *,
    base: str,
    identifier: str,
    is_product: bool,
    reference_period: str,
    description: str,
    versions: list[dict[str, Any]],
    embed_context: bool = True,
) -> dict[str, Any]:
    """Project one period of an asset as the DCAT 3 ``Dataset`` its revisions version.

    ``versions`` are this period's revisions, oldest first, each with ``version``
    and ``created_at``; the last one is the current version.
    """
    uris = [
        _version_uri(base, identifier, is_product, reference_period, v["version"])
        for v in versions
    ]
    dataset: dict[str, Any] = {
        "@id": _period_uri(base, identifier, is_product, reference_period),
        "@type": "dcat:Dataset",
        "dct:identifier": f"{identifier}/{reference_period}",
        "dct:title": f"{identifier} {reference_period}",
        "dct:description": description,
        "dct:temporal": _temporal(reference_period),
        "dcat:inSeries": {"@id": _series_uri(base, identifier, is_product)},
        "dcat:hasVersion": [{"@id": uri} for uri in uris],
        "edp:versionCount": len(versions),
    }
    if uris:
        dataset["dcat:hasCurrentVersion"] = {"@id": uris[-1]}
    _span(versions, dataset)
    return _with_context(dataset) if embed_context else dataset


def dataset_series(
    *,
    base: str,
    identifier: str,
    is_product: bool,
    description: str,
    versions: list[dict[str, Any]],
    embed_context: bool = True,
) -> dict[str, Any]:
    """Project a logical asset as a DCAT 3 ``DatasetSeries`` of reference periods.

    ``dcat:DatasetSeries`` (new in DCAT 3) is the reason this platform can be
    described in a standard at all: it models "one logical asset, many dated
    releases". The releases are the periods (a month of an indicator), and each
    period carries its own immutable revisions (:func:`period_dataset`), which is
    precisely the versioning invariant the dissertation enforces.

    ``versions`` are every revision of the asset, each with ``reference_period``,
    ``version`` and ``created_at``.
    """
    periods = sorted({v["reference_period"] for v in versions})
    members = [_period_uri(base, identifier, is_product, p) for p in periods]
    series: dict[str, Any] = {
        "@id": _series_uri(base, identifier, is_product),
        "@type": "dcat:DatasetSeries",
        "dct:identifier": identifier,
        "dct:title": identifier,
        "dct:description": description,
        "dcat:seriesMember": [{"@id": uri} for uri in members],
        "edp:periodCount": len(periods),
        "edp:versionCount": len(versions),
    }
    if members:
        series["dcat:first"] = {"@id": members[0]}
        series["dcat:last"] = {"@id": members[-1]}
    if is_product:
        # The series as statistics is one way to retrieve it, so a distribution of the
        # series, not a second catalog entry that would restate its periods (ADR 0009).
        cube = identity.product_cube_uri(base, identifier)
        series["dcat:distribution"] = {
            **_distribution(cube, "jsonld", cube),
            "dct:conformsTo": {"@id": DATA_CUBE_RECOMMENDATION},
        }
    _span(versions, series)
    return _with_context(series) if embed_context else series


def catalog(*, base: str, publisher: str, series: list[dict[str, Any]]) -> dict[str, Any]:
    """Project the whole platform as a DCAT 3 ``Catalog``.

    This is the single document a harvester (CKAN, data.europa.eu, dados.gov.br)
    would consume to index every asset this Data Mesh node publishes.
    """
    return _with_context(
        {
            "@id": identity.catalog_uri(base),
            "@type": "dcat:Catalog",
            "dct:title": "Event-Driven Data Product Platform Catalog",
            "dct:description": (
                "Base Data assets and Data Products published by the event-driven "
                "Data Mesh reference implementation."
            ),
            "dct:publisher": {
                "@id": identity.agent_uri(base, "platform"),
                "@type": "foaf:Agent",
                "foaf:name": publisher,
            },
            "dct:conformsTo": {"@id": "http://www.w3.org/ns/dcat#"},
            "dcat:service": [
                {
                    "@id": f"{base.rstrip('/')}/catalog#api",
                    "@type": "dcat:DataService",
                    "dct:title": "Catalog HTTP API",
                    # Normalized like every other identifier, so a trailing slash in
                    # CATALOG_BASE_URI does not publish a second IRI for one endpoint.
                    "dcat:endpointURL": {"@id": base.rstrip("/")},
                    "dcat:endpointDescription": {
                        "@id": f"{base.rstrip('/')}/openapi.json"
                    },
                }
            ],
            "dcat:dataset": series,
        }
    )


# --- 3. schema.org projection (web discovery) ---------------------------------


def schema_org_dataset(
    *,
    base: str,
    identifier: str,
    is_product: bool,
    version: int,
    value: float,
    created_at: datetime,
    description: str,
    keywords: list[str],
    owner_domain: str,
    sensitivity_level: str,
    reference_period: str,
    derived_from: list[str] | None = None,
) -> dict[str, Any]:
    """Project an asset as a schema.org ``Dataset`` for web-scale discovery.

    Kept separate from the DCAT projection on purpose: DCAT targets data-portal
    harvesters, schema.org targets search engines (Google Dataset Search indexes
    schema.org, not DCAT). Both are generated from the same source record, so
    they cannot drift.
    """
    asset_uri = _version_uri(base, identifier, is_product, reference_period, version)
    document: dict[str, Any] = {
        "@context": "https://schema.org/",
        "@type": "Dataset",
        "@id": asset_uri,
        "name": f"{identifier} {reference_period} (v{version})",
        "identifier": identifier,
        "description": description,
        "version": str(version),
        "keywords": keywords,
        "datePublished": _iso(created_at),
        "dateModified": _iso(created_at),
        "isAccessibleForFree": sensitivity_level == "public",
        "creator": {"@type": "Organization", "name": owner_domain},
        "publisher": {"@type": "Organization", "name": owner_domain},
        # A single indicator reading is a PropertyValue, which is how schema.org
        # models "this dataset measures this variable and it currently equals X".
        "variableMeasured": {
            "@type": "PropertyValue",
            "name": identifier,
            "value": value,
        },
        "distribution": {
            "@type": "DataDownload",
            "encodingFormat": "application/json",
            "contentUrl": asset_uri,
        },
        "temporalCoverage": reference_period,
    }
    if derived_from:
        # schema.org's `isBasedOn` is the closest term to composition lineage,
        # and it is the one Dataset Search actually surfaces.
        document["isBasedOn"] = [{"@type": "Dataset", "@id": uri} for uri in derived_from]
    return document


def _with_context(document: dict[str, Any]) -> dict[str, Any]:
    """Prepend the namespace prefixes used by the idiomatic DCAT projections."""
    return {"@context": {**PREFIXES}, **document}
