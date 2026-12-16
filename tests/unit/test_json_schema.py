"""The published JSON Schemas (#25, ADR 0005): current, valid, closed, and immutable."""

from __future__ import annotations

import itertools
import json
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any

import export_schemas as es
import pytest
from jsonschema import Draft202012Validator
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from datamesh.adapters.standards import cloudevents, json_schema
from datamesh.adapters.standards.json_schema import (
    DIALECT,
    EVENT_ATTRIBUTES,
    REPOSITORY_URL,
    SCHEMAS,
    schema_path,
)
from datamesh.domain.events import BaseDataUpdatedEvent, DataProductRecalculatedEvent
from datamesh.domain.metadata import (
    BaseDataMetadata,
    BusinessMetadata,
    DataProductMetadata,
    GovernanceMetadata,
    OperationalMetadata,
    Provenance,
    TechnicalMetadata,
)

ROOT = Path(__file__).resolve().parents[2]
TREE = es._tree(ROOT)
NOW = datetime(2026, 2, 1, tzinfo=UTC)
#: The current version of one schema: the scenarios below hold at whatever version it is.
EVENT = SCHEMAS["BaseDataUpdated"].path


def _committed(name: str) -> dict[str, Any]:
    schema: dict[str, Any] = json.loads(TREE[SCHEMAS[name].path])
    return schema


def test_every_declared_schema_is_committed_exactly_as_its_model_exports_it() -> None:
    # A model changed without a new version, or a version declared and never exported.
    assert {path: TREE.get(path) for path in es.exports()} == es.exports()


def test_every_published_schema_is_valid_2020_12_and_identified_by_its_own_url() -> None:
    schemas = {path: content for path, content in TREE.items() if path.endswith(".json")}
    assert schemas  # the OpenLineage facets' (#124) are checked too
    for path, content in schemas.items():
        assert es._document_problems(path, content) == []
        assert json.loads(content)["$id"] == f"{REPOSITORY_URL}/{path}"


def _objects(node: Any) -> Iterator[dict[str, Any]]:
    """Every subschema that describes an object, at any depth."""
    if isinstance(node, dict):
        if node.get("type") == "object":
            yield node
        for value in node.values():
            yield from _objects(value)
    elif isinstance(node, list):
        for value in node:
            yield from _objects(value)


@pytest.mark.parametrize("name", sorted(SCHEMAS))
def test_every_write_is_closed_at_every_depth(name: str) -> None:
    # SPEC: the platform never writes a member its schema does not declare.
    objects = list(_objects(_committed(name)))
    assert objects
    assert all(obj.get("additionalProperties") is False for obj in objects)


@pytest.mark.parametrize(
    ("name", "event"),
    [
        (
            "BaseDataUpdated",
            BaseDataUpdatedEvent(
                base_data_id="base_industrial_production",
                reference_period="2026-01",
                version=2,
                occurred_at=NOW,
            ),
        ),
        (
            "DataProductRecalculated",
            DataProductRecalculatedEvent(
                product_id="monthly_gdp",
                reference_period="2026-01",
                version=3,
                occurred_at=NOW,
            ),
        ),
    ],
)
def test_an_event_schema_describes_exactly_the_data_its_cloudevent_carries(
    name: str, event: BaseDataUpdatedEvent | DataProductRecalculatedEvent
) -> None:
    schema = _committed(name)
    data = cloudevents.envelope(event, "http://localhost:8001")["data"]
    Draft202012Validator(schema).validate(data)
    # The members carried as context attributes are not in data, nor in its schema.
    assert set(schema["properties"]) == set(data)
    assert not set(EVENT_ATTRIBUTES) & set(schema["properties"])


def test_a_stale_export_of_an_unpublished_version_is_reported_as_stale() -> None:
    tree = {**TREE, EVENT: TREE[EVENT].replace(b"Base Data Id", b"Base data id")}
    assert es.check(tree, base={}) == [
        f"{EVENT}: is not its model's export. Run scripts/export_schemas.py."
    ]


