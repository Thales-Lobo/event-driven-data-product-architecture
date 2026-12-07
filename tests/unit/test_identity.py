"""Published identifiers (D-014, ADR 0001 decision 7).

URIs are cited by auditors and run ids are already stored in Marquez, so both are
contracts: these tests pin their exact values rather than re-deriving them the way the
code does.
"""

from __future__ import annotations

from collections.abc import Callable

import pytest

from datamesh.adapters.standards import identity

BASE = "http://catalog.test"


# Each minting function, its arguments after the base, and the path it must produce.
LAYOUT: list[tuple[Callable[..., str], tuple[object, ...], str]] = [
    (identity.catalog_uri, (), "/catalog"),
    (identity.base_data_series_uri, ("ipi",), "/base-data/ipi"),
    (identity.base_data_period_uri, ("ipi", "2026-01"), "/base-data/ipi/periods/2026-01"),
    (
        identity.base_data_version_uri,
        ("ipi", "2026-01", 3),
        "/base-data/ipi/periods/2026-01/versions/3",
    ),
    (identity.product_series_uri, ("gdp",), "/data-products/gdp"),
    (
        identity.product_period_uri,
        ("gdp", "2026-01"),
        "/data-products/gdp/periods/2026-01",
    ),
    (
        identity.product_version_uri,
        ("gdp", "2026-01", 2),
        "/data-products/gdp/periods/2026-01/versions/2",
    ),
    (identity.ingestion_run_uri, ("ipi", "2026-01", 3), "/runs/ingestion/ipi/2026-01/3"),
    (
        identity.recalculation_run_uri,
        ("gdp", "2026-01", 2),
        "/runs/recalculation/gdp/2026-01/2",
    ),
    (identity.plan_uri, ("calc", "v2.1"), "/plans/calc/v2.1"),
    (identity.agent_uri, ("orchestrator",), "/agents/orchestrator"),
]


# CATALOG_BASE_URI is configuration: with or without a trailing slash, one catalog. The
# URI is minted in the test body, not in the parameter list: a value computed while
# pytest collects is never checked against a mutant (docs/TESTING.md).
@pytest.mark.parametrize("base", [BASE, f"{BASE}/"])
@pytest.mark.parametrize(("mint", "args", "path"), LAYOUT, ids=[p for _, _, p in LAYOUT])
def test_uri_layout_is_stable(
    mint: Callable[..., str], args: tuple[object, ...], path: str, base: str
) -> None:
    assert mint(base, *args) == f"{BASE}{path}"


def test_a_distribution_and_a_dataset_version_are_named_after_their_version() -> None:
    version = f"{BASE}/data-products/gdp/periods/2026-01/versions/2"
    assert identity.distribution_uri(version) == f"{version}/distribution"
    assert identity.dataset_version("2026-01", 3) == "2026-01/v3"


def test_run_id_is_the_pinned_uuid5_of_the_run_uri() -> None:
    # A literal, not uuid5() recomputed: changing the namespace or the input would
    # orphan every run already stored in Marquez, and this must fail when that happens.
    run_uri = "http://catalog.test/runs/recalculation/monthly_gdp/2026-01/2"
    assert identity.run_id(run_uri) == "e8f2db3b-e62c-5b05-9cca-d85405855dd9"


def test_run_id_is_deterministic_and_distinct_per_version() -> None:
    v1 = identity.recalculation_run_uri(BASE, "gdp", "2026-01", 1)
    v2 = identity.recalculation_run_uri(BASE, "gdp", "2026-01", 2)
    assert identity.run_id(v1) == identity.run_id(v1)
    assert identity.run_id(v1) != identity.run_id(v2)


def test_ingestion_and_recalculation_runs_never_share_an_id() -> None:
    ingestion = identity.run_id(identity.ingestion_run_uri(BASE, "same", "2026-01", 1))
    recalculation = identity.run_id(
        identity.recalculation_run_uri(BASE, "same", "2026-01", 1)
    )
    assert ingestion != recalculation


def test_the_same_revision_of_two_periods_never_shares_an_identifier() -> None:
    # January and February each have a v1 (ADR 0003): if any identifier dropped the
    # period, two different readings would share a URI and two ingestions a runId.
    january, february = (
        (
            identity.base_data_period_uri(BASE, "ipi", period),
            identity.base_data_version_uri(BASE, "ipi", period, 1),
            identity.run_id(identity.ingestion_run_uri(BASE, "ipi", period, 1)),
            identity.product_period_uri(BASE, "gdp", period),
            identity.product_version_uri(BASE, "gdp", period, 1),
            identity.run_id(identity.recalculation_run_uri(BASE, "gdp", period, 1)),
            identity.dataset_version(period, 1),
        )
        for period in ("2026-01", "2026-02")
    )
    assert all(jan != feb for jan, feb in zip(january, february, strict=True))
