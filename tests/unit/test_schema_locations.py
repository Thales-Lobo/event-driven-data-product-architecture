"""The arithmetic of a reader that maps a document's members to its schema's locations.

``scripts/schema_locations.py`` is what lets a test decide, from published files alone,
whether a document differs from another only at the members a stated rule relates
(#238). A mistake here would make that test pass or fail for the wrong reason.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from schema_locations import differences, locations, path, resolve

PRODUCT = json.loads(
    (
        Path(__file__).resolve().parents[2]
        / "docs/schemas/edp/5-0-0/DataProductMetadata.json"
    ).read_text()
)


def test_differences_are_the_members_that_changed_appeared_or_went() -> None:
    a = {"x": 1, "y": [1, 2], "z": {"k": "v"}}
    b = {"x": 1, "y": [1, 3], "z": {}, "w": None}
    assert list(differences(a, b)) == [("w",), ("y", 1), ("z", "k")]
    assert list(differences(a, a)) == []


def test_differences_tell_json_types_apart() -> None:
    # Python's 1 == True and 1 == 1.0; JSON's true and 1 are different documents.
    assert list(differences({"v": 1}, {"v": True})) == [("v",)]
    assert list(differences({"v": 1}, {"v": 1.0})) == [("v",)]
    assert list(differences([1, 2], [1, 2, 3])) == [()]


def test_a_pointer_resolves_as_rfc_6901_says() -> None:
    document = {"a/b": {"c~d": [10, 20]}, "": 0}
    assert resolve(document, "#/a~1b/c~0d/1") == 20
    assert resolve(document, "/a~1b/c~0d/0") == 10
    assert resolve(document, "#") == document
    assert resolve(document, "#/") == 0
    for missing in ("#/a~1b/c~0d/2", "#/nothing", "#/a~1b/c~0d/x", "a~1b"):
        with pytest.raises(KeyError):
            resolve(document, missing)


def test_a_pointer_becomes_an_instance_location_with_integer_indices() -> None:
    document = {"items": [{"0": "a"}]}
    assert path(document, "/items/0/0") == ("items", 0, "0")


def test_a_member_is_located_through_its_reference_and_each_branch() -> None:
    entry = ("composition_lineage", 0, "reference_period")
    assert locations(PRODUCT, entry) == {
        "#/$defs/CompositionLineageEntry/properties/reference_period"
    }
    assert locations(PRODUCT, ("reference_period",)) == {"#/properties/reference_period"}
    assert locations(PRODUCT, ("technical", "compression")) == {
        "#/$defs/TechnicalMetadata/properties/compression",
        "#/$defs/TechnicalMetadata/properties/compression/anyOf/0",
        "#/$defs/TechnicalMetadata/properties/compression/anyOf/1",
    }
    assert locations(PRODUCT, ("not_a_member",)) == set()
    assert locations(PRODUCT, ("composition_lineage", "0")) == set()


def test_a_location_escapes_its_member_names() -> None:
    schema = {"properties": {"a/b": {"type": "string"}}}
    assert locations(schema, ("a/b",)) == {"#/properties/a~1b"}
    assert resolve(schema, "#/properties/a~1b") == {"type": "string"}
