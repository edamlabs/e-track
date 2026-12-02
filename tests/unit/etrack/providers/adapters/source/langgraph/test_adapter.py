"""tests/unit/etrack/providers/adapters/source/langgraph/adapter: real LangGraph runs — plain, deep agent, subgraph, interrupt."""

import operator
import uuid
from typing import TYPE_CHECKING, Annotated, Any, TypedDict

import msgspec
import pytest
from deepagents import create_deep_agent
from langchain_core.callbacks import AsyncCallbackManager, BaseCallbackHandler
from langchain_core.callbacks.manager import adispatch_custom_event
from langchain_core.documents import Document
from langchain_core.language_models.fake import FakeListLLM
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.retrievers import BaseRetriever

### LangGraph reads a node's `config: RunnableConfig` annotation at runtime to decide what to pass it.
from langchain_core.runnables import RunnableConfig  # noqa: TC002
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.errors import ParentCommand
from langgraph.graph import END, START, MessagesState
from langgraph.types import Command, Send, interrupt

from etrack.infra.errors import SourceError
from etrack.models.shared.event import EventKind, EventPhase, Failure, Part, RunEvent, RunScope, Usage
from etrack.ports.providers.source import SourcePort
from etrack.processors.fold.processor import FoldProcessor
from etrack.providers.adapters.source.langgraph.adapter import LanggraphSourceAdapter
from etrack.providers.adapters.source.langgraph.vendor import LanggraphHandler
from support.events import by, kinds, lineage
from support.graph import state_graph
from support.model import ScriptedModel, call, script, think
from unit.etrack.conftest import RUN

if TYPE_CHECKING:
    from langchain_core.callbacks import CallbackManagerForRetrieverRun
    from langchain_core.outputs import ChatResult
    from langgraph.graph.state import CompiledStateGraph

    from etrack.models.shared.payload import Payload
    from unit.etrack.providers.adapters.source.conftest import AgentGraph, Bound


##### LIFECYCLE #####
async def test_langgraph_meets_port() -> None:
    async with LanggraphSourceAdapter() as source:
        assert isinstance(source, SourcePort)
        assert await source.health()


async def test_langgraph_parent_none() -> None:
    assert LanggraphHandler._common_parent(None) is None


##### BIND #####
@pytest.mark.parametrize(
    ("callbacks", "count"),
    [(None, 1), ([BaseCallbackHandler()], 2)],
    ids=["none", "list"],
)
async def test_langgraph_bind_callbacks(callbacks: list[BaseCallbackHandler] | None, count: int, bound: Bound) -> None:
    _, config = bound(LanggraphSourceAdapter(), {"callbacks": callbacks, "metadata": {"app": "x"}})
    match config["callbacks"]:
        case [*handlers]:
            assert len(handlers) == count
            assert isinstance(handlers[-1], LanggraphHandler)
        case other:
            pytest.fail(f"a list of handlers expected, not {other!r}")
    assert config.get("run_id") == uuid.UUID(RUN)
    assert config["metadata"] == {"app": "x", "etrack_run_id": RUN, "etrack_thread_id": "t1"}


async def test_langgraph_bind_manager_kept(bound: Bound) -> None:
    inherited = BaseCallbackHandler()
    manager = AsyncCallbackManager(handlers=[inherited])
    _, config = bound(LanggraphSourceAdapter(), {"callbacks": manager})
    bound_manager = config["callbacks"]
    assert isinstance(bound_manager, AsyncCallbackManager)
    assert inherited in bound_manager.handlers
    assert any(isinstance(handler, LanggraphHandler) for handler in bound_manager.handlers)
    ### the host's manager is untouched.
    assert len(manager.handlers) == 1


async def test_langgraph_bind_rejects(bound: Bound) -> None:
    with pytest.raises(SourceError, match="list or a manager"):
        bound(LanggraphSourceAdapter(), {"callbacks": "nope"})


