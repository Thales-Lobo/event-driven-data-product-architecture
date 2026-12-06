"""Centralized runtime configuration.

Settings are sourced from environment variables so the *same* image can back
both the API and the orchestrator containers, differing only by process command.
This keeps infrastructure endpoints (Kafka, Postgres) out of the code and honors
the twelve-factor "config in the environment" principle.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Strongly-typed application settings validated at startup."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # --- PostgreSQL (active metadata + data persistence) ---
    postgres_host: str = "postgres"
    postgres_port: int = 5432
    postgres_user: str = "datamesh"
    postgres_password: str = "datamesh"
    postgres_db: str = "datamesh"

    # --- Kafka (event-driven control plane) ---
    kafka_bootstrap_servers: str = "kafka:9092"
    topic_base_data_updated: str = "base_data.updated"
    topic_data_product_recalculated: str = "data_product.recalculated"
    consumer_group_orchestrator: str = "orchestrator-service"
    # Pause before a failed event is retried in place (at-least-once, #13). Constant on
    # purpose: backoff and a dead-letter topic are the M5 resilience work (#49).
    orchestrator_retry_pause_seconds: float = 1.0

    # --- Standards publication (see adapters/standards) ---
    # Base URI under which every asset, run, plan and agent gets a stable,
    # dereferenceable identifier. Standards are worthless without stable URIs:
    # `dcat:Dataset` and `prov:Entity` are *things*, not JSON blobs, so each
    # version must be addressable on its own.
    catalog_base_uri: str = "http://localhost:8001"
    catalog_publisher_name: str = "IME-USP Data Mesh Reference Implementation"

    # --- OpenLineage / Marquez (operational lineage) ---
    # Fail-open by design: lineage emission must never be able to
    # break the data path it is describing (see infrastructure/lineage_client).
    openlineage_url: str = "http://marquez:5000"
    openlineage_endpoint: str = "/api/v1/lineage"
    openlineage_namespace: str = "datamesh"
    openlineage_enabled: bool = True
    openlineage_timeout_seconds: float = 5.0

    # --- Consumption port (BI tooling) ---
    # Least-privilege role used by Metabase. It can read the governance-filtered
    # views and nothing else -- see infrastructure/consumption_views.py.
    bi_reader_password: str = "bi_reader"

    # --- Prometheus metrics ---
    metrics_enabled: bool = True
    orchestrator_metrics_port: int = 9100

    @property
    def async_database_url(self) -> str:
        """Async SQLAlchemy DSN using the asyncpg driver."""
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )


@lru_cache
def get_settings() -> Settings:
    """Return a process-wide singleton of the settings object."""
    return Settings()
