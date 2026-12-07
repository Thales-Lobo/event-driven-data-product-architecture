"""Event payloads for the event-driven control plane.

Events are intentionally *thin*: they carry identifiers and the minimum state
needed to trigger downstream reactions, never the full asset. This preserves the
structural decoupling the paper emphasizes -- the producing domain publishes
"base data X changed" and remains ignorant of how many products depend on it.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from datamesh.domain.metadata import (
    CompositionLineageEntry,
    ReferencePeriod,
    require_aligned,
)


class BaseDataUpdatedEvent(BaseModel):
    """Emitted by the ingestion service whenever a Base Data version is created."""

    model_config = ConfigDict(extra="forbid")

    event_type: Literal["base_data.updated"] = "base_data.updated"
    base_data_id: str
    reference_period: ReferencePeriod
    version: int
    value: float
    source_system: str
    occurred_at: datetime


class DataProductRecalculatedEvent(BaseModel):
    """Emitted by the orchestrator after a product is reactively recomputed.

    It names the period it recomputed: a consumer must not have to open the lineage
    to learn which month of the indicator changed.
    """

    model_config = ConfigDict(extra="forbid")

    event_type: Literal["data_product.recalculated"] = "data_product.recalculated"
    product_id: str
    reference_period: ReferencePeriod
    version: int
    value: float
    triggered_by: str = Field(
        description="base_data_id that triggered the recalculation."
    )
    composition_lineage: list[CompositionLineageEntry]
    occurred_at: datetime

    @model_validator(mode="after")
    def _lineage_is_aligned(self) -> Self:
        require_aligned(self.reference_period, self.composition_lineage)
        return self
