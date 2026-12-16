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
| The case study with SEADE (§4.10.2) | #206 | Case study | What real series and domain experts confirmed or contradicted |

## Characterization, not comparison

**Decision** (maintainer, 2026-12-15; D-047): the performance experiments characterize this system.
They are not presented as an improvement over batch processing.

A latency or a throughput means little alone. There were two honest ways to report one:

1. **Measure a baseline.** The baseline that matters is the process an institution runs today, and
   this project has no access to one. A batch job written here would be a comparison the author
   controls on both sides: its delay is whatever schedule the author picks.
2. **Characterize** (chosen). State what the system does, under which conditions, and where it
   breaks. This is what §4.10.1 asks for. Only §1.2 and §1.3 promise a comparison.

**What can still be said about batch, without measuring.** If a job runs every *T*, a change that
arrives at a random moment waits *T*/2 on average, and up to *T*, before the job starts. No job is fast
enough to remove that wait, and reacting to the change has no such term. This is arithmetic about
schedules, so it is written as an argument and never in a results table.

**What the argument is not.** The indicator is monthly. Nobody needs its correction within seconds, so
a small latency is not the benefit. The benefits to examine are that no schedule and no person stand
between a correction and the indicator (#64), and that no update is lost (#51).

**Rules for every reported figure:**

- It names the commit, the host, the load and the number of observations.
- A latency is a distribution: median, p95, p99 and maximum, not only a mean.
- "Faster", "lower" and "reduces" appear only next to the measurement they are compared with.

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
