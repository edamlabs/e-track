"""tests/support/graph: a LangGraph StateGraph over any state schema, the one place its typing gap is acknowledged."""

from typing import Protocol

from langgraph.graph import MessagesState, StateGraph


def state_graph(schema: type) -> StateGraph:
    """A new StateGraph over `schema`.

    ### ty cannot prove a TypedDict (MessagesState) meets StateGraph's bound; LangGraph accepts it at runtime."""
    return StateGraph(schema)  # ty: ignore[invalid-argument-type]


class NodeFn(Protocol):
    """An async node over the messages state, called by name."""

    async def __call__(self, state: MessagesState) -> dict[str, list[object]]: ...
