"""providers/adapters/source/langgraph/vendor: LangChain's callback handler, corrected to report each runnable as an edge."""

import itertools
import uuid
from types import MappingProxyType
from typing import TYPE_CHECKING, Final, Unpack, override

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk
from langgraph.errors import GraphBubbleUp, GraphInterrupt
from langgraph.types import Command, Interrupt, Send

from etrack.models.providers.source import Edge
from etrack.models.shared.event import EventKind, Failure, ModelRef, Part, Usage

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from uuid import UUID

    from langchain_core.documents import Document
    from langchain_core.outputs import Generation, GenerationChunk, LLMResult

    from etrack.models.shared.payload import Payload
    from etrack.ports.providers.source import FoldPort
    from etrack.providers.adapters.source.langgraph.models import EdgeFields


PARTS: Final[Mapping[str, Part]] = MappingProxyType(
    {
        "text": Part.TEXT,
        "reasoning": Part.REASONING,
        "tool_call_chunk": Part.TOOL_CALL,
        "tool_call": Part.TOOL_CALL,
        "image": Part.IMAGE,
        "audio": Part.AUDIO,
        "video": Part.VIDEO,
        "file": Part.FILE,
    }
)


### the field each block type keeps its streamed piece in; text and reasoning pieces that are empty carry nothing.
PIECES: Final[Mapping[str, str]] = MappingProxyType(
    {"text": "text", "reasoning": "reasoning", "tool_call_chunk": "args", "tool_call": "args"}
)


WORDS: Final[frozenset[str]] = frozenset({"text", "reasoning"})


### the host's namespace in a run's metadata: lifted onto the root span, so every backend sees the run's own facts.
LIFTED: Final[str] = "app."


PARAMS: Final[tuple[str, ...]] = ("ls_temperature", "ls_max_tokens", "ls_model_type")


