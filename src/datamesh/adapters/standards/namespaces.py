"""Standard vocabulary namespaces and the platform's JSON-LD context.

Why a ``@context`` instead of restructuring the models: JSON-LD lets an existing,
plain JSON document become RDF by *declaring* what its keys mean, rather than by
rewriting it. Every field name already used by ``domain/metadata.py`` is mapped
here onto a standard URI, so the exact payload the API has always returned
becomes machine-interoperable with a single added key.

Where an existing standard genuinely does not cover a concept, we mint a term in
our own ``edp:`` namespace and declare it in the same context. This is not a
failure to follow standards -- it is the mechanism standards profiles themselves
use (DCAT-AP reuses dcterms/foaf/adms and mints its own terms the same way).
"""

from __future__ import annotations

import inspect
from dataclasses import dataclass
from typing import Any

from datamesh.domain.metadata import ApplicableLaw, UpdateFrequency, require_aligned

# --- Established vocabularies -------------------------------------------------
DCAT = "http://www.w3.org/ns/dcat#"
DCT = "http://purl.org/dc/terms/"
PROV = "http://www.w3.org/ns/prov#"
FOAF = "http://xmlns.com/foaf/0.1/"
SCHEMA = "https://schema.org/"
DQV = "http://www.w3.org/ns/dqv#"
ADMS = "http://www.w3.org/ns/adms#"
SKOS = "http://www.w3.org/2004/02/skos/core#"
ODRL = "http://www.w3.org/ns/odrl/2/"
XSD = "http://www.w3.org/2001/XMLSchema#"
# The quality dimensions of the DQV Note's appendix (Zaveri et al., 2016): DQV names
# dimensions through it, and leaves metrics to their publishers.
LDQD = "http://www.w3.org/2016/05/ldqd#"
# ProvONE extends PROV-O with the prospective/retrospective workflow
# distinction. Included as an *optional profile* on top of PROV-O, not as the
# primary serialization: the conceptual model is exactly right for this
# platform, but the specification has seen little adoption outside the
# scientific-workflow community and never became a W3C standard.
PROVONE = "http://purl.dataone.org/provone/2015/01/15/ontology#"
# The W3C RDF Data Cube vocabulary, and the SDMX content-oriented concepts in RDF that
# give its statistical projection a period and a value (ADR 0009, decision 2).
QB = "http://purl.org/linked-data/cube#"
SDMX_DIMENSION = "http://purl.org/linked-data/sdmx/2009/dimension#"
SDMX_MEASURE = "http://purl.org/linked-data/sdmx/2009/measure#"
#: The W3C Data Privacy Vocabulary 2.3 (a Community Group report, not a W3C Standard) and
#: its locations: the relation "this law applies", its "not applicable", and Brazil as a
#: jurisdiction (ADR 0010).
DPV = "https://w3id.org/dpv#"
DPV_LOC = "https://w3id.org/dpv/loc#"
#: What a cube conforms to: the Recommendation, at its dated, immutable URI.
DATA_CUBE_RECOMMENDATION = "https://www.w3.org/TR/2014/REC-vocab-data-cube-20140116/"

# --- This platform's own namespace --------------------------------------------
#: The platform's permanent identifier (ADR 0006): the dissertation's title and this
#: repository's name, so it names one work and claims nothing generic in the shared
#: w3id.org registry. It redirects to GitHub Pages deployed from this repository (#155).
NAMESPACE = "https://w3id.org/event-driven-data-product-architecture/"
#: The vocabulary of the terms this platform mints; ``edp`` is only its local prefix.
EDP = f"{NAMESPACE}vocab#"
#: The reverse-DNS form of ``NAMESPACE``, which CloudEvents recommends as the prefix of an
#: event ``type``: derived, so the two cannot disagree.
EVENT_TYPE_PREFIX = f"org.w3id.{NAMESPACE.removeprefix('https://w3id.org/').strip('/')}."

#: Every class and property minted in ``edp:``, declared once. A published document may
#: use an ``edp:`` class or predicate only if it is listed here, as what it is, so a
#: misspelling cannot mint a new term unnoticed (tests/unit/test_projections.py); this is
#: also the vocabulary the namespace resolves to (``docs/vocab.ttl``, ADR 0006).
EDP_CLASSES = frozenset({"ControlPlaneEvent", "UnexpressedRule"})
EDP_PROPERTIES = frozenset(
    {
        # the native payload's own keys (TERM_MAP)
        "compression",
        "dataQualityScore",
        "qualityStatus",
        "accessControl",
        "baseDataId",
        "ruleId",
        "ruleVersion",
        "triggeredBy",
        "triggeredByVersion",
        "observationValue",
        "metadata",
        "technical",
        "operational",
        "business",
        "governance",
        # the DCAT and PROV projections
        "periodCount",
        "versionCount",
        "appliesToProduct",
        "sourceConnector",
    }
)
#: Individuals minted in ``edp:``, each with its class: only what no authority defines. A
#: value an authority defines is published as the authority's concept (``FREQUENCY_MAP``,
#: ``ACCESS_RIGHTS_MAP``); a metric is the platform's own, since DQV leaves metrics to
#: their publishers.
EDP_INDIVIDUALS: dict[str, str] = {
    "completenessMetric": f"{DQV}Metric",
    "dataQualityScoreMetric": f"{DQV}Metric",
    # A rule a published schema states and cannot express (ADR 0013, decision 5).
    "alignedLineage": f"{EDP}UnexpressedRule",
}