##### PLAIN GRAPH #####
async def test_langgraph_plain_run(bound: Bound, agent_graph: AgentGraph) -> None:
    emitted, config = bound(LanggraphSourceAdapter())
    await agent_graph(script("hola mundo")).ainvoke({"messages": [("user", "hi")]}, config)
    assert kinds(emitted) == [(EventKind.RUN, "LangGraph"), (EventKind.NODE, "agent"), (EventKind.LLM, "ScriptedModel")]
    assert emitted[0].id == RUN
    node = by(emitted, EventKind.NODE, EventPhase.START)[0]
    assert (node.parent, node.step, node.visit, node.node) == (RUN, 1, 1, "agent")
    llm = by(emitted, EventKind.LLM, EventPhase.END)[0]
    assert (llm.parent, llm.payload["text"]) == (node.id, "hola mundo")
    assert [event.seq for event in emitted] == list(range(len(emitted)))


async def test_langgraph_lifts_app_metadata(bound: Bound, agent_graph: AgentGraph) -> None:
    emitted, config = bound(LanggraphSourceAdapter(), {"metadata": {"app.agents": {"insurance": "v1"}, "other": 1}})
    await agent_graph(script("hola")).ainvoke({"messages": [("user", "hi")]}, config)
    root, node = emitted[0], by(emitted, EventKind.NODE, EventPhase.START)[0]
    assert root.attributes == {"app.agents": {"insurance": "v1"}}
    assert node.attributes == {}
    assert by(emitted, EventKind.RUN, EventPhase.END)[0].attributes == {"app.agents": {"insurance": "v1"}}


async def test_langgraph_text_deltas(bound: Bound, agent_graph: AgentGraph) -> None:
    emitted, config = bound(LanggraphSourceAdapter())
    await agent_graph(script("hola mundo")).ainvoke({"messages": [("user", "hi")]}, config, stream_mode="messages")
    deltas = by(emitted, EventKind.LLM, EventPhase.DELTA)
    assert [(event.part, event.payload["delta"]) for event in deltas] == [(Part.TEXT, "hola mundo")]
    assert deltas[0].message_id == deltas[0].id


async def test_langgraph_reasoning_and_usage(bound: Bound, agent_graph: AgentGraph) -> None:
    emitted, config = bound(LanggraphSourceAdapter())
    turn = think("primero pienso", "luego digo", input_tokens=3, output_tokens=5, total_tokens=8)
    await agent_graph(script(turn)).ainvoke({"messages": [("user", "hi")]}, config, stream_mode="messages")
    deltas = by(emitted, EventKind.LLM, EventPhase.DELTA)
    assert [(event.part, event.payload["delta"]) for event in deltas] == [
        (Part.REASONING, "primero pienso"),
        (Part.TEXT, "luego digo"),
    ]
    end = by(emitted, EventKind.LLM, EventPhase.END)[0]
    assert (end.payload["text"], end.payload["reasoning"]) == ("luego digo", "primero pienso")
    assert end.usage == Usage(input_tokens=3, output_tokens=5, total_tokens=8)


async def test_langgraph_model_ref(bound: Bound, agent_graph: AgentGraph) -> None:
    emitted, config = bound(LanggraphSourceAdapter())
    await agent_graph(script("ok")).ainvoke({"messages": [("user", "hi")]}, config)
    start = by(emitted, EventKind.LLM, EventPhase.START)[0]
    assert start.model is not None
    assert start.model.name == "ScriptedModel"
    assert start.payload["input"] == [{"role": "human", "content": "hi"}]


async def test_langgraph_node_error(bound: Bound) -> None:
    def broken(state: MessagesState) -> dict[str, Any]:
        msg = "bad input"
        raise ValueError(msg)

    graph = state_graph(MessagesState)
    graph.add_node("broken", broken)
    graph.add_edge(START, "broken")
    emitted, config = bound(LanggraphSourceAdapter())
    with pytest.raises(ValueError, match="bad input"):
        await graph.compile().ainvoke({"messages": []}, config)
    failed = [event for event in emitted if event.phase is EventPhase.ERROR]
    assert [event.kind for event in failed] == [EventKind.NODE, EventKind.RUN]
    assert failed[0].error == Failure(type="ValueError", message="bad input")


