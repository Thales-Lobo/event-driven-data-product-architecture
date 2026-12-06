# One image for the three planes: api (ingestion), orchestrator (control) and catalog
# (publication). The compose `command` picks the process; the image is the same.
# The Python minor version matches .python-version, which uv and CI use as well.
FROM python:3.14-slim

# uv pinned by version and digest: a lockfile is only reproducible with a known installer.
COPY --from=ghcr.io/astral-sh/uv:0.13.13@sha256:b22461f453ec935bce4a4c3f81f6a0b108868936a28d19ba268187a561bb27af /uv /uvx /bin/

WORKDIR /app
ENV PYTHONPATH=/app/src \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy

# Dependencies first, for layer caching, and exactly as locked: --frozen installs uv.lock
# and fails rather than re-resolving. --no-install-project keeps the source out of this
# layer, so code edits do not reinstall every dependency.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# Application source and the bundled mock data.
COPY src ./src
COPY data ./data

# Put the virtualenv on PATH so `uvicorn` and `python` resolve to it.
ENV PATH="/app/.venv/bin:$PATH"
