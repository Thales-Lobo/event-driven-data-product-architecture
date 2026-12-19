# API reference

**Question:** which endpoint answers which question, and on which plane? **Reader:** a client
writing to the platform, or a consumer or auditor reading from it. This page is the map. The
OpenAPI documents are the authority for parameters and response schemas: <http://localhost:8000/docs>
for ingestion and <http://localhost:8001/docs> for the catalog.

## Two ports, two planes

| Plane | Port | Does |
|---|---|---|
| Ingestion (`api`) | `:8000` | Writes: runs connectors, persists Base Data, publishes events |
| Publication (`catalog`) | `:8001` | Reads only: current values, versions, history, and the same records in standard vocabularies |

The control plane (`orchestrator`) has no API. It reacts to events and serves only its Prometheus
metrics, on `:9100`. Why the planes are separate processes is
[`ARCHITECTURE.md`](ARCHITECTURE.md#three-planes-one-image).

## Writing: the ingestion plane (`:8000`)

| Method | Path | Answers |
|---|---|---|
| `GET` | `/connectors` | Which sources can I ingest from? |
| `POST` | `/ingest/{connector}` | Ingest one reading. Answers `202` with the `base_data.updated` event it published, without its CloudEvents envelope: the version's key (`base_data_id`, `reference_period`, `version`) and `occurred_at`. The value is read from the catalog. A reading that breaks the ingestion contract, such as an `update_frequency` outside the closed set, is a `422` |
| `GET` | `/health` | Is the plane up? |
| `GET` | `/metrics` | Prometheus metrics |

The connectors of the GDP case are `csv_industrial`, `txt_services`, `api_industrial` and
`api_industrial_revision` ([`WALKTHROUGH.md`](WALKTHROUGH.md#the-case)).

## Reading: the catalog (`:8001`)

Every version is addressed by its reference period `{P}` (`YYYY-MM`) and its revision `{v}` within
that period (ADR 0003). `{kind}` is `base-data` or `data-products`. Every native JSON endpoint also
accepts `?profile=jsonld`, which returns the identical payload plus `@context`, `@id` and `@type`.

### What exists?

| Path | Returns |
|---|---|
| `/base-data`, `/data-products` | Every asset (for products, every one computed at least once), with its latest period and version |
| `/catalog` | The whole catalog as one DCAT 3 `dcat:Catalog`, for a harvester |

### What is the value now?

| Path | Returns |
|---|---|
| `/{kind}/{id}` | The latest revision of the latest period, with its full metadata (and, for a product, its `composition_lineage`) |
| `/{kind}/{id}/periods/{P}` | The current value of one period: its latest revision |

### What exactly was cited?

| Path | Returns |
|---|---|
| `/{kind}/{id}/periods/{P}/versions/{v}` | One immutable version; it never changes once written |

### How did it change?

| Path | Returns |
|---|---|
| `/base-data/{id}/versions` | Every Base Data version, by period then revision |
| `/data-products/{id}/history` | Every product version, by period then revision, with its lineage and the event that triggered it |

### Why is it this value?

| Path | Returns |
|---|---|
| `/{kind}/{id}/periods/{P}/versions/{v}/prov` | W3C PROV-O for that one execution: the input versions read and when, the rule version, the triggering event |
| `/{kind}/{id}/prov` | The same, for the latest version |
| `/data-products/{id}/definition` | What *should* run: the product's declared inputs and versioned rule, as `prov:Plan` and `provone:Program` |
| `/data-products/{id}/openlineage` | The OpenLineage `COMPLETE` `RunEvent` of the latest version, identical to the one posted to Marquez (same derived `runId`) |

### In standard vocabularies

| Path | Returns |
|---|---|
| `/{kind}/{id}/dcat` | DCAT 3 `dcat:DatasetSeries`: one member per period |
| `/{kind}/{id}/periods/{P}/dcat` | DCAT 3 `dcat:Dataset` for one period, its revisions as versions |
| `/{kind}/{id}/periods/{P}/versions/{v}/dcat` | DCAT 3 `dcat:Dataset` for one revision |
| `/{kind}/{id}/odcs` | Bitol ODCS v3.2.0 data contract: what every version of the asset promises. Plain JSON, since the standard is not JSON-LD |
| `/data-products/{id}/odps` | Bitol ODPS v1.1.0 product document, from the product's definition: its input ports name each dependency's ODCS contract, and its output port the product's own. Plain JSON |
| `/data-products/{id}/cube` | W3C RDF Data Cube `qb:DataSet`, the series as statistics: one observation per period at its current revision, each naming that revision with `prov:wasDerivedFrom`. The DCAT series lists it as a distribution |
| `/{kind}/{id}/schema-org` | schema.org `Dataset`, for web search |
| `/context.jsonld` | The JSON-LD `@context` every document uses, dereferenceable |

These documents are `application/ld+json`, except the ODCS and ODPS documents, which are JSON. What each
maps, and why, is
[`METADATA_STANDARDS.md`](METADATA_STANDARDS.md).

### The catalog itself

| Path | Returns |
|---|---|
| `/health` | Is the plane up? |
| `/metrics` | Prometheus metrics |

Asking the catalog for something it does not have answers `404`, whether that is an unknown asset,
a period with no value, or a version not yet written. The catalog never writes, so no endpoint on
`:8001` accepts a body.
