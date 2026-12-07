# Contributing

This repository is the reference implementation of a Master's dissertation at IME-USP. It has one
maintainer, and its scope is fixed by the dissertation. The code is open source under the
[MIT License](LICENSE).

- **Issues** are welcome for bugs, questions and reproducibility problems.
- **Pull requests from outside contributors are not merged** while the dissertation is in progress:
  every change has to be traceable to the research and recorded in
  [`docs/DIVERGENCE_LOG.md`](docs/DIVERGENCE_LOG.md). Forks are welcome under the license.
- **Security reports** go through private vulnerability reporting, as described in
  [`SECURITY.md`](SECURITY.md).

## How the project is developed

The working protocol is in [`CLAUDE.md`](CLAUDE.md), and the current state and backlog are in
[`docs/PLAN.md`](docs/PLAN.md). In short:

- One GitHub issue per task, grouped into milestones M0–M6. One branch per issue, named
  `<type>/m<N>-<slug>`.
- [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/) scoped by layer
  (`feat(domain): ...`, `fix(orchestrator): ...`). PRs are squash-merged, so the PR title becomes
  the commit message.
- The `ok` CI check must pass. `main` accepts changes only through pull requests.
- Architectural decisions are recorded as [MADR](https://adr.github.io/madr/) ADRs in
  [`docs/adr/`](docs/adr/). Departures from the qualification text are logged in
  [`docs/DIVERGENCE_LOG.md`](docs/DIVERGENCE_LOG.md).
- The architecture invariants in `CLAUDE.md` are non-negotiable. They encode the dissertation's
  claims.

## Local setup

```bash
uv sync                          # Python from .python-version, dependencies pinned in uv.lock
uv run pre-commit install        # hooks on commit: hygiene, ruff, gitleaks, zizmor, markdownlint
uv run ruff check . && uv run mypy src scripts tests
docker compose up --build -d     # full stack; see README.md for ports
```