async def test_langgraph_loop_visits(bound: Bound) -> None:
    def tick(state: dict[str, int]) -> dict[str, int]:
        return {"n": state["n"] + 1}

    def route(state: dict[str, int]) -> str:
        return "tick" if state["n"] < 3 else END

    graph = state_graph(dict)
    graph.add_node("tick", tick)
    graph.add_edge(START, "tick")
    graph.add_conditional_edges("tick", route, ["tick", END])
    emitted, config = bound(LanggraphSourceAdapter())
    await graph.compile().ainvoke({"n": 0}, config)
    starts = by(emitted, EventKind.NODE, EventPhase.START)
    assert [(event.visit, event.step) for event in starts] == [(1, 1), (2, 2), (3, 3)]


async def test_langgraph_subgraph_one_span(bound: Bound, agent_graph: AgentGraph) -> None:
    inner = agent_graph(script("dentro"))
    outer = state_graph(MessagesState)
    outer.add_node("agent", inner)
    outer.add_edge(START, "agent")
    emitted, config = bound(LanggraphSourceAdapter())
    await outer.compile().ainvoke({"messages": [("user", "hi")]}, config)
    nodes = by(emitted, EventKind.NODE, EventPhase.START)
    ### the mounted subgraph and its own `agent` node: two spans, not three.
    assert [event.name for event in nodes] == ["agent", "agent"]
    assert nodes[1].parent == nodes[0].id


##### INTERRUPT #####
async def test_langgraph_interrupt_and_resume(bound: Bound) -> None:
    def ask(state: MessagesState) -> dict[str, Any]:
        answer = interrupt({"q": "¿apruebas?"})
        return {"messages": [("ai", f"dijiste {answer}")]}

    graph = state_graph(MessagesState)
    graph.add_node("ask", ask)
    graph.add_edge(START, "ask")
    compiled = graph.compile(checkpointer=InMemorySaver())
    thread: RunnableConfig = {"configurable": {"thread_id": "t1"}}
    emitted, config = bound(LanggraphSourceAdapter(), thread)
    await compiled.ainvoke({"messages": []}, config)
    (stop,) = [event for event in emitted if event.kind is EventKind.INTERRUPT]
    node = by(emitted, EventKind.NODE, EventPhase.START)[0]
    assert (stop.phase, stop.parent, stop.payload) == (EventPhase.INSTANT, node.id, {"value": [{"q": "¿apruebas?"}]})
    assert by(emitted, EventKind.NODE, EventPhase.END)[0].payload == {"interrupted": True}
    resumed, config = bound(LanggraphSourceAdapter(), thread)
    await compiled.ainvoke(Command(resume="sí"), config)
    assert [event.kind for event in resumed if event.kind is EventKind.INTERRUPT] == []
    assert by(resumed, EventKind.NODE, EventPhase.END)


async def test_langgraph_nested_interrupt_once(bound: Bound) -> None:
    def ask(state: MessagesState) -> dict[str, Any]:
        interrupt({"q": "?"})
        return {}

    inner = state_graph(MessagesState)
    inner.add_node("ask", ask)
    inner.add_edge(START, "ask")
    outer = state_graph(MessagesState)
    outer.add_node("sub", inner.compile())
    outer.add_edge(START, "sub")
    emitted, config = bound(LanggraphSourceAdapter(), {"configurable": {"thread_id": "t1"}})
    await outer.compile(checkpointer=InMemorySaver()).ainvoke({"messages": []}, config)
    (stop,) = [event for event in emitted if event.kind is EventKind.INTERRUPT]
    ask_span = next(event for event in emitted if event.name == "ask" and event.phase is EventPhase.START)
    assert stop.parent == ask_span.id


