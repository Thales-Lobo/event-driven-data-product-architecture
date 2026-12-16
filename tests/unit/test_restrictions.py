"""Every governance member says whether products inherit it (ADR 0012, decision 4).

The rule, that a derived product is at least as restricted as its inputs, was found
missing once for laws (#200) and once for sensitivity (#203). A member added without
asking the question would be the next one, so this fails until the member is placed.
"""

from __future__ import annotations

from typing import Literal

from datamesh.domain.metadata import GovernanceMetadata

#: Where each member stands, as the table of ADR 0012, decision 5, has it.
#: ``applied``: the rule is enforced. ``pending``: it applies, and an issue adds it.
#: ``unordered``: its values cannot be compared, so "at least as restricted" means
#: nothing yet. ``none``: it restricts nobody.
STANDING: dict[str, Literal["applied", "pending", "unordered", "none"]] = {
    "applicable_laws": "applied",  # ADR 0011; tests/unit/test_law_propagation.py
    "sensitivity_level": "pending",  # #203
    "access_control": "unordered",  # free text, until #47 defines it
    "owner_domain": "none",  # who answers for the version
}


def test_every_governance_member_says_whether_products_inherit_it() -> None:
    assert set(STANDING) == set(GovernanceMetadata.model_fields), (
        "a governance member was added, renamed or removed: place it in ADR 0012's terms"
    )
