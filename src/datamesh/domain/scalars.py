"""The metadata's scalar types, each accepting exactly what its published schema does.

The models are the validator, and each published schema is a model's export (ADR 0013).
For the two to accept the same documents, a scalar must not be laxer than its schema
type. Pydantic's lax mode is: it reads ``"5"`` and ``true`` as integers, which a schema's
``integer`` rejects. Its strict mode is stricter than the schema the other way: it
rejects ``5.0``, which a schema's ``integer`` accepts, and an ISO string for a timestamp
wherever a dict is validated, which is how the open readers and FastAPI read. So neither
mode is the schema's, and each type here removes the laxness its schema type does not
share, one type at a time.

A timestamp's form is narrowed the same way. A ``format`` is only an annotation by
default, so a schema validator accepted any string as a timestamp, and the model
accepted forms no other reader would: a space as separator, no seconds, no offset, or a
number of seconds since 1970. One pattern is now both the model's check on a string and
the schema's ``pattern``, so the published contract asserts the form it names, in a
keyword every validator checks.
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Annotated, Any

from pydantic import AwareDatetime, BeforeValidator, Field

# The pattern is built from named parts, and uses only literal characters, character
# classes, groups, alternation and bounded quantifiers: every regular-expression engine
# a schema validator uses reads those alike, including those without lookaround.

#: Years 0001 to 9999: Python's datetime holds no year 0000.
_YEAR = r"(?:000[1-9]|00[1-9][0-9]|0[1-9][0-9]{2}|[1-9][0-9]{3})"
#: The years whose February has a 29th: divisible by 4, and by 400 if a century.
_LEAP_YEAR = (
    r"(?:[0-9]{2}(?:0[48]|[2468][048]|[13579][26])"
    r"|(?:0[48]|[2468][048]|[13579][26])00)"
)
#: Month and day in any year, the 29th of February apart.
_MONTH_DAY = (
    r"(?:(?:0[13578]|1[02])-(?:0[1-9]|[12][0-9]|3[01])"
    r"|(?:0[469]|11)-(?:0[1-9]|[12][0-9]|30)"
    r"|02-(?:0[1-9]|1[0-9]|2[0-8]))"
)
_DATE = rf"(?:{_YEAR}-{_MONTH_DAY}|{_LEAP_YEAR}-02-29)"
#: Seconds required; no leap second; at most six fractional digits, as Python keeps.
_TIME = r"(?:[01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9](?:\.[0-9]{1,6})?"
_OFFSET = r"(?:[Zz]|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])"

#: An offset date-time with seconds, in the profile Python's datetime can hold. The
#: model checks a string against it, and the published schema states it as ``pattern``.
TIMESTAMP_PATTERN = rf"^{_DATE}[Tt]{_TIME}{_OFFSET}$"
_TIMESTAMP = re.compile(TIMESTAMP_PATTERN)


def _timestamp(value: Any) -> Any:
    """A datetime passes to pydantic; a string only in the profile; nothing else."""
    if isinstance(value, datetime):
        return value
    if isinstance(value, str) and _TIMESTAMP.fullmatch(value):
        return value
    raise ValueError(
        "a timestamp is a date-time with seconds and an offset, such as"
        " 2026-01-31T12:00:00Z"
    )


def not_text_or_boolean(value: Any) -> Any:
    """A number in JSON is neither a string nor a boolean, whatever it would parse to.

    A bounded number puts its bounds before this check, ``Annotated[float, Field(ge=0),
    BeforeValidator(not_text_or_boolean)]``: pydantic applies the metadata in order, and
    bounds after a before-validator cannot reach the number, so it exports them as ``ge``
    and ``le``, which no schema validator knows.
    """
    if isinstance(value, (str, bytes, bytearray, bool)):
        raise ValueError(f"a number, not {type(value).__name__} {value!r}")
    return value


#: A point in time, with its offset.
Timestamp = Annotated[
    AwareDatetime,
    BeforeValidator(_timestamp),
    Field(json_schema_extra={"pattern": TIMESTAMP_PATTERN}),
]
#: An integer, as a schema's ``integer`` reads one: ``5`` and ``5.0``, never ``"5"`` or
#: ``true``. Pydantic's lax ``int`` then takes an integral float and refuses any other.
Integer = Annotated[int, BeforeValidator(not_text_or_boolean)]
#: A number, as a schema's ``number`` reads one: an integer or a float, never a string or
#: a boolean.
Number = Annotated[float, BeforeValidator(not_text_or_boolean)]