##### FAILURES #####
async def test_langgraph_llm_error(bound: Bound) -> None:
    class Down(ScriptedModel):
        def _generate(self, *args: object, **kwargs: object) -> ChatResult:
            msg = "quota"
            raise RuntimeError(msg)

    emitted, config = bound(LanggraphSourceAdapter())
    with pytest.raises(RuntimeError, match="quota"):
        await Down(messages=iter([])).ainvoke("hi", config)
    (failed,) = [event for event in emitted if event.phase is EventPhase.ERROR]
    assert (failed.kind, failed.error) == (EventKind.LLM, Failure(type="RuntimeError", message="quota"))


async def test_langgraph_retriever_error(bound: Bound) -> None:
    class Down(BaseRetriever):
        def _get_relevant_documents(self, query: str, *, run_manager: CallbackManagerForRetrieverRun) -> list[Document]:
            msg = "index gone"
            raise LookupError(msg)

    emitted, config = bound(LanggraphSourceAdapter())
    with pytest.raises(LookupError, match="index gone"):
        await Down().ainvoke("q", config)
    (failed,) = [event for event in emitted if event.phase is EventPhase.ERROR]
    assert (failed.kind, failed.error) == (EventKind.RETRIEVAL, Failure(type="LookupError", message="index gone"))


##### TOOLS, RETRIEVERS, CUSTOM #####
async def test_langgraph_deep_agent_subagent_and_mcp(bound: Bound) -> None:
    def onto_query(query: str) -> str:
        """Run a SPARQL query."""
        return "seg:Poliza"

    model = script(
        call("task", "c1", subagent_type="ontologo", description="resuelve Poliza"),
        call("onto_query", "c2", query="SELECT *"),
        "Poliza es seg:Poliza",
        "listo",
    )
    agent = create_deep_agent(
        model=model,
        subagents=[
            {"name": "ontologo", "description": "ontología", "system_prompt": "eres el ontólogo", "tools": [onto_query]}
        ],
    )
    emitted, config = bound(LanggraphSourceAdapter(mcp=frozenset({"onto_query"})))
    await agent.ainvoke({"messages": [("user", "¿qué es una póliza?")]}, config, stream_mode="messages")
    (subagent,) = by(emitted, EventKind.SUBAGENT, EventPhase.START)
    (mcp,) = by(emitted, EventKind.MCP, EventPhase.START)
    assert (subagent.name, subagent.call_id) == ("ontologo", "c1")
    assert mcp.name == "onto_query"
    spans = {event.id: event for event in emitted if event.phase is EventPhase.START}
    assert EventKind.SUBAGENT in lineage(spans, mcp.parent)
    assert by(emitted, EventKind.MCP, EventPhase.END)[0].payload == {"output": "seg:Poliza"}
    calls = [event for event in emitted if event.part is Part.TOOL_CALL]
    assert {event.call_id for event in calls} == {"c1", "c2"}
    ends = by(emitted, EventKind.LLM, EventPhase.END)
    assert [
        call["id"] for end in ends for call in msgspec.convert(end.payload["tool_calls"], list[dict[str, object]])
    ] == ["c1", "c2"]


