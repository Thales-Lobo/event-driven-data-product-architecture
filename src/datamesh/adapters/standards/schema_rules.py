"""Every validator of a published model, classified by what its schema does with it.

ADR 0013, decisions 2, 5 and 6. A published schema is its model's export, and the two
accept the same documents except where the model enforces a rule that JSON Schema
2020-12 cannot express. So every validator that a published model runs, nested models
and ``Annotated`` validators included, is one of two kinds:

- **expressed:** the schema says the same, by a clause named here;
- **stated:** the schema cannot say it, so it states it instead, at its root, under
  ``x-edp-unexpressedRules``: the rule's IRI, its version, the schema locations of the
  members it relates, and its statement in words. A reader's program finds the gap
  there without reading a sentence (decision 5).

``tests/unit/test_schema_rules.py`` fails on a validator that is neither, so a schema
without the keyword expresses every rule of its model. A stated rule's version is
pinned by a digest of its validator's code, and the same test fails when the code
changes and the digest does not (decision 6): the developer then records a new version
if the behaviour changed, or the new digest under the same version if it did not.

The digest reads the code as Python's tokens, without comments, docstrings or layout,
so rewording a statement or reformatting moves no pin. It is the same on every Python
the package supports, since the tokens are.
"""

from __future__ import annotations

import ast
import hashlib
import inspect
import io
import textwrap
import tokenize
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from typing import Annotated, Any, get_args, get_origin

from pydantic import BaseModel

from datamesh.adapters.standards.namespaces import EDP, EDP_DEFINITIONS
from datamesh.domain.metadata import DataProductMetadata, require_aligned
from datamesh.domain.scalars import TIMESTAMP_PATTERN

#: The keyword at a schema's root that states the rules it cannot express. Prefixed
#: ``x-``, the convention for a keyword of one's own, which a validator that follows the
#: core reads as an annotation (ADR 0013, decision 5).
KEYWORD = "x-edp-unexpressedRules"

Validator = Callable[..., Any]


@dataclass(frozen=True)
class Expressed:
    """A validator whose rule the schema expresses, and the clause that does it."""

    #: The JSON Schema keyword of the clause, found in every schema of a model that
    #: runs the validator.
    keyword: str
    #: The keyword's value, where one value says it; None when any value does.
    value: Any
    #: How the clause expresses the rule, for a human reader.
    how: str


@dataclass(frozen=True)
class Stated:
    """A rule the schema cannot express, as its schema states it."""

    #: The rule's term in the project's vocabulary, defined in ``docs/vocab.ttl``.
    term: str
    version: int
    #: The digest of ``code`` that ``version`` was recorded with.
    digest: str
    #: The validator, then what it calls: the code whose behaviour the version names.
    code: tuple[Validator, ...]
    #: The schema locations of the members the rule relates, as JSON Pointer fragments.
    relates: tuple[str, ...]

    @property
    def rule(self) -> str:
        return f"{EDP}{self.term}"

    def entry(self) -> dict[str, Any]:
        """The rule as the schema states it, under ``KEYWORD``."""
        return {
            "rule": self.rule,
            "version": self.version,
            "relates": list(self.relates),
            "statement": EDP_DEFINITIONS[self.term],
        }


def _model_validator(model: type[BaseModel], name: str) -> Validator:
    function: Validator = model.__pydantic_decorators__.model_validators[name].func
    return function


#: The validators whose rules every published schema of their models expresses (decision
#: 2), by qualified name.
EXPRESSED: dict[str, Expressed] = {
    "_declared_once": Expressed(
        "uniqueItems",
        True,
        "Each law once, and an if/then that keeps not_applicable alone (#177).",
    ),
    "not_text_or_boolean": Expressed(
        "type",
        None,
        "An integer or number type, which admits no string and no boolean (decision 3).",
    ),
    "_timestamp": Expressed(
        "pattern",
        TIMESTAMP_PATTERN,
        "The platform's RFC 3339 profile, as one pattern (decision 4).",
    ),
    "DataProductMetadata._laws_follow_from_the_inputs": Expressed(
        "allOf",
        None,
        "One if/then/else per law, since the laws are few and known (ADR 0011).",
    ),
}

