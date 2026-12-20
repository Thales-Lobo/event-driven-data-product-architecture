# Testing

**Question:** how do we know the code does what the dissertation claims? **Reader:** a reviewer or
committee member weighing that evidence, and a developer adding a test. It is source material for
the evaluation's argument that the tests are adequate.

Three layers, each in its own directory, each answering a different question. A test proves a
claim of the dissertation only if it fails when that claim is broken, so every test here is
checked against a deliberate mutation before it is merged.

## The three layers

| Layer | Directory | What it exercises | Needs | Run it |
|---|---|---|---|---|
| Unit | `tests/unit/` | Domain models, events, rules, identity, the standards projections, connectors, the layering and plane rules on the import graph, the PLAN.md checker; no I/O | nothing | `uv run pytest -m unit` |
| Integration | `tests/integration/` | The write path, the consumer, the catalog's reads and routes, and the governance views against real Postgres 16 and Kafka 3.9 | Docker | `uv run pytest -m integration` |
| End-to-end | `tests/e2e/` | The running Compose stack, over HTTP only, through all three planes | the stack up | `uv run pytest -m e2e` |

- **Unit** tests import the code directly and never touch the network, a database or a broker.
- **Integration** tests start Postgres and Kafka once per session with
  [testcontainers](https://testcontainers.com/), using the images from `docker-compose.yml`
  (`tests/integration/conftest.py`). Each test gets truncated tables and its own topics, so tests
  never see each other's rows or events.
- **End-to-end** tests import nothing from the platform. They write only through the ingestion
  plane (:8000), and read only the catalog (:8001), the orchestrator's metrics (:9100) and the
  control plane's `data_product.recalculated` events (Kafka's host listener, :29092), so
  whatever they observe can only have crossed the control plane through Kafka. Start the stack
  first, waiting on its healthchecks:

  ```bash
  docker compose up --build --detach --wait api orchestrator catalog
  uv run pytest -m e2e
  docker compose down --volumes   # when done; this deletes the data
  ```

  | Variable | Default | Meaning |
  |---|---|---|
  | `E2E_INGESTION_URL` | `http://localhost:8000` | Ingestion plane |
  | `E2E_CATALOG_URL` | `http://localhost:8001` | Publication plane |
  | `E2E_METRICS_URL` | `http://localhost:9100` | Control plane's metrics, where a skipped recalculation shows |
  | `E2E_KAFKA_BOOTSTRAP` | `localhost:29092` | Kafka's listener for clients outside Compose |
  | `E2E_RECALCULATED_TOPIC` | `data_product.recalculated` | Where the control plane announces a recalculation |
  | `E2E_PROPAGATION_TIMEOUT` | `60` | Seconds to wait for the control plane to announce a recalculation |

## Conventions

- **The directory is the marker.** `tests/conftest.py` gives every test the marker of its
  directory, and a test outside `tests/<layer>/` is a usage error, so a test cannot forget its
  marker and `-m` always selects whole layers.
- **Strict by default** (`[tool.pytest.ini_options]` in `pyproject.toml`): warnings are errors,
  unknown markers and config keys are errors, imports use `importlib` mode, and async tests run
  under pytest-asyncio's `auto` mode. Tests are type-checked with `mypy --strict` like the code.
- **Wait on the event that answers, never poll.** The control plane is asynchronous, so an
  end-to-end test blocks, with a bound, on the `data_product.recalculated` event that announces
  the version it expects (`Announcements` in `tests/e2e/conftest.py`), then reads that version
  from the catalog. Readiness is Docker's (`docker compose up --wait`): the fixtures ask each
  plane once and fail at once. No assertion depends on the order in which differently keyed
  events are consumed (`CONTRIBUTING.md`, Waiting).
- **Prove an absence by the next announcement on its partition.** A skipped recalculation
  announces nothing. One Base Data's events share a key, hence a partition, and are handled in
  order, so once a later event of the same Base Data is announced, the skipped one has been
  handled, and the test asserts that nothing appeared. Step 2 of
  `tests/e2e/test_gdp_propagation.py` is proven by step 3's announcement. Its step 1 ingests
  services first so that the industrial event always computes: that announcement settles the
  industrial partition before step 2 begins.