def test_a_published_version_that_changes_needs_a_new_version() -> None:
    tree = {**TREE, EVENT: TREE[EVENT].replace(b"Base Data Id", b"Base data id")}
    assert es.check(tree, base={EVENT: TREE[EVENT]}) == [
        f"{EVENT}: is not its model's export. It is published, so the change needs a new"
        " version (docs/SPEC.md).",
        f"{EVENT}: published, and changed; publish a new version instead",
    ]


def test_a_published_version_that_disappears_is_reported() -> None:
    old = "docs/schemas/edp/0-9-0/BaseDataUpdated.json"
    assert es.check(TREE, base={old: b"{}"}) == [
        f"{old}: published, and removed; a published version stays"
    ]


def test_a_file_above_the_declared_version_is_reported() -> None:
    major, minor, _ = SCHEMAS["BaseDataUpdated"].version.split(".")
    ahead = schema_path("BaseDataUpdated", f"{major}.{int(minor) + 1}.0")
    content = TREE[EVENT].replace(EVENT.encode(), ahead.encode())
    assert es.check({**TREE, ahead: content}, base={}) == [
        f"{ahead}: above the declared version of BaseDataUpdated"
    ]


def test_a_schema_with_another_id_or_an_invalid_keyword_is_reported() -> None:
    path = "docs/schemas/other/1-0-0/X.json"
    document = {"$schema": DIALECT, "$id": "https://example.org/X", "type": "objekt"}
    problems = es.check({**TREE, path: es.render(document)}, base={})
    assert [problem.split(" (")[0] for problem in problems] == [
        f"{path}: $id is not the file's own URL, {REPOSITORY_URL}/{path}",
        f"{path}: not a valid JSON Schema 2020-12",
    ]


def test_a_published_profile_is_immutable_and_not_read_as_a_schema() -> None:
    # The profile's tables live beside the schemas (ADR 0007): never JSON Schemas, and
    # never changed once published.
    table = "docs/schemas/profile/1-0-0/profile.csv"
    assert es.check({**TREE, table: b"shapeID\n"}, base={}) == []
    assert es.check({**TREE, table: b"shapeID,note\n"}, base={table: b"shapeID\n"}) == [
        f"{table}: published, and changed; publish a new version instead"
    ]


def test_export_writes_what_is_missing_and_never_rewrites_a_published_file() -> None:
    tree = {path: content for path, content in TREE.items() if path != EVENT}
    assert es.export(tree, base={}) == ({EVENT: TREE[EVENT]}, [])
    stale = {**TREE, EVENT: b"{}\n"}
    assert es.export(stale, base={EVENT: b"{}\n"}) == (
        {},
        [f"{EVENT}: published; declare a new version (docs/SPEC.md)"],
    )


class _Sub(BaseModel):
    model_config = ConfigDict(extra="forbid")
    x: int


class _Outer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    one: _Sub
    maybe: _Sub | None = None
    many: list[Annotated[_Sub, Field(description="annotated items")]] = []


def test_an_open_reader_discards_unknown_members_at_every_depth() -> None:
    # SPEC, "Readers", step 2: in a nested model, an optional one, and a list of them.
    document = {
        "one": {"x": 1, "new": "a"},
        "maybe": {"x": 2, "new": "b"},
        "many": [{"x": 3, "new": "c"}],
        "added": True,
    }
    assert json_schema.read_open(_Outer, document) == _Outer(
        one=_Sub(x=1), maybe=_Sub(x=2), many=[_Sub(x=3)]
    )
    # What is unknown is discarded, never coerced into what is known.
    assert json_schema.read_open(_Outer, {"one": {"x": 1}, "maybe": None}).maybe is None


def test_an_open_reader_still_validates_what_it_knows() -> None:
    with pytest.raises(ValidationError):
        json_schema.read_open(_Outer, {"one": {"x": "one"}, "new": 1})
    with pytest.raises(ValidationError):
        json_schema.read_open(_Outer, ["not", "an", "object"])


