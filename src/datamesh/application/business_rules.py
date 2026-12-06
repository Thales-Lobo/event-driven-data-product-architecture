"""Versioned business-rule registry.

The qualification (Listing 4.2, section 4.4.2) has product metadata record which rule
*version* was applied, never the formula. That only gives reproducibility if a version
names exactly one piece of code, so rules are registered and resolved by
``(rule_id, rule_version)`` and a registered version can never be replaced: a changed
formula is a new version. New indicators register a new callable; the orchestrator stays
generic.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping

# A rule maps {base_data_id -> latest numeric value} to a single output value.
BusinessRule = Callable[[Mapping[str, float]], float]


class RuleRegistry:
    """Executable rules keyed by ``(rule_id, rule_version)``; versions are immutable."""

    def __init__(self) -> None:
        self._rules: dict[tuple[str, str], BusinessRule] = {}

    def register(
        self, rule_id: str, rule_version: str
    ) -> Callable[[BusinessRule], BusinessRule]:
        """Decorator registering one version of a rule."""

        def _decorator(func: BusinessRule) -> BusinessRule:
            key = (rule_id, rule_version)
            if key in self._rules:
                raise ValueError(
                    f"Rule '{rule_id}' {rule_version} is already registered; "
                    "a changed formula needs a new version."
                )
            self._rules[key] = func
            return func

        return _decorator

    def get(self, rule_id: str, rule_version: str) -> BusinessRule:
        """Resolve exactly the version a definition names; never fall back to another."""
        try:
            return self._rules[(rule_id, rule_version)]
        except KeyError as exc:
            known = sorted(version for rid, version in self._rules if rid == rule_id)
            raise KeyError(
                f"No business rule registered for '{rule_id}' {rule_version} "
                f"(registered versions: {', '.join(known) or 'none'})."
            ) from exc


_REGISTRY = RuleRegistry()
register_rule = _REGISTRY.register
get_rule = _REGISTRY.get


@register_rule("calc_gdp_weighted_avg", "v2.1")
def gdp_weighted_average(inputs: Mapping[str, float]) -> float:
    """Mock GDP: weighted average of industrial production and services revenue.

    GDP_v = (alpha * I) + (beta * S), with alpha=0.4, beta=0.6 (paper Eq. 4.1).
    Missing inputs raise a KeyError so incomplete recalculations fail loudly
    rather than silently producing a wrong indicator.
    """
    alpha, beta = 0.4, 0.6
    industrial = inputs["base_industrial_production"]
    services = inputs["base_services_revenue"]
    return round((alpha * industrial) + (beta * services), 4)