class LanggraphHandler(BaseCallbackHandler):
    """One run's callbacks, inline: each runnable classified and reported to the fold the moment LangChain announces it."""

    run_inline = True

    def __init__(self, fold: FoldPort, mcp: frozenset[str], subagents: frozenset[str]) -> None:
        super().__init__()
        self._fold = fold
        self._mcp = mcp
        self._subagents = subagents
        self._interrupted: set[int] = set()
        ### the tasks a node span already stands for: a compiled subgraph mounted as a node runs in its node's task.
        self._tasks: set[str] = set()

    ##### PRIVATE #####

    @staticmethod
    def _common_hex(run: UUID) -> str:
        """A LangChain run id as the 32-hex id every frame uses."""
        return run.hex

    @staticmethod
    def _common_parent(parent: UUID | None) -> str | None:
        """A LangChain parent run id as a frame's parent; a root run has none."""
        return parent.hex if parent else None

    @staticmethod
    def _common_name(serialized: Mapping[str, object] | None, kwargs: Mapping[str, object], fallback: str) -> str:
        """A runnable's name: the one LangChain passes, the serialized one, the last segment of its class path."""
        known = serialized or {}
        path = known.get("id")
        return str(
            kwargs.get("name") or known.get("name") or (path[-1] if isinstance(path, list) and path else fallback)
        )

    @staticmethod
    def _common_meta(metadata: Mapping[str, object] | None) -> tuple[str | None, str | None, int | None]:
        meta = metadata or {}
        step, node, ns = meta.get("langgraph_step"), meta.get("langgraph_node"), meta.get("checkpoint_ns")
        return (str(node) if node else None, str(ns) if ns else None, step if isinstance(step, int) else None)

    @staticmethod
    def _common_lift(metadata: Mapping[str, object] | None) -> Payload:
        """The run's own facts the host put in its metadata under `app.` (versions, tenant…): the root span carries them."""
        return {key: value for key, value in (metadata or {}).items() if key.startswith(LIFTED)}

    def _common_open(
        self,
        run: UUID,
        parent: UUID | None,
        kind: EventKind | None,
        name: str | None,
        metadata: Mapping[str, object] | None,
        **fields: Unpack[EdgeFields],
    ) -> None:
        node, ns, step = self._common_meta(metadata)
        self._fold.open(
            Edge(
                id=self._common_hex(run),
                parent=self._common_parent(parent),
                kind=kind,
                name=name,
                node=node,
                ns=ns,
                step=step,
                **fields,
            )
        )

    def _common_failure(self, run: UUID, error: BaseException) -> None:
        span = self._common_hex(run)
        match error:
            case GraphInterrupt():
                self._fold.close(span, {"interrupted": True})
                self._common_interrupt(span, error)
            case GraphBubbleUp():
                self._fold.close(span, {"bubbled": type(error).__name__})
            case _:
                self._fold.close(span, {}, error=Failure(type=type(error).__name__, message=str(error)))

    @staticmethod
    def _common_stop(stop: object) -> Payload:
        """What an interrupt asks, and under which id: a raw value stands for itself, with no id."""
        match stop:
            case Interrupt(value=value, id=ident):
                return {"value": value, "id": str(ident)}
            case _:
                return {"value": stop, "id": ""}

    def _common_interrupt(self, span: str, error: GraphInterrupt) -> None:
        ### every ancestor sees the same exception: the first close is the innermost span, the one frame is emitted there.
        match id(error) in self._interrupted:
            case True:
                pass
            case _:
                self._interrupted.add(id(error))
                stops = error.args[0] if error.args else ()
                asked = [self._common_stop(stop) for stop in stops]
                edge = Edge(
                    id=f"{span}:interrupt",
                    parent=span,
                    kind=EventKind.INTERRUPT,
                    name="interrupt",
                    payload={"value": [stop["value"] for stop in asked]},
                    attributes={"etrack.interrupt.ids": [stop["id"] for stop in asked]},
                )
                self._fold.instant(edge)

    @staticmethod
    def _on_chain_end_goto(goto: object) -> list[str]:
        match goto:
            case Send() as send:
                return [send.node]
            case str() as node:
                return [node]
            case [*targets]:
                return [node for target in targets for node in LanggraphHandler._on_chain_end_goto(target)]
            case _:
                return []

    @staticmethod
    def _on_chain_end_route(outputs: object) -> Payload:
        """What a chain left: the keys it wrote, and where it sent the run when it returned `Command`s."""
        match outputs:
            case dict():
                return {"keys": sorted(outputs)}
            case Command() as command:
                return LanggraphHandler._on_chain_end_route([command])
            case [Command(), *_] as raw:
                commands = [command for command in raw if isinstance(command, Command)]
                updates = [command.update for command in commands]
                keys = {key for update in updates for key in (dict(update) if update else {})}
                goto = [node for command in commands for node in LanggraphHandler._on_chain_end_goto(command.goto)]
                return {"keys": sorted(keys), "goto": goto}
            case _:
                return {"keys": []}

    @staticmethod
    def _common_blocks(message: BaseMessage) -> list[Payload]:
        return list(message.content_blocks)

    @staticmethod
    def _on_llm_end_join(blocks: Sequence[Mapping[str, object]], kind: str) -> str:
        return "".join(str(block.get(kind, "")) for block in blocks if block.get("type") == kind)

    @staticmethod
    def _on_llm_end_usage(message: BaseMessage | None) -> Usage | None:
        match message:
            case AIMessage(usage_metadata=usage) if usage is not None:
                inputs, outputs = usage.get("input_token_details", {}), usage.get("output_token_details", {})
                return Usage(
                    input_tokens=usage.get("input_tokens", 0),
                    output_tokens=usage.get("output_tokens", 0),
                    total_tokens=usage.get("total_tokens", 0),
                    reasoning_tokens=outputs.get("reasoning", 0),
                    cache_read_tokens=inputs.get("cache_read", 0),
                    cache_write_tokens=inputs.get("cache_creation", 0),
                )
            case _:
                return None

    @staticmethod
    def _common_model(metadata: Mapping[str, object] | None, fallback: str) -> ModelRef:
        meta = metadata or {}
        params = {key.removeprefix("ls_"): meta[key] for key in PARAMS if key in meta}
        return ModelRef(
            provider=str(provider) if (provider := meta.get("ls_provider")) else None,
            name=str(meta.get("ls_model_name") or fallback),
            params=params,
        )

    @staticmethod
    def _on_llm_new_token_blocks(token: str | list[str | dict[str, object]]) -> list[Payload]:
        """A bare token as content blocks: a string is text, a list is its parts — strings as text, dicts as blocks."""
        parts = [token] if isinstance(token, str) else token
        return [{"type": "text", "text": part} if isinstance(part, str) else part for part in parts]

    @staticmethod
    def _on_llm_new_token_piece(block: Mapping[str, object]) -> tuple[Part, Payload, str | None] | None:
        """A content block as a typed piece: text, reasoning and tool calls by their delta, media whole; empty words: none."""
        kind = str(block.get("type", ""))
        part = PARTS.get(kind, Part.CUSTOM)
        field = PIECES.get(kind)
        match (field, kind in WORDS):
            case (None, _):
                return part, {"block": block}, None
            case (_, True) if not block.get(field):
                return None
            case _:
                named = {"name": block["name"]} if block.get("name") else {}
                return (
                    part,
                    {"delta": block.get(field, ""), **named},
                    str(ident) if (ident := block.get("id")) else None,
                )

    @staticmethod
    def _on_llm_end_message(generation: Generation | None) -> BaseMessage | None:
        match generation:
            case ChatGeneration(message=message):
                return message
            case _:
                return None

    @staticmethod
    def _on_llm_end_calls(message: BaseMessage | None) -> list[Payload]:
        match message:
            case AIMessage(tool_calls=calls):
                return [
                    {"id": call.get("id", ""), "name": call.get("name", ""), "args": call.get("args", {})}
                    for call in calls
                ]
            case _:
                return []

    def _common_llm(
        self, run: UUID, parent: UUID | None, metadata: Mapping[str, object] | None, name: str, inputs: object
    ) -> None:
        model = self._common_model(metadata, name)
        self._common_open(run, parent, EventKind.LLM, model.name, metadata, model=model, payload={"input": inputs})

    ############################################################

    ##### PUBLIC #####

    ##### CHAINS #####

    @override
    def on_chain_start(
        self,
        serialized: Mapping[str, object] | None,
        inputs: object,
        *,
        run_id: UUID,
        parent_run_id: UUID | None = None,
        metadata: Mapping[str, object] | None = None,
        **kwargs: object,
    ) -> None:
        name = str(kwargs.get("name") or (serialized or {}).get("name", ""))
        meta = metadata or {}
        ### a compiled subgraph mounted as a node opens a second chain in the node's own task, often named like it: the
        ### first chain of a task named as its node is the node; any other is plumbing — one span, not two.
        task = str(meta.get("langgraph_checkpoint_ns") or run_id.hex)
        is_node = meta.get("langgraph_node") == name and task not in self._tasks
        _ = is_node and self._tasks.add(task)
        match (parent_run_id, is_node):
            case (None, _):
                attributes = self._common_lift(metadata)
                self._common_open(
                    run_id, None, EventKind.RUN, name, metadata, payload={"input": inputs}, attributes=attributes
                )
            case (_, True):
                self._common_open(run_id, parent_run_id, EventKind.NODE, name, metadata)
            case _:
                self._common_open(run_id, parent_run_id, None, name, metadata)

    @override
    def on_chain_end(self, outputs: object, *, run_id: UUID, **kwargs: object) -> None:
        self._fold.close(self._common_hex(run_id), self._on_chain_end_route(outputs))

    @override
    def on_chain_error(self, error: BaseException, *, run_id: UUID, **kwargs: object) -> None:
        self._common_failure(run_id, error)

    ##### MODELS #####

    @override
    def on_chat_model_start(
        self,
        serialized: Mapping[str, object] | None,
        messages: list[list[BaseMessage]],
        *,
        run_id: UUID,
        parent_run_id: UUID | None = None,
        metadata: Mapping[str, object] | None = None,
        **kwargs: object,
    ) -> None:
        inputs = [{"role": message.type, "content": message.content} for batch in messages for message in batch]
        self._common_llm(run_id, parent_run_id, metadata, self._common_name(serialized, kwargs, "model"), inputs)

    @override
    def on_llm_start(
        self,
        serialized: Mapping[str, object] | None,
        prompts: list[str],
        *,
        run_id: UUID,
        parent_run_id: UUID | None = None,
        metadata: Mapping[str, object] | None = None,
        **kwargs: object,
    ) -> None:
        self._common_llm(run_id, parent_run_id, metadata, self._common_name(serialized, kwargs, "llm"), list(prompts))

    @override
    def on_llm_new_token(
        self,
        token: str | list[str | dict[str, object]],
        *,
        chunk: GenerationChunk | ChatGenerationChunk | None = None,
        run_id: UUID,
        parent_run_id: UUID | None = None,
        tags: list[str] | None = None,
        **kwargs: object,
    ) -> None:
        match chunk:
            case ChatGenerationChunk(message=message):
                blocks = self._common_blocks(message)
            case _:
                blocks = self._on_llm_new_token_blocks(token)
        pieces = [piece for block in blocks if (piece := self._on_llm_new_token_piece(block))]
        _ = [self._fold.delta(self._common_hex(run_id), part, payload, call_id=call) for part, payload, call in pieces]

    @override
    def on_llm_end(self, response: LLMResult, *, run_id: UUID, **kwargs: object) -> None:
        generation = next(itertools.chain.from_iterable(response.generations), None)
        message = self._on_llm_end_message(generation)
        blocks = self._common_blocks(message) if message is not None else []
        text = self._on_llm_end_join(blocks, "text") or str((generation.text if generation else "") or "")
        payload = {
            "text": text,
            "reasoning": self._on_llm_end_join(blocks, "reasoning"),
            "tool_calls": self._on_llm_end_calls(message),
        }
        self._fold.close(self._common_hex(run_id), payload, usage=self._on_llm_end_usage(message))

    @override
    def on_llm_error(self, error: BaseException, *, run_id: UUID, **kwargs: object) -> None:
        self._common_failure(run_id, error)

    ##### TOOLS #####

    @override
    def on_tool_start(
        self,
        serialized: Mapping[str, object] | None,
        input_str: str,
        *,
        run_id: UUID,
        parent_run_id: UUID | None = None,
        metadata: Mapping[str, object] | None = None,
        inputs: Mapping[str, object] | None = None,
        **kwargs: object,
    ) -> None:
        tool = str(kwargs.get("name") or (serialized or {}).get("name") or "tool")
        args = inputs if inputs is not None else input_str
        call = str(kwargs.get("tool_call_id") or (metadata or {}).get("tool_call_id") or "") or None
        match (tool in self._subagents, tool in self._mcp):
            case (True, _):
                name = str((inputs or {}).get("subagent_type") or tool)
                self._common_open(
                    run_id, parent_run_id, EventKind.SUBAGENT, name, metadata, call_id=call, payload={"input": args}
                )
            case (_, True):
                self._common_open(
                    run_id, parent_run_id, EventKind.MCP, tool, metadata, call_id=call, payload={"input": args}
                )
            case _:
                self._common_open(
                    run_id, parent_run_id, EventKind.TOOL, tool, metadata, call_id=call, payload={"input": args}
                )

    @override
    def on_tool_end(self, output: object, *, run_id: UUID, **kwargs: object) -> None:
        match output:
            case BaseMessage(content=content):
                self._fold.close(self._common_hex(run_id), {"output": content})
            case _:
                self._fold.close(self._common_hex(run_id), {"output": output})

    @override
    def on_tool_error(self, error: BaseException, *, run_id: UUID, **kwargs: object) -> None:
        self._common_failure(run_id, error)

    ##### RETRIEVERS #####

    @override
    def on_retriever_start(
        self,
        serialized: Mapping[str, object] | None,
        query: str,
        *,
        run_id: UUID,
        parent_run_id: UUID | None = None,
        metadata: Mapping[str, object] | None = None,
        **kwargs: object,
    ) -> None:
        name = str(kwargs.get("name") or (serialized or {}).get("name") or "retriever")
        self._common_open(run_id, parent_run_id, EventKind.RETRIEVAL, name, metadata, payload={"query": query})

    @override
    def on_retriever_end(self, documents: Sequence[Document], *, run_id: UUID, **kwargs: object) -> None:
        found = [{"content": doc.page_content, "metadata": doc.metadata} for doc in documents]
        self._fold.close(self._common_hex(run_id), {"documents": found})

    @override
    def on_retriever_error(self, error: BaseException, *, run_id: UUID, **kwargs: object) -> None:
        self._common_failure(run_id, error)

    ##### CUSTOM #####

    @override
    def on_custom_event(self, name: str, data: object, *, run_id: UUID, **kwargs: object) -> None:
        """`dispatch_custom_event` from a node or a tool: one CUSTOM frame under the span that dispatched it."""
        span = self._common_hex(run_id)
        edge = Edge(
            id=f"{span}:{name}:{uuid.uuid7().hex}",
            parent=span,
            kind=EventKind.CUSTOM,
            name=name,
            payload={"data": data},
        )
        self._fold.instant(edge)