def test_the_records_the_catalog_reads_lose_only_what_their_model_does_not_know() -> None:
    lineage = {
        "base_data_id": "base_industrial_production",
        "reference_period": "2026-01",
        "version": 1,
        "timestamp_used": "2026-02-01T00:00:00Z",
        "applicable_laws": ["not_applicable"],
    }
    record = DataProductMetadata(
        technical=TechnicalMetadata(source_system="orchestrator"),
        operational=OperationalMetadata(last_refresh=NOW),
        business=BusinessMetadata(domain="economy", description="GDP"),
        governance=GovernanceMetadata(
            owner_domain="economy", applicable_laws=["not_applicable"]
        ),
        reference_period="2026-01",
        composition_lineage=[lineage],
        laws_not_inherited=[],
        rule_id="gdp",
    ).model_dump(mode="json")
    newer = {
        **record,
        "note": "a newer writer's member",
        "technical": {**record["technical"], "checksum": "sha256:0"},
        "composition_lineage": [{**lineage, "weight": 0.4}],
    }
    assert (
        json_schema.read_open(DataProductMetadata, newer).model_dump(mode="json")
        == record
    )


@pytest.mark.parametrize(
    ("uri", "named"),
    [
        (SCHEMAS["BaseDataUpdated"].id, ("BaseDataUpdated", 1)),
        (json_schema.schema_id("BaseDataUpdated", "2.1.0"), ("BaseDataUpdated", 2)),
        ("https://example.org/docs/schemas/edp/1-0-0/BaseDataUpdated.json", None),
        (f"{REPOSITORY_URL}/docs/schemas/edp/one-0-0/BaseDataUpdated.json", None),
        (f"{REPOSITORY_URL}/docs/schemas/edp/1-0/BaseDataUpdated.json", None),
        (f"{REPOSITORY_URL}/docs/schemas/edp/1-0-0/BaseDataUpdated.yaml", None),
    ],
)
def test_a_schema_id_names_its_schema_and_major_version(
    uri: str, named: tuple[str, int] | None
) -> None:
    assert json_schema.named_schema(uri) == named


@dataclass(frozen=True)
class _Stored:
    metadata_schema: str
    asset_metadata: dict[str, Any]


def _stored_product() -> dict[str, Any]:
    return DataProductMetadata(
        technical=TechnicalMetadata(source_system="orchestrator"),
        operational=OperationalMetadata(last_refresh=NOW),
        business=BusinessMetadata(domain="economy", description="GDP"),
        governance=GovernanceMetadata(
            owner_domain="economy", applicable_laws=["not_applicable"]
        ),
        reference_period="2026-01",
        composition_lineage=[
            {
                "base_data_id": "base_industrial_production",
                "reference_period": "2026-01",
                "version": 1,
                "timestamp_used": "2026-02-01T00:00:00Z",
                "applicable_laws": ["not_applicable"],
            }
        ],
        laws_not_inherited=[],
        rule_id="gdp",
    ).model_dump(mode="json")


def test_a_stored_record_is_read_openly_at_the_schema_it_names() -> None:
    newer = {**_stored_product(), "note": "a newer writer's member"}
    stored = _Stored(SCHEMAS["DataProductMetadata"].id, newer)
    read = json_schema.read_record(DataProductMetadata, stored)
    assert read.model_dump(mode="json") == _stored_product()


#: The next major version of the products' schema, whatever the current one is.
_NEXT_MAJOR = f"{SCHEMAS['DataProductMetadata'].major + 1}.0.0"


@pytest.mark.parametrize(
    "named",
    [
        pytest.param(
            json_schema.schema_id("DataProductMetadata", _NEXT_MAJOR), id="another-major"
        ),
        pytest.param(SCHEMAS["BaseDataMetadata"].id, id="another-schema"),
        pytest.param("https://example.org/DataProductMetadata.json", id="not-ours"),
    ],
)
def test_a_stored_record_of_a_schema_the_reader_does_not_read_is_refused(
    named: str,
) -> None:
    # ADR 0005, decision 5: refused before any member is read, since a member this reader
    # knows may mean something else there. The metadata itself is valid here.
    with pytest.raises(json_schema.UnknownSchemaError, match="this reader knows major"):
        json_schema.read_record(DataProductMetadata, _Stored(named, _stored_product()))


