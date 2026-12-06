"""The GDP rule of the case study, Eq. 4.1 of the qualification (no I/O)."""

from __future__ import annotations

import pytest

from datamesh.application.business_rules import get_rule

GDP = "calc_gdp_weighted_avg"
I = "base_industrial_production"  # noqa: E741 - the qualification's symbol
S = "base_services_revenue"


@pytest.mark.parametrize(
    ("industrial", "services", "gdp"),
    [
        (112.5, 340.8, 249.48),  # demo v1: 0.4 * 112.5 + 0.6 * 340.8
        (121.7, 340.8, 253.16),  # demo v2, after the API reading
    ],
)
def test_gdp_is_the_weighted_average_of_eq_4_1(
    industrial: float, services: float, gdp: float
) -> None:
    assert get_rule(GDP)({I: industrial, S: services}) == gdp


def test_gdp_is_rounded_to_four_decimals() -> None:
    # 0.4 * 0.1 + 0.6 * 0.2 is 0.16000000000000003 in binary floating point.
    assert get_rule(GDP)({I: 0.1, S: 0.2}) == 0.16


@pytest.mark.parametrize("missing", [I, S])
def test_a_missing_input_fails_loudly_instead_of_computing_a_wrong_gdp(
    missing: str,
) -> None:
    inputs = {I: 112.5, S: 340.8}
    del inputs[missing]
    with pytest.raises(KeyError, match=missing):
        get_rule(GDP)(inputs)


def test_an_unregistered_rule_is_a_configuration_error() -> None:
    with pytest.raises(KeyError, match="No business rule registered for id 'nope'"):
        get_rule("nope")
