"""providers/adapters/source/langgraph/models: what the LangGraph source adds to an edge beyond its place."""

from typing import TYPE_CHECKING, TypedDict

if TYPE_CHECKING:
    from etrack.models.shared.event import ModelRef
    from etrack.models.shared.payload import Payload


class EdgeFields(TypedDict, total=False):
    """What a source adds to an edge beyond its place: the tool call it belongs to, the model, what it carried."""

    call_id: str | None
    model: ModelRef
    payload: Payload
    attributes: Payload
