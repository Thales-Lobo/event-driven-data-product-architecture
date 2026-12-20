"""Event payloads for the event-driven control plane.

Events are *thin*: each announces the key of one immutable version and when it was
written, never its value or its lineage (§4.6: "the updated resource id and the new
version's timestamp"). A consumer that needs more reads the version itself, which is
durable before the event is published. This keeps the producing domain ignorant of how
many products depend on it, and gives the version one source: a value copied into an
event would be a second serialization that a reader could trust instead of the record.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

from datamesh.domain.metadata import ReferencePeriod
from datamesh.domain.scalars import Integer, Timestamp


class BaseDataUpdatedEvent(BaseModel):
    """Emitted by the ingestion service whenever a Base Data version is created."""

    model_config = ConfigDict(extra="forbid")

    event_type: Literal["base_data.updated"] = "base_data.updated"
    base_data_id: str
    reference_period: ReferencePeriod
    version: Integer
    occurred_at: Timestamp


class DataProductRecalculatedEvent(BaseModel):
    """Emitted by the orchestrator after a product is reactively recomputed.

    It names the period it recomputed: a consumer must not have to open the product
    to learn which month of the indicator changed.
    """

    model_config = ConfigDict(extra="forbid")

    event_type: Literal["data_product.recalculated"] = "data_product.recalculated"
    product_id: str
    reference_period: ReferencePeriod
    version: Integer
    occurred_at: Timestamp
