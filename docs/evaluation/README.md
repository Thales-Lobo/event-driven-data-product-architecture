# Evaluation

**Question:** what does each part of the evaluation measure, what may its result claim, and how is it
rerun? **Reader:** the author running an experiment or writing it up, and the committee weighing the
result. It feeds the evaluation chapter (§4.10, §5.3). What could make a result wrong, or narrower
than it looks, is in [`THREATS.md`](THREATS.md). What the dissertation claims, and what supports each
claim, is in [`CLAIMS.md`](CLAIMS.md).

The experiments are M6's. This page is written first, so that each one is built to support the claim
it will be used for.

## The parts

| Part | Issue | Kind | What its result may claim |
|---|---|---|---|
| Event-to-product latency, and throughput under load (§4.10.1) | #52 | Characterization | How this system behaves on a stated host at a stated load, and where it stops keeping up |
| Retroactive correction (§5.3) | #64 | Functional verification | A corrected period is recomputed, alone and with nobody intervening, and its cause can be read from the record |
| Lineage completeness (RQ4) | #53 | Functional verification | Which share of past values can be rebuilt from their lineage alone |
| Onboarding a source (OS) | #54 | Characterization | What adding one source took, counted in files and lines. Its time is the author's time |
| Architectural review (§4.10) | #152 | Review | Which requirement is met, by which named evidence, and which is not |
| The case study on real series (§4.10.2) | #226 | Case study | What happened when the platform ran on public series, through revisions that were really published |

