"""models/providers: what the providers' own signatures carry."""

from typing import TYPE_CHECKING, TypedDict

if TYPE_CHECKING:
    from etrack.models.event import ModelRef
    from etrack.models.shared.payload import Payload


class EdgeFields(TypedDict, total=False):
    """What a source adds to an edge beyond its place: the tool call it belongs to, the model, what it carried."""

    call_id: str
    model: ModelRef
    payload: Payload
    attributes: Payload