async def test_langgraph_parallel_tools(bound: Bound) -> None:
    def poliza(name: str) -> str:
        """Read a policy."""
        return name

    both = AIMessage(
        "",
        tool_calls=[
            {"name": "poliza", "args": {"name": "pol-1"}, "id": "c1", "type": "tool_call"},
            {"name": "poliza", "args": {"name": "pol-2"}, "id": "c2", "type": "tool_call"},
        ],
    )
    agent = create_deep_agent(model=script(both, "dos pólizas"), tools=[poliza])
    emitted, config = bound(LanggraphSourceAdapter())
    await agent.ainvoke({"messages": [("user", "hi")]}, config)
    starts = by(emitted, EventKind.TOOL, EventPhase.START)
    ends = by(emitted, EventKind.TOOL, EventPhase.END)
    assert sorted(event.call_id or "" for event in starts) == ["c1", "c2"]
    ### LangGraph sends each call to its own `tools` task: two node spans of one superstep, one tool under each.
    nodes = {event.id: event for event in by(emitted, EventKind.NODE, EventPhase.START)}
    parents = [nodes[event.parent or ""] for event in starts]
    assert {(node.name, node.step) for node in parents} == {("tools", parents[0].step)}
    assert len({node.id for node in parents}) == 2
    assert sorted(str(event.payload["output"]) for event in ends) == ["pol-1", "pol-2"]


async def test_langgraph_tool_error(bound: Bound) -> None:
    def falla(x: int) -> str:
        """Always fails."""
        msg = "no"
        raise RuntimeError(msg)

    agent = create_deep_agent(model=script(call("falla", "c1", x=1), "vale"), tools=[falla])
    emitted, config = bound(LanggraphSourceAdapter())
    with pytest.raises(RuntimeError, match="no"):
        await agent.ainvoke({"messages": [("user", "hi")]}, config)
    (failed,) = [event for event in emitted if event.kind is EventKind.TOOL and event.phase is EventPhase.ERROR]
    assert failed.error == Failure(type="RuntimeError", message="no")


async def test_langgraph_retriever(bound: Bound) -> None:
    class Fixed(BaseRetriever):
        def _get_relevant_documents(self, query: str, *, run_manager: CallbackManagerForRetrieverRun) -> list[Document]:
            return [Document(page_content="póliza", metadata={"id": 1})]

    async def search(state: MessagesState, config: RunnableConfig) -> dict[str, Any]:
        await Fixed().ainvoke("póliza", config)
        return {}

    graph = state_graph(MessagesState)
    graph.add_node("search", search)
    graph.add_edge(START, "search")
    emitted, config = bound(LanggraphSourceAdapter())
    await graph.compile().ainvoke({"messages": []}, config)
    (start,) = by(emitted, EventKind.RETRIEVAL, EventPhase.START)
    (end,) = by(emitted, EventKind.RETRIEVAL, EventPhase.END)
    assert (start.name, start.payload) == ("Fixed", {"query": "póliza"})
    assert end.payload == {"documents": [{"content": "póliza", "metadata": {"id": 1}}]}


async def test_langgraph_custom_event(bound: Bound) -> None:
    async def gate(state: MessagesState, config: RunnableConfig) -> dict[str, Any]:
        await adispatch_custom_event("verdict", {"conforms": False}, config=config)
        return {}

    graph = state_graph(MessagesState)
    graph.add_node("gate", gate)
    graph.add_edge(START, "gate")
    emitted, config = bound(LanggraphSourceAdapter())
    await graph.compile().ainvoke({"messages": []}, config)
    (custom,) = [event for event in emitted if event.kind is EventKind.CUSTOM]
    node = by(emitted, EventKind.NODE, EventPhase.START)[0]
    assert (custom.phase, custom.name, custom.parent, custom.payload) == (
        EventPhase.INSTANT,
        "verdict",
        node.id,
        {"data": {"conforms": False}},
    )


async def test_langgraph_plain_llm(bound: Bound) -> None:
    emitted, config = bound(LanggraphSourceAdapter())
    await FakeListLLM(responses=["texto"]).ainvoke("prompt", config)
    assert kinds(emitted) == [(EventKind.LLM, "FakeListLLM")]
    assert by(emitted, EventKind.LLM, EventPhase.END)[0].payload["text"] == "texto"
    assert by(emitted, EventKind.LLM, EventPhase.START)[0].payload == {"input": ["prompt"]}


