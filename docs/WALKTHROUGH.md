# Walkthrough: the GDP case

**Question:** what does the platform do, step by step, when one of its sources changes? It is shown
on the qualification's case study, a monthly GDP indicator. **Reader:** an evaluator with the stack
running ([`DEPLOYMENT.md`](DEPLOYMENT.md) starts it). It is source material for the case study
(Ch. 5). Every step names the test that proves it, so nothing here rests on the walkthrough alone.

## The case

One Data Product, `monthly_gdp`, computed by the rule `calc_gdp_weighted_avg` v2.1 (Eq. 4.1):

> GDP = 0.4 × industrial production + 0.6 × services revenue

Its two inputs are Base Data assets, read from sources of different formats by four connectors:

| Connector | Source | Base Data | Period | Value |
|---|---|---|---|---|
| `csv_industrial` | `data/industrial_production.csv`, last row | `base_industrial_production` | 2026-01 | 112.5 |
| `txt_services` | `data/services_revenue.txt`, pipe-delimited, last line | `base_services_revenue` | 2026-01 | 340.8 |
| `api_industrial` | Mock REST API | `base_industrial_production` | 2026-02 | 121.7 |
| `api_industrial_revision` | Mock REST API, a corrected figure | `base_industrial_production` | 2026-01 | 113.0 |

Every reading is a new, immutable version of its Base Data for one reference period (ADR 0003). A
corrected January figure is January's next revision, never an overwrite.

The steps follow the qualification's evaluation scenario (§5.3). Writes go to the ingestion plane
(`:8000`), and reads to the catalog (`:8001`). Nothing is ever sent to the orchestrator: it reacts to
Kafka events on its own. Version numbers below assume a fresh stack; on one with history they are
higher, and everything else is the same.

## 1. January's inputs arrive

```bash
curl -X POST http://localhost:8000/ingest/csv_industrial   # base_industrial_production 2026-01 v1 = 112.5
curl -X POST http://localhost:8000/ingest/txt_services     # base_services_revenue      2026-01 v1 = 340.8
curl http://localhost:8001/data-products/monthly_gdp/periods/2026-01
```

The catalog serves GDP for 2026-01 **v1 = 0.4 × 112.5 + 0.6 × 340.8 = 249.48**. Its
`composition_lineage` pins the exact inputs, `2026-01 v1` of both, each with the moment it was
read and the laws it is under. Services revenue is under the LGPD and GDP is not, so GDP's
`laws_not_inherited` names the law and says why it stops there (ADR 0011).

Each ingestion committed a version, then published `base_data.updated`. The orchestrator consumed
the event, found that `monthly_gdp` depends on that input, read each input's latest version *for the
event's period*, applied the rule, committed the product version, and published
`data_product.recalculated`. If the industrial event was handled before services revenue existed,
it was skipped; the services event then computed GDP.

## 2. February industrial production arrives, without February services revenue

```bash
curl -X POST http://localhost:8000/ingest/api_industrial   # base_industrial_production 2026-02 v1 = 121.7
curl -s -o /dev/null -w '%{http_code}\n' http://localhost:8001/data-products/monthly_gdp/periods/2026-02
curl -s http://localhost:9100/metrics | grep '^datamesh_recalculations_skipped_total'
```

The answer is **404: there is no GDP for 2026-02**. A product value is computed from inputs of one
period only. February has no services revenue, so the orchestrator skips the period and counts the
skip (`datamesh_recalculations_skipped_total`), instead of publishing a value that mixes February
industry with January services (D-010, ADR 0003). January's GDP is untouched.

## 3. January's industrial figure is corrected

```bash
curl -X POST http://localhost:8000/ingest/api_industrial_revision   # base_industrial_production 2026-01 v2 = 113.0
curl http://localhost:8001/data-products/monthly_gdp/periods/2026-01
```

Without any manual step, January gets its next revision: **v2 = 0.4 × 113.0 + 0.6 × 340.8 =
249.68**. Compare the two revisions' lineage:

| Input | January GDP v1 | January GDP v2 |
|---|---|---|
| `base_industrial_production` | 2026-01 v1 | 2026-01 **v2** |
| `base_services_revenue` | 2026-01 v1 | 2026-01 v1, the identical entry |

The lineage alone names the correction: the two revisions differ in exactly the input that was
revised. v2 also records what started it (`triggered_by`: the industrial 2026-01 v2 event). v1 is
still served, unchanged:

```bash
curl http://localhost:8001/data-products/monthly_gdp/periods/2026-01/versions/1
```

## 4. Audit what happened

```bash
curl http://localhost:8001/data-products/monthly_gdp/history
curl http://localhost:8001/data-products/monthly_gdp/periods/2026-01/versions/2/prov
```

The history lists every version, by period and then revision. The second document is the same
execution in W3C PROV-O. It answers the auditor's question from one HTTP response: which exact
input versions were read and when, under which rule version, and started by which event. How that
maps onto PROV-O, DCAT 3 and OpenLineage is [`METADATA_STANDARDS.md`](METADATA_STANDARDS.md).

## What proves each step

| Step | Test |
|---|---|
| 1–4, in this order, over the running stack | `tests/e2e/test_gdp_propagation.py` (#63): the values, the skip and its count, the lineage diff, the trigger, the unchanged v1 |
| Versions count revisions per period; the trigger's period is the product's | `tests/integration/test_write_path.py` |
| The history, the per-period reads and the SQL views | `tests/integration/test_catalog_reads.py` |
| A product cannot mix periods (rejected by validation) | `tests/unit/test_metadata.py`, `tests/unit/test_events.py` |

## All of it in one command

```bash
uv run python scripts/trigger_demo.py
```

The demo runs steps 1 to 4 in this order and prints each result. It then prints the same version
as JSON-LD, DCAT, PROV-O and OpenLineage, and the lineage Marquez received, if Marquez is running.

It waits for the control plane as any consumer would, never for a fixed time. After an ingest that
changes January, it reads `data_product.recalculated` (through Kafka's host listener, `localhost:29092`)
until the version whose lineage holds that reading is announced. February's skip announces nothing,
so the demo shows it after the revision: both readings are `base_industrial_production`, one key and
one partition, so the orchestrator handled February first. The `e2e` CI job runs the demo, which
exits non-zero if an announcement does not arrive within 30 seconds.

## Adding readings

The file connectors read the **last** row of their file, and the files are copied into the image,
so a new row takes a rebuild. Giving February its services revenue completes February:

```bash
echo "services_revenue|2026-02|352.1" >> data/services_revenue.txt
docker compose build api && docker compose up -d api
curl -X POST http://localhost:8000/ingest/txt_services   # base_services_revenue 2026-02 v1 = 352.1
curl http://localhost:8001/data-products/monthly_gdp/periods/2026-02   # v1 = 0.4 × 121.7 + 0.6 × 352.1 = 259.94
git checkout data/services_revenue.txt   # put the sample back
```

The mock API connectors are canned readings registered in `src/datamesh/adapters/sources/registry.py`.
Another reading is another registration of the same class. A new source *format* is a new connector
class ([`CONTRIBUTING.md`](../CONTRIBUTING.md#where-everything-lives)).