#: The rules no published schema can express (decision 5), by their validator's
#: qualified name.
STATED: dict[str, Stated] = {
    "DataProductMetadata._lineage_is_aligned": Stated(
        term="alignedLineage",
        version=1,
        digest="1c4c235e2e9c8b34dcc969140eb5a9cb9b5e9ed8496f4719b9449bca2ca905f5",
        code=(
            _model_validator(DataProductMetadata, "_lineage_is_aligned"),
            require_aligned,
        ),
        relates=(
            "#/properties/reference_period",
            "#/$defs/CompositionLineageEntry/properties/reference_period",
        ),
    ),
}


def _from_annotation(annotation: Any, seen: set[type[BaseModel]]) -> Iterator[Validator]:
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        yield from _from_model(annotation, seen)
        return
    arguments = get_args(annotation)
    if get_origin(annotation) is Annotated:
        yield from _from_metadata(arguments[1:])
        arguments = arguments[:1]
    for argument in arguments:
        yield from _from_annotation(argument, seen)


def _from_metadata(metadata: Any) -> Iterator[Validator]:
    # AfterValidator, BeforeValidator, WrapValidator and PlainValidator carry ``func``.
    for item in metadata:
        if callable(function := getattr(item, "func", None)):
            yield function


def _from_model(
    model: type[BaseModel],
    seen: set[type[BaseModel]],
    left_out: frozenset[str] = frozenset(),
) -> Iterator[Validator]:
    if model in seen:
        return
    seen.add(model)
    decorators = model.__pydantic_decorators__
    for decorator in decorators.model_validators.values():
        yield decorator.func
    for field_decorator in decorators.field_validators.values():
        if not set(field_decorator.info.fields) <= left_out:
            yield field_decorator.func
    for name, field in model.model_fields.items():
        if name not in left_out:
            yield from _from_metadata(field.metadata)
            yield from _from_annotation(field.annotation, seen)


def validators(
    model: type[BaseModel], left_out: Iterable[str] = ()
) -> dict[str, Validator]:
    """Every validator the model runs on the members its schema publishes, nested models
    included, by qualified name. A member ``left_out`` of the schema, such as an event's
    attributes that travel in its envelope, is checked where it is published instead."""
    found = _from_model(model, set(), frozenset(left_out))
    return {function.__qualname__: function for function in found}


def unclassified(model: type[BaseModel], left_out: Iterable[str] = ()) -> list[str]:
    """The model's validators that are neither expressed nor stated: each is an error."""
    return sorted(set(validators(model, left_out)) - set(EXPRESSED) - set(STATED))


def stated(model: type[BaseModel], left_out: Iterable[str] = ()) -> list[Stated]:
    """The rules the model enforces and its schema states, in the order of their terms."""
    names = set(validators(model, left_out))
    return sorted(
        (rule for name, rule in STATED.items() if name in names),
        key=lambda rule: rule.term,
    )


_LAYOUT = frozenset(
    {
        tokenize.COMMENT,
        tokenize.NL,
        tokenize.NEWLINE,
        tokenize.INDENT,
        tokenize.DEDENT,
        tokenize.ENDMARKER,
    }
)


def _code(function: Validator) -> str:
    """A function's code as its tokens, without its docstring, comments or layout."""
    source = textwrap.dedent(inspect.getsource(function))
    lines = source.splitlines(keepends=True)
    definition = ast.parse(source).body[0]
    if isinstance(definition, (ast.FunctionDef, ast.AsyncFunctionDef)) and (
        ast.get_docstring(definition, clean=False) is not None
    ):
        docstring = definition.body[0]
        del lines[docstring.lineno - 1 : docstring.end_lineno]
    tokens = tokenize.generate_tokens(io.StringIO("".join(lines)).readline)
    return " ".join(token.string for token in tokens if token.type not in _LAYOUT)


def code_digest(code: tuple[Validator, ...]) -> str:
    """The digest a stated rule's version is pinned to (decision 6)."""
    return hashlib.sha256("\n".join(_code(f) for f in code).encode()).hexdigest()