#: The dimension each metric measures, where it measures one (``dqv:inDimension``). The
#: data quality score aggregates checks across dimensions, so it names none.
METRIC_DIMENSIONS: dict[str, str] = {"completenessMetric": f"{LDQD}completeness"}


def statement(function: Any) -> str:
    """A validator's rule in words: the first paragraph of its docstring, on one line.

    One source for the words, so the schema's statement and the vocabulary's definition
    of a stated rule cannot drift from the code that enforces it.
    """
    paragraph = inspect.cleandoc(function.__doc__ or "").split("\n\n", 1)[0]
    return " ".join(paragraph.split())


#: What each ``edp:`` term means: one entry for every class, property and individual
#: above, published as its ``rdfs:comment`` in the vocabulary document.
EDP_DEFINITIONS: dict[str, str] = {
    "ControlPlaneEvent": (
        "A control-plane notification that a version of Base Data or of a Data Product"
        " was written. A recalculation is started by one (prov:wasStartedBy)."
    ),
    "UnexpressedRule": (
        "A rule that the platform enforces on a document and that the document's"
        " published JSON Schema cannot express. The schema states each one in its"
        " x-edp-unexpressedRules keyword, with the members the rule relates, so that a"
        " reader's program finds it."
    ),
    "alignedLineage": statement(require_aligned),
    "compression": "The compression of the stored data, if any.",
    "dataQualityScore": "The data quality score of a version, from 0 to 100.",
    "qualityStatus": (
        "Where a version stands in quality checking: pending, validated or failed."
    ),
    "accessControl": (
        "The name of the access-control policy that governs an asset. The catalog"
        " publishes the policy itself in ODRL (odrl:hasPolicy)."
    ),
    "applicableLaws": (
        "The laws a version of Base Data or of a Data Product can declare as applying to"
        " it (dpv:hasApplicableLaw), and dpv:NotApplicable for none. It states which laws"
        " bind the version, never that they are met."
    ),
    "baseDataId": (
        "The identifier of the Base Data series that an entry of a composition lineage"
        " used."
    ),
    "ruleId": "The identifier of the business rule that computed a Data Product version.",
    "ruleVersion": (
        "The version of the business rule that computed a Data Product version."
    ),
    "triggeredBy": (
        "The identifier of the Base Data series whose update started the recalculation"
        " that produced a Data Product version."
    ),
    "triggeredByVersion": (
        "The version of the Base Data series whose update started the recalculation"
        " that produced a Data Product version."
    ),
    "observationValue": (
        "The value a version records: an observation for Base Data, the computed"
        " indicator for a Data Product."
    ),
    "metadata": (
        "The metadata of a version, in four dimensions: technical, operational,"
        " business and governance."
    ),
    "technical": (
        "The technical dimension of a version's metadata: its source, format and schema."
    ),
    "operational": (
        "The operational dimension of a version's metadata: its freshness and quality."
    ),
    "business": (
        "The business dimension of a version's metadata: its domain, description and"
        " tags."
    ),
    "governance": (
        "The governance dimension of a version's metadata: its owner, sensitivity,"
        " access control and compliance."
    ),
    "periodCount": "The number of reference periods a dataset series has.",
    "versionCount": (
        "The number of versions a dataset holds, or a dataset series across its periods."
    ),
    "appliesToProduct": "The Data Product series a business rule (a prov:Plan) computes.",
    "sourceConnector": (
        "The source an ingestion activity read from, as its connector names it."
    ),
    "completenessMetric": (
        "The share, from 0 to 1, of what a version's definition requires that the"
        " version has: for a Data Product, the dependencies of its definition that its"
        " composition lineage covers; for Base Data, the required fields of its"
        " observation."
    ),
    "dataQualityScoreMetric": (
        "The metric of the data quality score that a version's operational metadata"
        " records, from 0 to 100."
    ),
}