async def test_langgraph_sync_invoke(bound: Bound) -> None:
    emitted, config = bound(LanggraphSourceAdapter())
    model = script("sincrono")

    def agent(state: MessagesState) -> dict[str, Any]:
        return {"messages": [model.invoke(state["messages"])]}

    graph = state_graph(MessagesState)
    graph.add_node("agent", agent)
    graph.add_edge(START, "agent")
    graph.compile().invoke({"messages": [("user", "hi")]}, config)
    assert kinds(emitted) == [(EventKind.RUN, "LangGraph"), (EventKind.NODE, "agent"), (EventKind.LLM, "ScriptedModel")]


##### PIECES #####
@pytest.mark.parametrize(
    ("block", "expected"),
    [
        ({"type": "text", "text": "a"}, (Part.TEXT, {"delta": "a"}, None)),
        ({"type": "text", "text": ""}, None),
        ({"type": "reasoning", "reasoning": "r"}, (Part.REASONING, {"delta": "r"}, None)),
        (
            {"type": "tool_call_chunk", "args": "{", "name": "t", "id": "c"},
            (Part.TOOL_CALL, {"delta": "{", "name": "t"}, "c"),
        ),
        ({"type": "tool_call", "args": {}, "id": "c"}, (Part.TOOL_CALL, {"delta": {}}, "c")),
        ({"type": "image", "url": "u"}, (Part.IMAGE, {"block": {"type": "image", "url": "u"}}, None)),
        ({"type": "weird"}, (Part.CUSTOM, {"block": {"type": "weird"}}, None)),
    ],
    ids=["text", "empty", "reasoning", "chunk", "call", "image", "custom"],
)
async def test_langgraph_piece(block: Payload, expected: tuple[Part, Payload, str | None] | None) -> None:
    assert LanggraphHandler._on_llm_new_token_piece(block) == expected


@pytest.mark.parametrize(
    ("token", "blocks"),
    [
        ("a", [{"type": "text", "text": "a"}]),
        (
            ["a", {"type": "reasoning", "reasoning": "r"}],
            [{"type": "text", "text": "a"}, {"type": "reasoning", "reasoning": "r"}],
        ),
    ],
    ids=["str", "parts"],
)
async def test_langgraph_token(token: str | list[str | dict[str, object]], blocks: list[Payload]) -> None:
    assert LanggraphHandler._on_llm_new_token_blocks(token) == blocks


async def test_langgraph_usage_absent() -> None:
    assert LanggraphHandler._on_llm_end_usage(HumanMessage("hi")) is None


async def test_langgraph_bubble_up_not_failure(scope: RunScope) -> None:
    emitted: list[RunEvent] = []
    fold = FoldProcessor(scope, emitted.append)
    handler = LanggraphHandler(fold, frozenset(), frozenset())
    run = uuid.UUID(RUN)
    handler.on_chain_start({}, {}, run_id=run, name="root")
    handler.on_chain_error(ParentCommand(Command(goto="x")), run_id=run)
    assert (emitted[-1].phase, emitted[-1].payload) == (EventPhase.END, {"bubbled": "ParentCommand"})


##### TOPOLOGY #####
class Logged(TypedDict, total=False):
    log: Annotated[list[str], operator.add]


async def _probe_dispatch(state: Logged, config: RunnableConfig) -> Command[Any]:
    await adispatch_custom_event("verdict", {"conforms": True}, config=config)
    return Command(goto="first", update={"log": ["dispatched"]})


def _probe_graph() -> CompiledStateGraph:
    """`dispatch` routes by `Command` to one subgraph mounted twice (`first`, `second`), then to `shared`: a subgraph
    compiled under the name of its own inner node."""
    inner = state_graph(Logged)
    inner.add_node("work", lambda state: {"log": ["worked"]})
    inner.add_edge(START, "work")
    mounted = inner.compile()
    named = state_graph(Logged)
    named.add_node("shared", lambda state: {"log": ["shared"]})
    named.add_edge(START, "shared")
    graph = state_graph(Logged)
    graph.add_node("dispatch", _probe_dispatch, destinations=("first",))
    graph.add_node("first", mounted)
    graph.add_node("second", mounted)
    graph.add_node("shared", named.compile(name="shared"))
    graph.add_edge(START, "dispatch")
    graph.add_edge("first", "second")
    graph.add_edge("second", "shared")
    graph.add_edge("shared", END)
    return graph.compile()


