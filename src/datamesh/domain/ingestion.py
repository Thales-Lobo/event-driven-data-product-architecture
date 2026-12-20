"""Domain contract for ingestion payloads produced by source connectors.

A ``SourceConnector`` (see ``adapters/sources``) is responsible for reading a
heterogeneous external format (API/CSV/TXT/...) and normalizing it into this
single, validated shape. The ingestion service then enriches it with provenance
and operational metadata before persistence -- decoupling *how data is read*
from *how it is governed*.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from datamesh.domain.metadata import (
    BusinessMetadata,
    GovernanceMetadata,
    ReferencePeriod,
    TechnicalMetadata,
    UpdateFrequency,
)
from datamesh.domain.scalars import Number


class IngestionPayload(BaseModel):
    """Normalized, connector-agnostic representation of one Base Data reading."""

    model_config = ConfigDict(extra="forbid")

    base_data_id: str
    value: Number
    reference_period: ReferencePeriod
    raw_data_pointer: str
    #: How often this source publishes. Only its producer knows it, so it is declared
    #: here rather than assumed by the platform (Listing 4.1); it lands in the
    #: version's operational metadata, where §2.4 places freshness.
    update_frequency: UpdateFrequency
    technical: TechnicalMetadata
    business: BusinessMetadata
    governance: GovernanceMetadata
