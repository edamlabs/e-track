"""models/shared/fact: Fact — a business event as a typed value: its class names it, its fields type it.

A project subclasses `Fact` once per event it wants counted and kept (`BoundaryCrossed`, `HandedOver`): the subclass
name is the fact's schema name, its fields what it carries, and `labels` the fields a metric may be split by — closed
sets only (an enum, a bool, a `Literal`), so a label never explodes into a series per value. `run.fact(value)` emits it
as one frame under what is running, validated against its own class.

Serves 3 entities: logic, providers/adapters, providers/drivers.
"""

from typing import TYPE_CHECKING, ClassVar, Final

import msgspec

if TYPE_CHECKING:
    from etrack.models.shared.payload import Payload

### the field types a label may have: a closed set of values, so a metric never grows a series per value.
CLOSED: Final[tuple[type, ...]] = (msgspec.inspect.EnumType, msgspec.inspect.BoolType, msgspec.inspect.LiteralType)

### the attributes a fact's frame carries: its schema name, and which of its fields are labels.
FACT: Final[str] = "etrack.fact"
LABELS: Final[str] = "etrack.fact.labels"


class Fact(msgspec.Struct, frozen=True, kw_only=True):
    """The base of every business event: subclass it, type its fields, name in `labels` the closed ones to count by."""

    labels: ClassVar[frozenset[str]] = frozenset()

    ##### PUBLIC #####

    @classmethod
    def closed(cls) -> tuple[str, ...]:
        """The labels, sorted — each a field of a closed type; a `ValueError` names the ones that are not."""
        fields = {field.name: msgspec.inspect.type_info(field.type) for field in msgspec.structs.fields(cls)}
        wrong = sorted(label for label in cls.labels if not isinstance(fields.get(label), CLOSED))
        match wrong:
            case []:
                return tuple(sorted(cls.labels))
            case _:
                msg = f"{cls.__name__}: labels {wrong} are not fields of a closed type (an enum, a bool, a Literal)"
                raise ValueError(msg)

    def valid(self) -> Payload:
        """The fact as plain values, validated against its own class; a `ValueError` says why it is not."""
        kind = type(self)
        try:
            return msgspec.to_builtins(msgspec.convert(msgspec.to_builtins(self), kind))
        except msgspec.ValidationError as failure:
            msg = f"{kind.__name__}: {failure}"
            raise ValueError(msg) from failure