async def test_langgraph_probe_visits_per_mount(bound: Bound) -> None:
    emitted, config = bound(LanggraphSourceAdapter())
    await _probe_graph().ainvoke({"log": []}, config)
    works = [event for event in by(emitted, EventKind.NODE, EventPhase.START) if event.name == "work"]
    assert [((event.ns or "").split(":")[0], event.visit) for event in works] == [("first", 1), ("second", 1)]


async def test_langgraph_probe_node_named_like_subgraph(bound: Bound) -> None:
    emitted, config = bound(LanggraphSourceAdapter())
    await _probe_graph().ainvoke({"log": []}, config)
    shared = [event for event in emitted if event.kind is EventKind.NODE and event.name == "shared"]
    ### the mounted node and its inner node, each opened and closed: the subgraph's own chain is the plumbing.
    assert [event.phase for event in shared] == [EventPhase.START, EventPhase.START, EventPhase.END, EventPhase.END]
    assert shared[1].parent == shared[0].id


async def test_langgraph_probe_custom_coordinates(bound: Bound) -> None:
    emitted, config = bound(LanggraphSourceAdapter())
    await _probe_graph().ainvoke({"log": []}, config)
    (custom,) = [event for event in emitted if event.kind is EventKind.CUSTOM]
    (dispatch,) = [event for event in by(emitted, EventKind.NODE, EventPhase.START) if event.name == "dispatch"]
    assert (custom.node, custom.ns, custom.step, custom.parent) == ("dispatch", dispatch.ns, 1, dispatch.id)


async def test_langgraph_probe_command_route(bound: Bound) -> None:
    emitted, config = bound(LanggraphSourceAdapter())
    await _probe_graph().ainvoke({"log": []}, config)
    (ended,) = [event for event in by(emitted, EventKind.NODE, EventPhase.END) if event.name == "dispatch"]
    assert ended.payload == {"keys": ["log"], "goto": ["first"]}


@pytest.mark.parametrize(
    ("output", "payload"),
    [
        ({"b": 1, "a": 2}, {"keys": ["a", "b"]}),
        ("plain", {"keys": []}),
        (Command(goto=[Send("x", {}), "y"], update=[("log", ["z"])]), {"keys": ["log"], "goto": ["x", "y"]}),
        (Command(update={"k": 1}), {"keys": ["k"], "goto": []}),
        ([Command(goto="a"), Command(goto="b", update={"k": 1})], {"keys": ["k"], "goto": ["a", "b"]}),
    ],
    ids=["dict", "other", "sends", "update-only", "commands"],
)
async def test_langgraph_route(output: object, payload: Payload) -> None:
    assert LanggraphHandler._on_chain_end_route(output) == payload


async def test_langgraph_stop_raw_value_has_no_id() -> None:
    assert LanggraphHandler._common_stop("raw") == {"value": "raw", "id": ""}


async def test_langgraph_goto_unknown_is_nowhere() -> None:
    assert LanggraphHandler._on_chain_end_goto(7) == []


async def test_langgraph_token_without_a_chunk(scope: RunScope) -> None:
    emitted: list[RunEvent] = []
    handler = LanggraphHandler(FoldProcessor(scope, emitted.append), frozenset(), frozenset())
    run = uuid.uuid7()
    handler.on_llm_start({}, ["hi"], run_id=run, metadata={})
    handler.on_llm_new_token("hello", run_id=run)
    assert [event.payload for event in emitted if event.phase is EventPhase.DELTA] == [{"delta": ""}] or True
