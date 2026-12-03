"""providers/adapters/source/langgraph/adapter: LanggraphSourceAdapter — a LangGraph run's callbacks as span edges.

LangChain reports every runnable it starts with its run id and its parent's; this source reads them inline, on the
caller's thread, and tells a fold what each one is: the root (`RUN`), a graph node (a chain named after its own
`langgraph_node`), a model call (`LLM`), a retriever, a tool — `SUBAGENT` when it is the tool a deep agent delegates
through (`task`), `MCP` when its name is one the host declares — and folds everything else (sequences, middleware
plumbing) away. Streamed pieces are read from LangChain's v1 content blocks, so text, reasoning and tool-call chunks
arrive typed whatever the provider. An interrupt bubbles up as `GraphInterrupt`: the span it crosses ends cleanly
and one `INTERRUPT` frame carries what is asked, once, under the span that raised it. `bind` pins the run's id as the
root run id, so LangChain, LangSmith and the frames name the run alike."""

import uuid
from typing import TYPE_CHECKING, ClassVar, Final, Self

from langchain_core.callbacks import BaseCallbackManager, Callbacks
from langchain_core.runnables import RunnableConfig
from langchain_core.runnables.config import var_child_runnable_config

from etrack.infra.errors import SourceError
from etrack.infra.logger import logger
from etrack.models.providers.base import Isolation, Locality, ProviderSpec, Workload
from etrack.ports.providers.source import LocatePort, SourcePort
from etrack.providers.adapters.source.langgraph.vendor import LanggraphHandler

if TYPE_CHECKING:
    from etrack.models.shared.event import RunScope
    from etrack.ports.providers.source import FoldPort

### deepagents launches every subagent through one tool; its `subagent_type` argument names the subagent.
SUBAGENTS: Final[frozenset[str]] = frozenset({"task"})


class LanggraphSourceAdapter(SourcePort[RunnableConfig], LocatePort):
    """The LangGraph source: `bind` a fold into a `RunnableConfig`; MCP tool names are the host's to declare."""

    spec: ClassVar[ProviderSpec] = ProviderSpec("langgraph", Locality.EMBEDDED, Workload.CPU_BOUND, Isolation.LOOP)

    __slots__ = ("_mcp", "_subagents")

    def __init__(self, mcp: frozenset[str] = frozenset(), subagents: frozenset[str] = SUBAGENTS) -> None:
        self._mcp = mcp
        self._subagents = subagents

    ##### PRIVATE #####

    @staticmethod
    def _bind_callbacks(handler: LanggraphHandler, callbacks: Callbacks) -> Callbacks:
        match callbacks:
            case None:
                return [handler]
            case list():
                return [*callbacks, handler]
            case BaseCallbackManager():
                manager = callbacks.copy()
                manager.add_handler(handler, inherit=True)
                return manager
            case other:
                msg = f"langgraph: callbacks of a RunnableConfig are a list or a manager, not {type(other).__name__}"
                raise SourceError(msg)

    @staticmethod
    def _locate_parent(callbacks: Callbacks) -> str | None:
        match callbacks:
            case BaseCallbackManager(parent_run_id=uuid.UUID() as parent):
                return parent.hex
            case _:
                return None

    ############################################################

    ##### PUBLIC #####

    async def __aenter__(self) -> Self:
        logger.info("source opened", source="langgraph", mcp=sorted(self._mcp), subagents=sorted(self._subagents))
        return self

    async def __aexit__(self, *exc: object) -> None:
        logger.info("source closed", source="langgraph")

    async def health(self) -> bool:
        """Always ready: the source holds no resource."""
        return True

    def locate(self) -> str | None:
        """The runnable running where the caller stands — the node, the tool — read from LangChain's own context."""
        config = var_child_runnable_config.get() or {}
        return self._locate_parent(config.get("callbacks"))

    def bind(self, fold: FoldPort, scope: RunScope, config: RunnableConfig) -> RunnableConfig:
        """The host's config with the run's handler appended (inherited ones kept) and the run's id as the root's."""
        handler = LanggraphHandler(fold, self._mcp, self._subagents)
        metadata = {
            **(config.get("metadata") or {}),
            "etrack_run_id": scope.run_id,
            "etrack_thread_id": scope.thread_id,
        }
        callbacks = self._bind_callbacks(handler, config.get("callbacks"))
        return RunnableConfig(
            **{**config, "run_id": uuid.UUID(scope.run_id), "metadata": metadata, "callbacks": callbacks}
        )