- **Assert relative to what the platform returned.** End-to-end tests compare lineage with the
  versions their own ingestions returned, never with absolute version numbers, so they also hold on
  a stack that already has history.
- **Do not encode semantics already decided to change.** When an ADR has decided a change that is
  not implemented yet, choose a scenario whose outcome is the same before and after it, and put the
  case that differs, inverted, in the issue that makes the change. The GDP end-to-end test
  (#16) holds under both latest-wins and per-period products (ADR 0003) for this reason.

## Mutation checks in each PR

Every behavioural test is shown to fail on the code it guards before it is merged, and the PR body
records how: run against the previous version of the code, or with the guarded line changed (an
ordering reversed, a version off by one, a service stopped). A test that still passes with its
assertion removed, or against the broken code, is not a test of that behaviour.

Restoring a file within the same second and at the same size can leave a stale `.pyc` that Python
still trusts, so clear `__pycache__` after a mutation check.

These checks prove the claim a PR is about, including at the integration and end-to-end layers,
where no tool can run the stack. [Mutation score](#mutation-score) measures the unit suite as a
whole.

### Conformance is reported in two categories

A standard's own conformance check (the RDF Data Cube's integrity constraints, a DCTAP profile, a
specification's JSON Schema) is evidence only where it can see a violation. A constraint stated as a
query passes silently when the query matches nothing, so nineteen green checks can be nineteen
checks that never looked at anything. Every constraint that holds is therefore one of two things,
and the two are never added up (maintainer, 2026-12-15):

- **Verified by a negative control.** The document has what the constraint is about, and a minimal
  change that breaks exactly that constraint is reported as exactly that one. This is the mutation
  check above, applied to a query language.
- **Vacuously satisfied.** The document has nothing the constraint is about, so the constraint
  holds whatever the document says. That is true, and it is evidence of nothing.

Three rules keep the split honest:

- **No feature is added to make a constraint bite**, neither to the document nor to a control. A cube
  that gains slices only so that a constraint has something to check is the test dictating the
  artifact. Documented vacuity is honest, and manufactured coverage is not.
- **The category comes from the constraint, not from a list.** A query without its conditions asks
  whether the document has anything the constraint is about. If it finds nothing, the constraint is
  vacuous.
- **The categories cover every constraint.** A document that gains a feature, or a re-pin that adds a
  constraint, fails the test until a control exists.

**The RDF Data Cube** (`tests/unit/test_datacube.py`, #194): of the Recommendation's nineteen
constraints, **seven are verified and twelve are vacuous**.

| Category | Constraints | Why |
|---|---|---|
| Verified, by nine controls | IC-1, IC-2, IC-3, IC-4, IC-11, IC-12, IC-14 | The cube has data sets, a structure, a dimension, a measure and observations. IC-1 and IC-2 can be broken in two ways, by none or by more than one, so each has two controls |
| Vacuous | IC-7, IC-8, IC-9, IC-10, IC-18 | No slices |
| Vacuous | IC-15, IC-16, IC-17 | No measure dimension: the structure has one measure |
| Vacuous | IC-5, IC-19 | No coded dimension, so no code list. The period is a date |
| Vacuous | IC-6, IC-13 | No component is marked required or optional |

"Vacuous" is a claim too, since a query that could match nothing looks the same as an absent feature.
One test shows that the classification sees each feature when a graph has it. It uses a graph that is
no cube of the platform, and it proves nothing about conformance.

## Coverage

Coverage is gated **per architectural layer**, not as one total (#102). A single number cannot see
one layer regress while another improves: a drop in `domain/`, which carries the invariants, would
hide behind integration tests raising `infrastructure/`. Each layer in
[`ARCHITECTURE.md`](ARCHITECTURE.md#layers) has its own gate in `pyproject.toml`
(`[tool.datamesh.coverage]`), and `scripts/coverage_by_layer.py` fails when any layer is below it:

```bash
uv run pytest -m "unit or integration" --cov --cov-report=json:coverage.json
uv run pytest -m unit --cov --cov-report=json:coverage-unit.json
uv run python scripts/coverage_by_layer.py --all coverage.json --unit coverage-unit.json
```

| Layer | Measured by | Gate | Why this measure |
|---|---|---:|---|
| `domain` | unit only | 100% | No I/O: its claims must be proven by tests that cannot pass by accident through a database |
| `adapters/standards` | unit only | 99% | No I/O, as `domain` |
| `adapters/sources` | unit + integration | 85% | |
| `application` | unit + integration | 93% | The use cases are exercised against real Postgres and Kafka |
| `infrastructure` | unit + integration | 80% | |
| `config` | unit + integration | 100% | |
| `catalog` | unit + integration | 98% | Its routes are called in-process, over httpx's ASGI transport, against the integration Postgres (#119): media types, 404s, and which version each path resolves to |
| `api`, `orchestrator` | unit + integration | 59%, 0% | They run inside containers. The api's route models and its seed are also tested in-process; the rest is reached only by the end-to-end tests, which are not measured. The gates record this gap rather than hide it in a total |

- **A ratchet per layer.** Each gate is the layer's measured coverage, rounded down. The PR that
  improves a layer raises its gate, and the report says when one can be raised ("raise the gate to
  N"). Lowering a gate needs a reason recorded in the PR.
- **Every module is in exactly one layer.** The script fails on a file with code that no layer, or
  two, claims, and a unit test checks the map against the package. So the total cannot fall further
  than the layers do: it is reported (64.12% as of #102), not gated.
- **Coverage is branch coverage** (`branch = true`), computed as coverage.py does: covered lines
  and branches over all lines and branches. Its input is the `coverage json` of each run.
- **It follows greenlets** (`concurrency = ["greenlet", "thread"]`). SQLAlchemy's async engine
  runs its work in greenlets, and the tracer coverage.py uses on Python 3.12 does not follow a
  greenlet switch: without the setting, the 3.12 leg measured the catalog at 67.81% where 3.14
  measured 98.28% (#119).

Coverage measures what the tests *execute*, not what they *check*. Deleting
`tests/unit/test_metadata.py`, 52 tests of the domain's validation, leaves `domain` at 100%:
other unit tests execute the same lines. Whether the tests would notice a wrong line is what the
[mutation score](#mutation-score) measures.

## Mutation score

A *mutant* is the code with one small fault: `>` for `>=`, a string changed, an argument
dropped. The tests *kill* it when one of them fails. The mutation score is the share of mutants
killed. It rests on two hypotheses: programmers write code close to correct, and tests that detect
simple faults also detect the complex faults they combine into, the *coupling effect* (DeMillo,
Lipton and Sayward, 1978). It is the adequacy criterion of the field's surveys (Jia and Harman,
2011; Papadakis et al., 2019). Coverage says a line was executed; a killed mutant says it was
checked.

**How it runs.** [mutmut](https://github.com/boxed/mutmut) mutates the layers without I/O,
`domain`, `adapters/standards` (identity included) and the rule registry, and runs the unit tests
against each mutant (`[tool.mutmut]` in `pyproject.toml`). The `Mutation` workflow runs on every
push to `main` that touches them, weekly, and on demand. It writes the score per module to the job
summary and every mutant's status to an artifact. It takes about 25 seconds, but it is not a PR
check: the score is a measure to triage against, not a gate.

```bash
uv run mutmut run                                       # resumable; mutants/ is ignored by git
uv run mutmut results --all true > mutants/results.txt
uv run python scripts/mutation_report.py mutants/results.txt
uv run mutmut show <mutant>                             # the diff of one mutant
```

**How the score is computed** (`scripts/mutation_report.py`): detected (killed, timed out) over
detected plus undetected (survived, or no unit test reaches the function). Mutants that
`mypy --strict` rejects are left out. CI type-checks every PR, so such a change can never be
merged: it is *stillborn*, the treatment Papadakis et al. give a mutant the compiler rejects. An
equivalent mutant, one that changes no behaviour, counts as survived, so the score is a lower bound.

**What it cannot see.**

- mutmut mutates function bodies only. The domain's invariants are declarations on its models
  (`min_length=1` on `composition_lineage`, `extra="forbid"`, field constraints), so `domain`
  yields three mutants, its validators. The declarations are guarded by
  `tests/unit/test_metadata.py` and by the checks in each PR.
- The architecture tests (`tests/unit/test_architecture.py`) are left out of its runs
  (`[tool.mutmut]`). They read the import graph, and in mutmut's copy every mutated module
  imports mutmut itself. A mutant never changes an import, so they could kill none.
- A test runs against a mutant only from its body. A value computed while pytest *collects*, such
  as an argument of `@pytest.mark.parametrize`, is computed before any mutant is active, so it is
  checked against the original code only. Compute what a test asserts inside the test.

**Baseline** (#103, mutmut 3.10.0, `main` at f00e12c):

| Module | Mutants | Detected | Survived | No tests | Stillborn | Score |
|---|---:|---:|---:|---:|---:|---:|
| `domain.metadata` | 3 | 3 | 0 | 0 | 0 | 100.0% |
| `application.business_rules` | 16 | 8 | 2 | 0 | 6 | 80.0% |
| `adapters.standards.dcat` | 817 | 92 | 292 | 185 | 248 | 16.2% |
| `adapters.standards.prov` | 587 | 68 | 348 | 0 | 171 | 16.3% |
| `adapters.standards.openlineage` | 473 | 34 | 289 | 0 | 150 | 10.5% |
| `adapters.standards.identity` | 38 | 3 | 28 | 3 | 4 | 8.8% |
| **Total** | 1934 | 208 | 959 | 188 | 579 | 15.4% |

**After the triage** (#103, `main` after #125):

| Module | Mutants | Detected | Survived | No tests | Stillborn | Score |
|---|---:|---:|---:|---:|---:|---:|
| `domain.metadata` | 3 | 3 | 0 | 0 | 0 | 100.0% |
| `application.business_rules` | 16 | 8 | 2 | 0 | 6 | 80.0% |
| `adapters.standards.dcat` | 820 | 399 | 154 | 0 | 267 | 72.2% |
| `adapters.standards.identity` | 38 | 23 | 11 | 0 | 4 | 67.6% |
| `adapters.standards.prov` | 587 | 187 | 229 | 0 | 171 | 45.0% |
| `adapters.standards.openlineage` | 473 | 34 | 289 | 0 | 150 | 10.5% |
| **Total** | 1937 | 654 | 685 | 0 | 598 | 48.8% |

The baseline's survivors showed claims of the projections that no test checked, and the tests added
for #103 check them:

- a trailing slash on the base changes no identifier in any projection. This test found a defect,
  a second IRI for the catalog's API endpoint (#122);
- each document carries its version, when it was generated, by which agent, and from which inputs;
- the current version and the last period are the latest, which only a third element distinguishes
  from the second;
- the catalog and the schema.org document are pinned whole, because a harvester reads every term in
  them.

**After the vocabulary check** (#123):

| Module | Mutants | Detected | Survived | No tests | Stillborn | Score |
|---|---:|---:|---:|---:|---:|---:|
| `domain.metadata` | 3 | 3 | 0 | 0 | 0 | 100.0% |
| `application.business_rules` | 16 | 8 | 2 | 0 | 6 | 80.0% |
| `adapters.standards.dcat` | 820 | 543 | 10 | 0 | 267 | 98.2% |
| `adapters.standards.prov` | 589 | 399 | 19 | 0 | 171 | 95.5% |
| `adapters.standards.identity` | 38 | 23 | 11 | 0 | 4 | 67.6% |
| `adapters.standards.openlineage` | 473 | 34 | 289 | 0 | 150 | 10.5% |
| **Total** | 1939 | 1010 | 331 | 0 | 598 | 75.3% |

The vocabulary check parses one JSON-LD document of each kind the catalog publishes and fails on a
key a JSON-LD processor would drop, on a class or predicate its vocabulary does not define as what
it is used for, on a literal whose datatype XSD does not define, and on statements outside the
default graph. The terms are pinned offline from each vocabulary's published RDF
(`scripts/pin_vocabularies.py`). It found `prov:describes`, a term PROV never defined, in every
PROV document.

**After the OpenLineage validation** (#124):

| Module | Mutants | Detected | Survived | No tests | Stillborn | Score |
|---|---:|---:|---:|---:|---:|---:|
| `domain.metadata` | 3 | 3 | 0 | 0 | 0 | 100.0% |
| `application.business_rules` | 16 | 8 | 2 | 0 | 6 | 80.0% |
| `adapters.standards.dcat` | 820 | 543 | 10 | 0 | 267 | 98.2% |
| `adapters.standards.openlineage` | 578 | 390 | 12 | 0 | 176 | 97.0% |
| `adapters.standards.prov` | 589 | 399 | 19 | 0 | 171 | 95.5% |
| `adapters.standards.identity` | 38 | 23 | 11 | 0 | 4 | 67.6% |
| **Total** | 2044 | 1366 | 54 | 0 | 624 | 96.2% |

`tests/unit/test_openlineage.py` validates every event against the spec's JSON Schema and every
facet against the definition its `_schemaURL` points to, offline
(`scripts/pin_openlineage_schemas.py`). It also checks that each facet sits where its kind belongs,
under the name its schema gives it. It found three defects: a facet version that does not exist, a
job facet on datasets, and custom facets whose schemas were never published.

Later scores are in [`evaluation/metrics.csv`](evaluation/README.md#measures-over-time), not here: it
holds these four and one more at each milestone's close.

What survives, by kind:

| Kind | After #125 | After #123 | After #124 | Followed by |
|---|---:|---:|---:|---|
| A vocabulary term changed: a key, a class or a keyword (`"prov:hadActivity"` to `"PROV:HADACTIVITY"`, `"@id"` to `"XX@idXX"`) | 354 | 0 | 0 | Killed by #123 |
| An OpenLineage field dropped or changed, among them a product run's `inputs` | 283 | 283 | 0 | Killed by #124 |
| Human-readable text: titles, descriptions (the text, or the key that carries it), error messages | 22 | 22 | 28 | Nothing: the text is not a claim, and a test pinning it would check its spelling |
| Equivalent: no behaviour changes | 26 | 26 | 26 | Nothing, as below |

- `rstrip('/')` to `rstrip('XX/XX')` (17): the same for any base that does not end in `X`. Killing it
  would need a base chosen for mutmut's replacement string, not for a claim.
- `zip(..., strict=True)` relaxed (4, `prov`): both sequences are built from the same composition
  lineage, so their lengths cannot differ.

## In CI

| Job | Runs |
|---|---|
| `test (unit + integration, py3.14)` and `(py3.12)` | Both layers, then the unit layer alone, then the coverage gate per layer (its table is in the job summary), on the pinned and the minimum supported Python |
| `e2e (compose stack)` | Builds the image, starts the three planes with Postgres and Kafka, runs `-m e2e`, then `scripts/validate_standards.py` over the data they leave (every published document is valid RDF, and the auditor's SPARQL query answers), prints the service logs on failure, always tears down with volumes. Marquez is left out, which also shows that lineage emission is fail-open |
| `lint` | `ruff format --check`, `ruff check`, `mypy src scripts tests` |
| `schemas` | `scripts/export_schemas.py --check`: every declared JSON Schema is exactly its model's export, every file under `docs/schemas/` is a valid 2020-12 schema whose `$id` is its own URL, no file the base branch has was changed or removed, and each version of a schema moved its number by at least what its change needs, by `docs/SPEC.md`'s table, without reusing a retired member (ADR 0005). Fetches the whole history, to read the base branch |
| `docs` | markdownlint over every Markdown file, then lychee (`lychee.toml`) over every link in them: relative file links, their anchors (`file.md#section`, within and across files), and external URLs (2xx or 429 accepted, three retries). A 429 says the host is up, so on that run the path behind it is not verified. The DOIs of ACM and SBC are checked at doi.org's registry, and the links the check skips are listed [below](#links-the-check-skips), each with how it was checked instead. The generated `CHANGELOG.md` is not read. The link check also runs daily, so link rot is reported when no PR is open |

All of them are required through the single `ok` check (ADR 0002). Three workflows run outside it,
on `main`:

- `Mutation` ([mutation score](#mutation-score)), also on a schedule;
- Scorecard, also on a schedule;
- `Pages`, which deploys `docs/schemas/` and `docs/vocab.ttl` to GitHub Pages, where the project's
  namespace resolves (ADR 0006). The unit suite checks the vocabulary before it is deployed
  (`tests/unit/test_vocabulary.py`).

### Links the check skips

A link that `lychee.toml` excludes is verified nowhere in CI. A checker that excludes whatever fails
converges on a green result that verifies nothing (F-004), so every exclusion is listed here, with why
it exists and how its links were checked instead (#250). `tests/unit/test_skipped_links.py` fails on an
exclusion this table does not list, on a row that `lychee.toml` does not have, and on an exclusion
that skips no link. `scripts/check_skipped_links.py` prints the links each one skips, and with
`--request` requests them from where it runs.

| Exclusion | What it skips | Why | Checked instead |
|---|---|---|---|
| `^https?://(127\.0\.0\.1\|localhost)` | 8 links: the stack's own addresses, in `DEPLOYMENT.md`, `OBSERVABILITY.md` and `API.md` | The stack is not running in the job | Not requested from a running stack: on 2026-12-20 another project held port 5432 on the workstation, so the stack did not start. Read against `docker-compose.yml` the same day: each is the port Compose publishes for the service the document names. The e2e job requests the API and the catalog (8000, 8001) on every PR, at `/health`; Marquez, Metabase, Grafana, Prometheus and the orchestrator's metrics are requested by nothing in CI |
| `^https://github\.com/Thales-Lobo/event-driven-data-product-architecture/security/advisories/new` | 1 link: the form for a private vulnerability report, in `SECURITY.md` | It needs a login. Without one GitHub redirects to its login page, which answers 200 whatever the path, so a check would verify nothing | From a workstation in Brazil, 2026-12-20: redirected to the login page. The form exists when private vulnerability reporting is on, which GitHub's API answered: `{"enabled":true}` |
| `^https://api\.securityscorecards\.dev/projects/` | 1 link: the Scorecard badge's image, in the README | A status service that times out under load (#138). The badge's link, `scorecard.dev`, is what a reader opens, and the job checks it | From a workstation in Brazil, 2026-12-20: 200, redirected to the badge on `img.shields.io` |
| `^https://repositorio\.seade\.gov\.br/` | 1 link: SEADE's monthly GDP dataset, in `evaluation/README.md` | It times out from GitHub's runners, and answers from Brazil (2026-12-16) | From a workstation in Brazil, 2026-12-20: 200 |
| `^https://sidra\.ibge\.gov\.br/` | 2 links: SIDRA tables 5906 and 8888, in `evaluation/README.md` and `evaluation/CLAIMS.md` | Some requests from GitHub's runners get a bot challenge, a 403, which a browser passes (2026-12-20) | From a workstation in Brazil, 2026-12-20: 200 for both. The capture (#225) requests the same two tables from IBGE's API every day |
| `^https://(www\.)?lexml\.gov\.br/` | 1 link: LexML's home page, in `METADATA_STANDARDS.md` | It timed out from GitHub's runners twice on 2026-12-20 (#247), and answers a workstation in under a second | From a workstation in Brazil, 2026-12-20: 200 |

**Checked at the registry, not skipped.** ACM's digital library answers every script with a 403 and a
browser challenge, from GitHub's runners and from a workstation alike, and SBC's times out from the
runners. Their DOIs (`10.1145/`, `10.5753/`) are remapped to doi.org's handle API, which answers 404
for a DOI that is not registered: a check that can fail, tried on a made-up DOI on 2026-12-20. It
verifies the DOI, the citation's permanent address, and not that the publisher's page is up.

**What this leaves.** Each "checked instead" is one check, on its date: a link can rot after it. Run
`scripts/check_skipped_links.py --request` again before citing one of these links, and the cold-start
audit (#216) runs it once more.