def _stored_base_data(laws: list[str] | None) -> dict[str, Any]:
    """A Base Data record's metadata, valid but for its laws; None leaves them out."""
    document = BaseDataMetadata(
        technical=TechnicalMetadata(source_system="csv"),
        operational=OperationalMetadata(last_refresh=NOW),
        business=BusinessMetadata(domain="industry", description="Production."),
        governance=GovernanceMetadata(owner_domain="economy", applicable_laws=["lgpd"]),
        provenance=Provenance(
            extraction_timestamp=NOW, reference_period="2026-01", raw_data_pointer="f"
        ),
    ).model_dump(mode="json")
    governance = {
        k: v for k, v in document["governance"].items() if k != "applicable_laws"
    }
    if laws is not None:
        governance["applicable_laws"] = laws
    return {**document, "governance": governance}


@pytest.mark.parametrize(
    "laws",
    [
        pytest.param(["LGPD_compliant"], id="unknown"),
        pytest.param([], id="empty"),
        pytest.param(None, id="missing"),
        pytest.param(["not_applicable", "lgpd"], id="none-with-a-law"),
        pytest.param(["lgpd", "lgpd"], id="repeated"),
    ],
)
def test_the_published_schema_rejects_every_undeclared_law_the_model_rejects(
    laws: list[str] | None,
) -> None:
    # ADR 0010, decision 5: each rule about laws is one JSON Schema can state, so the
    # contract a reader in another language validates against rejects exactly these
    # too; none of them is a loss for #178.
    document = _stored_base_data(laws)
    assert not Draft202012Validator(_committed("BaseDataMetadata")).is_valid(document)
    with pytest.raises(ValidationError):
        BaseDataMetadata.model_validate(document)


@pytest.mark.parametrize("laws", [["lgpd"], ["not_applicable"]])
def test_the_published_schema_accepts_a_law_or_its_declared_absence(
    laws: list[str],
) -> None:
    document = _stored_base_data(laws)
    Draft202012Validator(_committed("BaseDataMetadata")).validate(document)
    assert BaseDataMetadata.model_validate(document).governance.applicable_laws == laws


_REASON = "No person can be identified from the output."


def _products_under_every_combination_of_laws() -> Iterator[tuple[dict[str, Any], bool]]:
    """Each small product document about laws, and whether ADR 0011 allows it.

    Two inputs, each under the LGPD or under no law; a product that declares it or not;
    and every way to explain a drop. The rule is restated here rather than imported, so
    the model and the schema are both checked against it.
    """
    codes = ("lgpd", "not_applicable")
    explanations: list[tuple[list[dict[str, str]], bool]] = [
        ([], True),
        ([{"law": "lgpd", "reason": _REASON}], True),
        ([{"law": "lgpd", "reason": _REASON}, {"law": "lgpd", "reason": "x"}], False),
        ([{"law": "lgpd", "reason": " "}], False),
        ([{"law": "not_applicable", "reason": _REASON}], False),
    ]
    stored = _stored_product()
    (entry,) = stored["composition_lineage"]
    for first, second, declared in itertools.product(codes, repeat=3):
        dropped = "lgpd" in (first, second) and declared != "lgpd"
        for explanation, well_formed in explanations:
            yield (
                {
                    **stored,
                    "governance": {**stored["governance"], "applicable_laws": [declared]},
                    "composition_lineage": [
                        {**entry, "applicable_laws": [first]},
                        {**entry, "applicable_laws": [second]},
                    ],
                    "laws_not_inherited": explanation,
                },
                well_formed and bool(explanation) == dropped,
            )


def test_the_model_and_the_published_schema_agree_on_every_composition_of_laws() -> None:
    # ADR 0011, decision 6: the rule relates two values of one document, which JSON Schema
    # can state here because the laws are a closed set (F-003). So it is in the contract.
    published = Draft202012Validator(_committed("DataProductMetadata"))
    verdicts = []
    for document, allowed in _products_under_every_combination_of_laws():
        assert published.is_valid(document) == allowed, document
        try:
            DataProductMetadata.model_validate(document)
            accepted = True
        except ValidationError:
            accepted = False
        assert accepted == allowed, document
        verdicts.append(allowed)
    # Both verdicts occur, so neither validator can pass by accepting or refusing all.
    assert (verdicts.count(True), verdicts.count(False)) == (8, 32)