# --- Controlled vocabularies reused instead of inventing our own --------------
# The EU Authority Tables are the vocabularies DCAT-AP mandates; reusing them is
# what makes `dct:accessRights` comparable across catalogs instead of a free string.
EU_ACCESS_RIGHT = "http://publications.europa.eu/resource/authority/access-right/"
EU_FREQUENCY = "http://publications.europa.eu/resource/authority/frequency/"

#: ``sensitivity_level`` -> EU Access Right concept. RESTRICTED maps to NON_PUBLIC
#: rather than RESTRICTED because the authority table's RESTRICTED means "available
#: under conditions", which is not what an internal sensitivity flag asserts.
ACCESS_RIGHTS_MAP: dict[str, str] = {
    "public": f"{EU_ACCESS_RIGHT}PUBLIC",
    "internal": f"{EU_ACCESS_RIGHT}NON_PUBLIC",
    "restricted": f"{EU_ACCESS_RIGHT}NON_PUBLIC",
}

#: ``update_frequency`` -> EU Frequency concept, one entry per value the domain allows
#: (``UpdateFrequency``), so no value is ever published as a term nobody defined.
#: ``on_demand`` is the table's AS_NEEDED, "updated as deemed necessary": a product is
#: recalculated when an input changes, and a source without a schedule is updated when its
#: producer decides. The platform defines no frequency of its own (#134).
FREQUENCY_MAP: dict[UpdateFrequency, str] = {
    "daily": f"{EU_FREQUENCY}DAILY",
    "weekly": f"{EU_FREQUENCY}WEEKLY",
    "monthly": f"{EU_FREQUENCY}MONTHLY",
    "quarterly": f"{EU_FREQUENCY}QUARTERLY",
    "annual": f"{EU_FREQUENCY}ANNUAL",
    "irregular": f"{EU_FREQUENCY}IRREG",
    "continuous": f"{EU_FREQUENCY}CONT",
    "on_demand": f"{EU_FREQUENCY}AS_NEEDED",
}

#: The LGPD (Lei nº 13.709/2018), named by the URN LexML Brasil issues for it: DPV 2.3 has
#: no Brazilian law, and an authority already identifies this one, so the platform coins
#: no IRI for it (ADR 0010, decision 3).
LGPD = "urn:lex:br:federal:lei:2018-08-14;13709"

#: ``applicable_laws`` -> the IRI each code is published as, one entry per code the
#: domain allows (``ApplicableLaw``). ``not_applicable`` is DPV's own "not applicable",
#: the object of ``dpv:hasApplicableLaw`` as DPV's idiom puts it.
LAW_MAP: dict[ApplicableLaw, str] = {
    "lgpd": LGPD,
    "not_applicable": f"{DPV}NotApplicable",
}


@dataclass(frozen=True)
class Law:
    """What the scheme states about a law no vocabulary describes (a ``dpv:Law``)."""

    title: str  # in the law's own language
    language: str
    notation: str
    jurisdiction: str
    page: str


#: The laws of ``LAW_MAP`` that the scheme describes itself, since DPV does not.
LAWS: dict[str, Law] = {
    LGPD: Law(
        title="Lei Geral de Proteção de Dados Pessoais",
        language="pt",
        notation="Lei nº 13.709/2018",
        jurisdiction=f"{DPV_LOC}BR",
        page=f"https://www.lexml.gov.br/urn/{LGPD}",
    ),
}

#: Concept schemes minted in ``edp:``, each with its top concepts: the codes a member
#: allows, as the IRIs they are published as. The scheme is versioned by the record
#: schemas that enumerate its codes (ADR 0010, decision 5).
EDP_SCHEMES: dict[str, tuple[str, ...]] = {"applicableLaws": tuple(LAW_MAP.values())}

#: Namespace prefixes emitted at the top of every JSON-LD document we publish.
PREFIXES: dict[str, str] = {
    "dcat": DCAT,
    "dct": DCT,
    "prov": PROV,
    "foaf": FOAF,
    "schema": SCHEMA,
    "dqv": DQV,
    "adms": ADMS,
    "skos": SKOS,
    "odrl": ODRL,
    "xsd": XSD,
    "provone": PROVONE,
    "ldqd": LDQD,
    "qb": QB,
    "sdmx-dimension": SDMX_DIMENSION,
    "sdmx-measure": SDMX_MEASURE,
    "dpv": DPV,
    "edp": EDP,
}

