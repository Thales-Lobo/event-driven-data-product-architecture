"""How a product's laws are derived from its inputs' and its definition (ADR 0011).

The rule a stored version must satisfy is tested on the model (``test_metadata.py``) and
on the published schema (``test_json_schema.py``). Here: what the control plane writes.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from datamesh.api.seed import gdp_definition
from datamesh.domain.metadata import (
    ApplicableLaw,
    CompositionLineageEntry,
    GovernanceMetadata,
    LawNotInherited,
    compose_laws,
    require_breakable,
    require_explained,
)

LGPD = LawNotInherited(law="lgpd", reason="No person can be identified from the output.")


def _lineage(*inputs: list[ApplicableLaw]) -> list[CompositionLineageEntry]:
    return [
        CompositionLineageEntry(
            base_data_id=f"input_{number}",
            reference_period="2026-01",
            version=1,
            timestamp_used=datetime(2026, 2, 1, tzinfo=UTC),
            applicable_laws=laws,
        )
        for number, laws in enumerate(inputs)
    ]


ONE_UNDER_LGPD = _lineage(["not_applicable"], ["lgpd"])
NONE_UNDER_A_LAW = _lineage(["not_applicable"], ["not_applicable"])


@pytest.mark.parametrize(
    ("lineage", "added", "breaks", "laws", "recorded"),
    [
        pytest.param(
            ONE_UNDER_LGPD, ["not_applicable"], [], ["lgpd"], [], id="a-forgotten-law"
        ),
        pytest.param(
            ONE_UNDER_LGPD,
            ["not_applicable"],
            [LGPD],
            ["not_applicable"],
            [LGPD],
            id="a-break",
        ),
        pytest.param(
            NONE_UNDER_A_LAW,
            ["not_applicable"],
            [LGPD],
            ["not_applicable"],
            [],
            id="a-break-no-input-needs",
        ),
        pytest.param(
            NONE_UNDER_A_LAW, ["lgpd"], [], ["lgpd"], [], id="a-law-the-product-adds"
        ),
        pytest.param(
            NONE_UNDER_A_LAW,
            ["not_applicable"],
            [],
            ["not_applicable"],
            [],
            id="no-law-anywhere",
        ),
        pytest.param(
            ONE_UNDER_LGPD, ["lgpd"], [], ["lgpd"], [], id="inherited-and-added"
        ),
    ],
)
def test_a_product_is_under_its_inputs_laws_except_those_it_breaks(
    lineage: list[CompositionLineageEntry],
    added: list[ApplicableLaw],
    breaks: list[LawNotInherited],
    laws: list[ApplicableLaw],
    recorded: list[LawNotInherited],
) -> None:
    derived = compose_laws(added=added, lineage=lineage, breaks=breaks)
    assert derived == (laws, recorded)
    # Whatever the definition says, what is derived is a version the model accepts.
    require_explained(derived[0], lineage, derived[1])


@pytest.mark.parametrize(
    ("added", "breaks", "problem"),
    [
        pytest.param(["lgpd"], [LGPD], "both adds and breaks", id="contradicted"),
        pytest.param(["not_applicable"], [LGPD, LGPD], "more than once", id="twice"),
    ],
)
def test_a_definition_that_contradicts_itself_is_refused(
    added: list[ApplicableLaw], breaks: list[LawNotInherited], problem: str
) -> None:
    with pytest.raises(ValueError, match=problem):
        require_breakable(added, breaks)


def test_gdp_says_why_the_lgpd_stops_at_it() -> None:
    # §2.7's scenario: the consolidated indicator is shared, and its services input is
    # under the LGPD. The reason is the claim; that it is there is what is enforced.
    definition = gdp_definition()
    added = GovernanceMetadata.model_validate(
        definition.governance_metadata
    ).applicable_laws
    breaks = [LawNotInherited.model_validate(b) for b in definition.laws_not_inherited]
    require_breakable(added, breaks)
    laws, recorded = compose_laws(added=added, lineage=ONE_UNDER_LGPD, breaks=breaks)
    assert laws == ["not_applicable"]
    assert [item.law for item in recorded] == ["lgpd"]