**No part involves people outside the project.** The review by domain experts that §4.10.2 and §5.3 promised
is withdrawn (maintainer, 2026-12-19; D-052): institutional contact runs through the advisor and the wider
CCDEP project, not through this dissertation. What it leaves unverified is threat
[E9](THREATS.md#external-validity).

## Characterization, not comparison

**Decision** (maintainer, 2026-12-15; D-047): the performance experiments characterize this system.
They are not presented as an improvement over batch processing.

A latency or a throughput means little alone. There were two honest ways to report one:

1. **Measure a baseline.** The baseline that matters is the process an institution runs today, and
   this project has no access to one. A batch job written here would be a comparison the author
   controls on both sides: its delay is whatever schedule the author picks.
2. **Characterize** (chosen). State what the system does, under which conditions, and where it
   breaks. This is what §4.10.1 asks for. Only §1.2 and §1.3 promise a comparison.

**What the argument is not.** The indicator is monthly. Nobody needs its correction within seconds, so
a small latency is not the benefit. The benefits to examine are that no schedule and no person stand
between a correction and the indicator (#64), and that no update is lost (#51).

**Rules for every reported figure:**

- It names the commit, the host, the load and the number of observations.
- A latency is a distribution: median, p95, p99 and maximum, not only a mean.
- "Faster", "lower" and "reduces" appear only next to the measurement they are compared with.

## The analytical claim about schedules

**Analytical, not measured** (maintainer, 2026-12-16; D-050). It follows from what a schedule is. It
needs no baseline, and it is never written in a results table.

> A job that runs every *T* leaves a product stale for up to *T* after its input changes, however fast
> the job is. A recalculation triggered by the change has no such term.

- **Up to, not always.** *T* is the worst case. A change that is equally likely at any moment waits *T*/2
  on average, and one that arrives just before the job waits almost nothing.
- **No such term is not no delay.** An event still waits for the broker, for the events ahead of it in its
  partition, and for the computation. A partition blocked by a failing event waits with no bound (#49).
  Those delays are what #52 measures.
- **It covers one step: from a stored input version to the product.** If the source itself is read on a
  schedule, the same term comes back there, as it will for IBGE's monthly releases if the platform polls
  them. What the event removes is the second schedule, between the input and the product.
- **The idea is not new.** Cho and Garcia-Molina ([2000](https://doi.org/10.1145/342009.335391)) define the
  *age* of a copy as the time since its source changed, and derive its average under periodic
  synchronization.

## The case study's real data

**Public data satisfies §4.10.2's "real socio-economic data"**, and no institution is involved (D-053).
Both inputs are IBGE indices for the state of São Paulo. They are taken from IBGE directly, not from SEADE's
republication:

| Input | Series | SIDRA table, variable, category | Available |
|---|---|---|---|
| `industrial_production` | PIM-PF, physical production, general industry, 2022 = 100, not seasonally adjusted | [8888](https://sidra.ibge.gov.br/tabela/8888), 12606, 129314 | monthly, from 2002-01 |
| `services_revenue` | PMS, services, 2022 = 100, not seasonally adjusted | [5906](https://sidra.ibge.gov.br/tabela/5906), 7167, 56726 (volume) or 56725 (nominal revenue) | monthly, from 2011-01 |

**Source.** IBGE's aggregate-data API, version 3 (`servicodados.ibge.gov.br/api/v3/agregados`), at the
level of the state of São Paulo (`N3[35]`), every period. The two requests are written once, in
[`capture.yml`](../../.github/workflows/capture.yml): table 8888 with variable 12606 and category 129314 of
classification 544, and table 5906 with variable 7167 and categories 56725 and 56726 of classification
11046. The services request takes both indices, because #226 uses volume and the qualification names
nominal revenue.

**Terms relied on.** IBGE is a federal public foundation, and the federal open-data policy covers what it
publishes. Decree 8.777/2016, art. 4, as amended by Decree 9.903/2019: "Os dados disponibilizados pelo Poder
Executivo federal e as informações de transparência ativa são de livre utilização pelos Poderes Públicos e
pela sociedade." Its art. 2, III defines open data as licensed for free use, "limitando-se a creditar a
autoria ou a fonte", so every use names IBGE as the source. IBGE's own terms page could not be read on
2026-12-19: it answers a script with a bot challenge. SEADE's dataset, whose licence field is empty, is
not used.

**The capture** (#225) runs every day on GitHub's hosted runners (D-057). It downloads both series, and
commits each raw response to the branch
[`capture/ibge`](https://github.com/Thales-Lobo/event-driven-data-product-architecture/tree/capture/ibge)
under a timestamped path, only when its bytes changed. The branch's history is the observed revision
record: each commit is a change IBGE made, dated by the run that saw it. Nothing parses the files, and the
platform does not read them yet. A ruleset refuses the branch's deletion and any force-push (R13), because
its history cannot be rebuilt from any source.

**Its first run, on 2026-12-19, got HTTP 403** from IBGE's API on every request
([run 50537149885](https://github.com/Thales-Lobo/event-driven-data-product-architecture/actions/runs/50537149885)),
and the workflow was disabled (D-054).

**The refusal did not recur.** On 2026-12-20 a probe on three hosted runners fetched each of IBGE's
access paths twice
([run 50655762048](https://github.com/Thales-Lobo/event-driven-data-product-architecture/actions/runs/50655762048)):

| Path | In front of it | From GitHub's runners | What it holds |
|---|---|---|---|
| API v3, `servicodados.ibge.gov.br/api/v3/agregados` | Cloudflare | 200, the same bytes every time | the series: the capture's source |
| SIDRA API, `apisidra.ibge.gov.br/values` | Cloudflare | 200, the same bytes every time | the series |
| SIDRA's web export, `sidra.ibge.gov.br/geratabela` | Cloudflare | 403, a bot challenge, which a workstation gets too | nothing a script can read |
| File server, `ftp.ibge.gov.br` over HTTPS | nothing (Apache) | 200 | a PDF booklet per release, not the series |

- **Enabled again on 2026-12-20.** The two runs dispatched by hand that day stayed queued on GitHub's
  side with no job created, while other workflows ran. The first capture is due from the schedule,
  on 2026-12-21 at 13:47 UTC.
- **A self-hosted runner was not needed, and would not be neutral.** GitHub's hardening guide says that
  self-hosted runners "should almost never be used for public repositories", because anyone can open a
  pull request whose workflow runs on them.

**What a refused run costs: nothing, unless every run fails from one release to the next.**

- Both series are monthly, and IBGE publishes at 09:00 in Brasília. IBGE's release calendar
  (`servicodados.ibge.gov.br/api/v3/calendario`, read 2026-12-20) dates every release from January 2025
  to February 2027, the last two scheduled:
  - services (PMS): 27 to 34 days apart;
  - the regional industry results (PIM-PF Regional): 21 to 37 days apart. They carry São Paulo's values
    of table 8888, whose periods were all last modified on the Regional release of 2026-12-09.

  The booklets' upload dates on IBGE's file server, which this paragraph gave before, put services at 24
  to 34 days. Those are upload dates, not release dates.
- A release replaces the values served. Between releases the API served the same bytes to every fetch of
  the probe. Whether IBGE ever changes a value between two releases is not known: the capture would show
  it as a commit on a day with no release.
- So a version is lost only if every daily run fails for a whole interval between two releases. Even
  then, the file server keeps that release's booklet: its tables in a PDF, mostly rates of change of
  recent months, not the revised level of every month.
- **So a refused run is not an alert, and a week of them is.** A run fails only when no run of the last
  7 days captured both tables: the shortest interval, 21 days, less two weeks to act. A count of failed
  runs would not do, since what three refusals cost depends on how far apart the releases are. The
  derivation is in the workflow's header. The failed run reaches the maintainer only if the account's
  notification settings send it, which is unconfirmed until R15 in [`PLAN.md`](../PLAN.md) is.
- **A capture that stops running reports nothing.** GitHub disables a public repository's schedules after
  60 days without activity, and does not say whether the capture's own commits count. That is #241,
  deferred with its trigger: if merges stop for more than a few weeks, the capture gets a watcher before
  the quiet period, not during it (maintainer, 2026-12-20).

**When the platform reads them: once the implementations are done and reviewed** (maintainer, 2026-12-19).
Ingestion needs M3's connector framework, so an ingestion written before it would be thrown away. #226 then
ingests the captures, replays the revisions they observed through #64, and assesses whether the
architecture had to change to take real data. Until then no claim rests on real data (CL-031).

**What we have is not a revision record. The real one starts when the capture starts.**
[`series_revisions.csv`](series_revisions.csv) holds the values of 2026 as they were read at up to three
dates, before D-053. Wherever a month was read more than once its value differs: eight of eight, in both
series. Industrial production for May 2026 read 103.29, then 104.40, then 103.23. But no pair of these
values is two observations of IBGE:

- seven months of industrial production compare two of SEADE's files. They show SEADE's republication
  changing, dated by SEADE's files, not by IBGE's releases, and SEADE is not the source (D-053);
- every services month, and every last industry value, compares SEADE's file with IBGE's API. A
  difference in copying would read as a revision.

So the file shows that published values change, which is why the capture exists. It does not show IBGE
revising either series. The first record of that is the history of `capture/ibge`, from its first commit,
and #64 replays what it observes. The file stays, because the values it holds can no longer be read
anywhere else.

- `published` is the date of the file in SEADE's repository, or of the query to IBGE. It is not IBGE's
  release date.
- `sha256` is the first twelve characters of the hash of the file or response the value was read from.
- SEADE's file of 2026-09-28 is the one its repository labels as a dictionary. Its columns and its
  separator differ from the next month's, which a connector has to survive (#30).

**Three limits to state with any result:**

- **Eq. 4.1 is not SEADE's method.** The weights 0.4 and 0.6 are the qualification's. SEADE estimates the
  monthly GDP from about 300 variables
  ([methodology](https://repositorio.seade.gov.br/dataset/pib-mensal), April 2024, section 2.3). The
  output is an illustrative indicator, never "the GDP of São Paulo".
- **Volume or revenue.** The qualification says *services revenue*, which is the nominal index.
  Averaging it with an index of physical production mixes prices with quantities. The volume index
  does not, and it is the one SEADE republishes. #226 uses volume and records it as a divergence.
- **Nothing here is restricted.** Both series are public, so real data does not exercise the sensitive
  input of §4.4.3. That scenario stays on sample data (threat E7).

## Measures over time

[`metrics.csv`](metrics.csv) holds how the platform's own measures moved: coverage per layer, tests per
layer, mutation score per module, and conformance constraints, the verified and the vacuous apart.
Latencies join it once #114 and #52 define them. CI prints most of these in job summaries that expire.

- **One row per measurement**, with its commit, its unit, how it was produced, and its basis:
  - `measured`, when the state existed;
  - `remeasured`, later, from the same commit;
  - `recorded`, copied from what a document said at the time.
- **Rows are only added.** A wrong one is corrected by a later row for the same point, and the table
  shows the last.
- **No milestone closes without its rows.** The `record` job fails when `PLAN.md` calls a milestone done
  and the file has no measures at its close.
- **What the back-fill covers.** M1's close was measured again from its commit, with today's map of
  layers. The four mutation scores of M2 were recorded at the time. M0 had no tests to measure, and
  M1 closed before mutation testing existed.

```bash
python3 scripts/metrics_ledger.py table coverage        # or mutation_score, tests, ...
```

**Closing a milestone.** On a branch that has changed no code since `main`, with the stack up for the
end-to-end tests:

```bash
uv run pytest -m "unit or integration" --cov --cov-report=json:coverage.json --junitxml=junit.xml
uv run pytest -m unit --cov --cov-report=json:coverage-unit.json
uv run pytest -m e2e --junitxml=junit-e2e.xml
uv run mutmut run && uv run mutmut results --all true > mutants/results.txt
python3 scripts/metrics_ledger.py append --milestone M2 --commit origin/main \
  --coverage coverage.json --coverage-unit coverage-unit.json \
  --mutation mutants/results.txt --junit junit.xml --junit junit-e2e.xml
```

## Rerunning it

Every figure and table of the chapter is generated from raw results committed here, by one command
from a clean checkout. #204 builds that first, and each experiment is written against it.
