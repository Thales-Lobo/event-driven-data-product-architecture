"""Business rules: the GDP of Eq. 4.1 and the versioned registry (#14). No I/O."""

from __future__ import annotations

import pytest

from datamesh.api.seed import gdp_definition
from datamesh.application.business_rules import RuleRegistry, get_rule

GDP = "calc_gdp_weighted_avg"
V = "v2.1"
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
    assert get_rule(GDP, V)({I: industrial, S: services}) == gdp


def test_gdp_is_rounded_to_four_decimals() -> None:
    # 0.4 * 0.1 + 0.6 * 0.2 is 0.16000000000000003 in binary floating point.
    assert get_rule(GDP, V)({I: 0.1, S: 0.2}) == 0.16


@pytest.mark.parametrize("missing", [I, S])
def test_a_missing_input_fails_loudly_instead_of_computing_a_wrong_gdp(
    missing: str,
) -> None:
    inputs = {I: 112.5, S: 340.8}
    del inputs[missing]
    with pytest.raises(KeyError, match=missing):
        get_rule(GDP, V)(inputs)


def test_the_seeded_gdp_definition_names_a_registered_rule_version() -> None:
    # The seed checks this at API startup; here it is caught before any deployment.
    definition = gdp_definition()
    rule = get_rule(definition.rule_id, definition.rule_version)
    assert rule({I: 112.5, S: 340.8}) == 249.48


def test_an_unregistered_version_is_never_resolved_to_another_one() -> None:
    with pytest.raises(
        KeyError, match=r"'calc_gdp_weighted_avg' v9 \(registered versions: v2\.1\)"
    ):
        get_rule(GDP, "v9")


def test_an_unregistered_rule_is_a_configuration_error() -> None:
    with pytest.raises(KeyError, match=r"'nope' v1 \(registered versions: none\)"):
        get_rule("nope", "v1")


def test_versions_of_one_rule_coexist_and_resolve_to_their_own_formula() -> None:
    # Old product versions stay re-computable with the rule version they recorded.
    registry = RuleRegistry()
    registry.register("r", "v1")(lambda _inputs: 1.0)
    registry.register("r", "v2")(lambda _inputs: 2.0)
    assert registry.get("r", "v1")({}) == 1.0
    assert registry.get("r", "v2")({}) == 2.0


def test_a_registered_version_cannot_be_replaced() -> None:
    registry = RuleRegistry()
    registry.register("r", "v1")(lambda _inputs: 1.0)
    with pytest.raises(ValueError, match="a changed formula needs a new version"):
        registry.register("r", "v1")(lambda _inputs: 2.0)
    assert registry.get("r", "v1")({}) == 1.0