#: Field-level mapping from this platform's own JSON keys to standard URIs.
#:
#: Read this table as the answer to "which standard covers which of our four
#: metadata dimensions": ``dct:``/``dcat:`` cover technical + business,
#: ``dct:``/``odrl:`` cover governance, ``prov:`` covers provenance and lineage,
#: and ``operational`` is the dimension no standard fully covers -- freshness
#: maps cleanly, but ``quality_status`` and ``data_quality_score`` fall back to
#: ``edp:`` (with ``dqv:`` used for the quality *measurement* in dcat.py).
TERM_MAP: dict[str, Any] = {
    # technical
    "source_system": {"@id": "dct:source"},
    "storage_format": {"@id": "dcat:mediaType"},
    "compression": {"@id": f"{EDP}compression"},
    "schema_version": {"@id": "dct:conformsTo"},
    # operational
    # A code (a closed set) is a term below, mapped to the authority's concept the DCAT
    # projection publishes. Declared as "@id" it would be an IRI relative to the
    # document, which nobody defines (#198).
    "update_frequency": {"@id": "dct:accrualPeriodicity", "@type": "@vocab"},
    **{str(code): iri for code, iri in FREQUENCY_MAP.items()},
    "last_refresh": {"@id": "dct:modified", "@type": "xsd:dateTime"},
    "data_quality_score": {"@id": f"{EDP}dataQualityScore"},
    "quality_status": {"@id": f"{EDP}qualityStatus"},
    # business ("domain" is not here: it depends on the catalog, see json_ld_context)
    "description": {"@id": "dct:description"},
    "semantic_tags": {"@id": "dcat:keyword", "@container": "@set"},
    # governance
    "owner_domain": {"@id": "dct:publisher"},
    "sensitivity_level": {"@id": "dct:accessRights", "@type": "@vocab"},
    **ACCESS_RIGHTS_MAP,
    "access_control": {"@id": f"{EDP}accessControl"},
    "applicable_laws": {
        "@id": "dpv:hasApplicableLaw",
        "@type": "@vocab",
        "@container": "@set",
    },
    **{str(code): iri for code, iri in LAW_MAP.items()},
    # DPV's relation for "situations where the context is not applicable": here, a law
    # that an input carries and the product does not, with the reason (ADR 0011).
    "laws_not_inherited": {"@id": "dpv:hasApplicability", "@container": "@set"},
    "law": {"@id": "dct:subject", "@type": "@vocab"},
    "reason": {"@id": "dct:description"},
    # provenance
    "extraction_timestamp": {"@id": "prov:generatedAtTime", "@type": "xsd:dateTime"},
    "reference_period": {"@id": "dct:temporal"},
    "raw_data_pointer": {"@id": "prov:atLocation", "@type": "@id"},
    # composition lineage: each entry is a qualified PROV usage, which is the
    # only PROV construct able to say "this exact version, used at this instant".
    "composition_lineage": {"@id": "prov:qualifiedUsage", "@container": "@set"},
    "base_data_id": {"@id": f"{EDP}baseDataId"},
    "timestamp_used": {"@id": "prov:atTime", "@type": "xsd:dateTime"},
    # the business rule identity: PROV models exactly this as a Plan
    "rule_id": {"@id": f"{EDP}ruleId"},
    "rule_version": {"@id": f"{EDP}ruleVersion"},
    # the Base Data update that started the run (D-005). The PROV document states it as
    # prov:wasStartedBy, whose subject is the run; here the subject is the product
    # version itself, so PROV's term does not apply and the fact gets edp: terms.
    "triggered_by": {"@id": f"{EDP}triggeredBy"},
    "triggered_by_version": {"@id": f"{EDP}triggeredByVersion"},
    # shared
    "version": {"@id": "dcat:version"},
    "value": {"@id": f"{EDP}observationValue"},
    "product_id": {"@id": "dct:identifier"},
    "created_at": {"@id": "dct:issued", "@type": "xsd:dateTime"},
    "metadata": {"@id": f"{EDP}metadata"},
    "technical": {"@id": f"{EDP}technical"},
    "operational": {"@id": f"{EDP}operational"},
    "business": {"@id": f"{EDP}business"},
    "governance": {"@id": f"{EDP}governance"},
    "provenance": {"@id": "prov:has_provenance"},
}


def theme_uri(base: str, domain: str) -> str:
    """The concept a business domain is published as, in this catalog."""
    return f"{base.rstrip('/')}/themes/{domain}"


def json_ld_context(base: str) -> dict[str, Any]:
    """Return the full ``@context`` served at ``GET /context.jsonld``.

    Published as a standalone, dereferenceable document so consumers can resolve
    our terms without hard-coding them -- the same way DCAT-AP publishes its own.

    A domain is a free string, so it cannot be a term. Its definition carries a context
    of its own, in which any value is a concept under this catalog's themes. That context
    starts from ``null``: otherwise a domain named like a key or a code, "business" or
    "public", would expand to that term. It declares ``domain`` again because a JSON-LD
    1.1 processor reads the value's type from it.
    """
    theme = {"@id": f"{DCAT}theme", "@type": "@vocab"}
    scoped = [None, {"@vocab": theme_uri(base, ""), "domain": theme}]
    return {**PREFIXES, **TERM_MAP, "domain": {**theme, "@context": scoped}}
