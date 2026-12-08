"""W3C PROV-O projection: the semantic provenance layer.

This module is where the dissertation's central claim becomes a standard
serialization. Three PROV constructs carry the whole argument:

``prov:Plan``
    The dissertation's rule that "metadata stores the rule id and version, never
    the formula itself" *is* PROV's Plan concept: an activity references the
    recipe it followed instead of inlining it. ``DataProductDefinition`` is that
    Plan -- the **prospective** provenance.

``prov:qualifiedUsage``
    A plain ``prov:used`` can only say "this run consumed that asset".
    ``CompositionLineageEntry`` says *which exact version, read at which instant*,
    and ``prov:Usage`` is the only PROV construct able to carry that. Every
    ``composition_lineage`` entry becomes one qualified usage -- the
    **retrospective** provenance.

``prov:wasStartedBy``
    PROV relates an activity to the *entity that started it*. Modelling the
    ``base_data.updated`` message as a first-class ``prov:Entity`` makes the
    event-driven control plane itself auditable: the provenance graph records not
    only what was computed from what, but *what caused the computation to run* --
    which a batch pipeline harvested by a lineage scanner cannot express.

The prospective/retrospective distinction is ProvONE's contribution, and this
platform already implemented it structurally before naming it: the static
``DataProductDefinition`` is the specification, each ``DataProductRecord`` is one
execution of it. We therefore additionally type resources with ProvONE classes
(``provone:Program``, ``provone:Execution``), which are proper subclasses of the
PROV-O ones -- a consumer that ignores ProvONE still gets valid PROV.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from datamesh.adapters.standards import identity
from datamesh.adapters.standards.namespaces import PREFIXES
from datamesh.domain.metadata import BaseDataMetadata, DataProductMetadata


def _typed(value: datetime) -> dict[str, str]:
    return {"@type": "xsd:dateTime", "@value": value.isoformat()}


def _bundle(
    bundle_uri: str, describes_uri: str, graph: list[dict[str, Any]]
) -> dict[str, Any]:
    """Emit a set of PROV statements together with a citable ``prov:Bundle`` node.

    A bundle is PROV's own construct for "provenance of provenance": it makes the
    description itself citable and attributable, which is what an audit needs.

    Trade-off, deliberately resolved in favour of interoperability: putting
    ``@id`` alongside ``@graph`` would turn the document into a JSON-LD *named
    graph*, which is arguably the more faithful rendering of a bundle -- but
    plain-``Graph`` parsers (the common case, including rdflib's default) load
    only the default graph and would silently read **zero** statements from it.
    Since the entire purpose of publishing a standard serialization is that other
    tools can read it, the statements go in the default graph and the bundle is
    described as an ordinary node within it.

    The version links to its bundle with PROV-AQ's ``prov:has_provenance``, stated from
    the bundle's node with ``@reverse``: PROV has no term for "this bundle describes
    that entity", only its inverse, which the upstream entities of a product use too.
    """
    return {
        "@context": {**PREFIXES},
        "@graph": [
            {
                "@id": bundle_uri,
                "@type": "prov:Bundle",
                "@reverse": {"prov:has_provenance": {"@id": describes_uri}},
                "dct:isPartOf": {"@id": describes_uri},
            },
            *graph,
        ],
    }


def control_plane_event_uri(
    base: str, event_type: str, entity_id: str, reference_period: str, version: int
) -> str:
    """URI of the control-plane message that triggered an activity."""
    return (
        f"{base.rstrip('/')}/events/{event_type}/{entity_id}/{reference_period}/{version}"
    )


def software_agent(base: str, slug: str, label: str) -> dict[str, Any]:
    """A platform service, as a ``prov:SoftwareAgent``."""
    return {
        "@id": identity.agent_uri(base, slug),
        "@type": ["prov:SoftwareAgent", "prov:Agent"],
        "foaf:name": label,
    }


def plan(
    *,
    base: str,
    rule_id: str,
    rule_version: str,
    product_id: str,
    dependencies: list[str],
) -> dict[str, Any]:
    """The **prospective** provenance: the versioned recipe, and its declared inputs.

    Typed as both ``prov:Plan`` and ``provone:Program``. The declared dependencies
    become ``provone:Port``s, which is the standard way to say "this program
    expects these inputs" *before* any execution exists -- exactly what
    ``DataProductDefinition.dependencies`` already encodes and what the
    orchestrator matches events against.
    """
    plan_id = identity.plan_uri(base, rule_id, rule_version)
    return {
        "@id": plan_id,
        "@type": ["prov:Plan", "prov:Entity", "provone:Program"],
        "dct:identifier": rule_id,
        "dcat:version": rule_version,
        "dct:title": f"Business rule '{rule_id}' ({rule_version})",
        "dct:description": (
            "Executable business rule resolved from the application-layer registry. "
            "The formula is intentionally not serialized: metadata references the "
            "rule identity, the implementation stays versioned in code."
        ),
        "edp:appliesToProduct": {"@id": identity.product_series_uri(base, product_id)},
        "provone:hasInPort": [
            {
                "@id": f"{plan_id}/ports/{dependency}",
                "@type": "provone:Port",
                "dct:identifier": dependency,
                "edp:baseDataId": dependency,
            }
            for dependency in dependencies
        ],
        "provone:hasOutPort": [
            {
                "@id": f"{plan_id}/ports/{product_id}",
                "@type": "provone:Port",
                "dct:identifier": product_id,
            }
        ],
    }


def base_data_provenance(
    *,
    base: str,
    base_data_id: str,
    version: int,
    value: float,
    created_at: datetime,
    metadata: BaseDataMetadata,
) -> dict[str, Any]:
    """PROV-O bundle for one Base Data version (an ingestion execution).

    Note the attribution: the *entity* is attributed to the external source
    system, while the *activity* is associated with the platform's ingestion
    service. That split is what preserves the "high-fidelity source preservation"
    claim -- the platform never presents itself as the origin of a raw reading.
    """
    period = metadata.provenance.reference_period
    entity_uri = identity.base_data_version_uri(base, base_data_id, period, version)
    activity_uri = identity.ingestion_run_uri(base, base_data_id, period, version)
    source_agent_uri = identity.agent_uri(
        base, f"source/{metadata.technical.source_system}"
    )
    extraction = metadata.provenance.extraction_timestamp

    graph: list[dict[str, Any]] = [
        {
            "@id": entity_uri,
            "@type": ["prov:Entity", "dcat:Dataset", "provone:Data"],
            "dct:identifier": base_data_id,
            "dcat:version": str(version),
            "edp:observationValue": value,
            "dct:temporal": period,
            "prov:wasGeneratedBy": {"@id": activity_uri},
            "prov:generatedAtTime": _typed(extraction),
            "prov:wasAttributedTo": {"@id": source_agent_uri},
            "prov:atLocation": {"@id": metadata.provenance.raw_data_pointer},
        },
        {
            "@id": activity_uri,
            "@type": ["prov:Activity", "provone:Execution"],
            "dct:title": f"Ingestion of {base_data_id} v{version}",
            "prov:startedAtTime": _typed(extraction),
            "prov:endedAtTime": _typed(created_at),
            "prov:wasAssociatedWith": {
                "@id": identity.agent_uri(base, "ingestion-service")
            },
            "prov:generated": {"@id": entity_uri},
            "edp:sourceConnector": metadata.technical.source_system,
        },
        software_agent(base, "ingestion-service", "Ingestion Service (api container)"),
        {
            "@id": source_agent_uri,
            # The external system is an Agent, not a SoftwareAgent of ours: we do
            # not control it and must not claim responsibility for its content.
            "@type": ["prov:Agent", "prov:Organization"],
            "foaf:name": metadata.technical.source_system,
        },
    ]
    if version > 1:
        # An immutable revision chain within the period: v2 revises v1 rather than
        # replacing it, and a revision of January never revises February.
        graph[0]["prov:wasRevisionOf"] = {
            "@id": identity.base_data_version_uri(base, base_data_id, period, version - 1)
        }
    return _bundle(f"{entity_uri}/prov", entity_uri, graph)


def product_provenance(
    *,
    base: str,
    product_id: str,
    version: int,
    value: float,
    created_at: datetime,
    metadata: DataProductMetadata,
    dependencies: list[str] | None = None,
    triggered_by: str | None = None,
    trigger_version: int | None = None,
) -> dict[str, Any]:
    """PROV-O bundle for one Data Product version: a single, specific execution.

    This answers the question "which data, at which times, produced this exact
    value?" -- for one particular run, not for the pipeline in general. Every
    upstream version is bound by a ``prov:Usage`` carrying the timestamp at which
    it was read, so re-running the rule against those exact entities must
    reproduce the value.
    """
    period = metadata.reference_period
    entity_uri = identity.product_version_uri(base, product_id, period, version)
    activity_uri = identity.recalculation_run_uri(base, product_id, period, version)
    plan_id = identity.plan_uri(base, metadata.rule_id, metadata.rule_version)
    orchestrator_uri = identity.agent_uri(base, "orchestrator")

    upstream_uris = [
        identity.base_data_version_uri(
            base, entry.base_data_id, entry.reference_period, entry.version
        )
        for entry in metadata.composition_lineage
    ]

    activity: dict[str, Any] = {
        "@id": activity_uri,
        "@type": ["prov:Activity", "provone:Execution"],
        "dct:title": f"Recalculation of {product_id} v{version}",
        "prov:endedAtTime": _typed(created_at),
        "prov:used": [{"@id": uri} for uri in upstream_uris],
        # Qualified usage is the only way to record *when* each exact version was
        # read; a bare prov:used would lose the auditable detail.
        "prov:qualifiedUsage": [
            {
                "@type": "prov:Usage",
                "prov:entity": {"@id": uri},
                "prov:atTime": _typed(entry.timestamp_used),
                "edp:baseDataId": entry.base_data_id,
                "dcat:version": str(entry.version),
            }
            for uri, entry in zip(
                upstream_uris, metadata.composition_lineage, strict=True
            )
        ],
        "prov:wasAssociatedWith": {"@id": orchestrator_uri},
        # Qualified association is what binds the run to the *versioned rule* it
        # followed, rather than merely to the service that executed it.
        "prov:qualifiedAssociation": {
            "@type": "prov:Association",
            "prov:agent": {"@id": orchestrator_uri},
            "prov:hadPlan": {"@id": plan_id},
        },
        "prov:generated": {"@id": entity_uri},
    }

    graph: list[dict[str, Any]] = [
        {
            "@id": entity_uri,
            "@type": ["prov:Entity", "dcat:Dataset", "provone:Data"],
            "dct:identifier": product_id,
            "dcat:version": str(version),
            "edp:observationValue": value,
            "dct:temporal": period,
            "prov:wasGeneratedBy": {"@id": activity_uri},
            "prov:generatedAtTime": _typed(created_at),
            "prov:wasAttributedTo": {"@id": orchestrator_uri},
            "prov:wasDerivedFrom": [{"@id": uri} for uri in upstream_uris],
            "prov:qualifiedDerivation": [
                {
                    "@type": "prov:Derivation",
                    "prov:entity": {"@id": uri},
                    "prov:hadActivity": {"@id": activity_uri},
                    "prov:hadPlan": {"@id": plan_id},
                }
                for uri in upstream_uris
            ],
        },
        activity,
        software_agent(
            base, "orchestrator", "Recalculation Orchestrator (orchestrator container)"
        ),
        plan(
            base=base,
            rule_id=metadata.rule_id,
            rule_version=metadata.rule_version,
            product_id=product_id,
            dependencies=dependencies
            or [e.base_data_id for e in metadata.composition_lineage],
        ),
    ]

    # The triggering event, as a first-class provenance entity. This is what makes
    # the event-driven control plane auditable rather than implicit. An event for
    # period P only ever recomputes P, so the trigger's period is the product's.
    if triggered_by is not None and trigger_version is not None:
        event_uri = control_plane_event_uri(
            base, "base_data.updated", triggered_by, period, trigger_version
        )
        activity["prov:wasStartedBy"] = {"@id": event_uri}
        graph.append(
            {
                "@id": event_uri,
                "@type": ["prov:Entity", "edp:ControlPlaneEvent"],
                "dct:type": "base_data.updated",
                "edp:baseDataId": triggered_by,
                "dcat:version": str(trigger_version),
                "prov:wasDerivedFrom": {
                    "@id": identity.base_data_version_uri(
                        base, triggered_by, period, trigger_version
                    )
                },
            }
        )

    if version > 1:
        # Versions count the revisions of one period, so v2 of January revises
        # January's v1, never another month's value.
        graph[0]["prov:wasRevisionOf"] = {
            "@id": identity.product_version_uri(base, product_id, period, version - 1)
        }

    # Upstream entities are referenced (not fully described) so the bundle stays
    # self-contained without duplicating each source's own provenance bundle.
    for uri, entry in zip(upstream_uris, metadata.composition_lineage, strict=True):
        graph.append(
            {
                "@id": uri,
                "@type": ["prov:Entity", "dcat:Dataset"],
                "dct:identifier": entry.base_data_id,
                "dcat:version": str(entry.version),
                "dct:temporal": entry.reference_period,
                "prov:has_provenance": {"@id": f"{uri}/prov"},
            }
        )

    return _bundle(f"{entity_uri}/prov", entity_uri, graph)
