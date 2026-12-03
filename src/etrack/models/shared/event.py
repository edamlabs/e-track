"""models/shared/event: RunEvent — the one record every source writes and every client reads, and the views that narrow it.

A run is a tree of spans. A frame names its span (`id`) and its visible `parent`, so any client rebuilds the tree
without knowing the framework that produced it; `seq` orders the frames of one run. The two axes say what happened:
`kind` is what the span is (aligned with OpenTelemetry's GenAI operations and AG-UI's agent concepts), `phase` where
it is in its life; `part` says what a streamed piece carries (text, reasoning, a tool call's arguments, media).

The field names are the reserved keys of the log channel. The record grows two ways and never breaks: optional typed
sections (`model`, `usage`, `error`) and the open `attributes` bag, namespaced by its consumer (`agui.*`, `app.*`); a
project that needs more subclasses `RunEvent` and hands the subclass to the channel. A client never reads the record
whole: it declares an `EventView` with the fields it needs and `project` narrows any event onto it.

Serves 5 entities: api, logic, processors, providers/adapters, providers/drivers.
"""

from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from enum import StrEnum, auto
from typing import Final, Self

import msgspec

from etrack.models.shared.payload import Payload

### 2: an absent text is `null`, no longer `""`; a v1 frame, which carries `""`, still reads and means the same.
VERSION: Final[int] = 2

### the project's mask over what a frame carried: a payload in, the payload a sink may see out.
type Redact = Callable[[Payload], Payload]


##### AXES #####
class EventKind(StrEnum):
    """What a span is. `CUSTOM` is the fallback for whatever a source or a project names that no other kind covers."""

    RUN = auto()
    AGENT = auto()
    SUBAGENT = auto()
    NODE = auto()
    LLM = auto()
    EMBEDDING = auto()
    RETRIEVAL = auto()
    TOOL = auto()
    MCP = auto()
    INTERRUPT = auto()
    STATE = auto()
    EVALUATION = auto()
    CUSTOM = auto()


class EventPhase(StrEnum):
    """Where a span is in its life; `INSTANT` is a span that is born and closed at once (an interrupt, a state, a score)."""

    START = auto()
    DELTA = auto()
    END = auto()
    ERROR = auto()
    INSTANT = auto()


class Part(StrEnum):
    """What a streamed piece carries — LangChain's v1 content blocks, AG-UI's message kinds; `CUSTOM` for the rest."""

    TEXT = auto()
    REASONING = auto()
    TOOL_CALL = auto()
    IMAGE = auto()
    AUDIO = auto()
    VIDEO = auto()
    FILE = auto()
    CUSTOM = auto()


class Outcome(StrEnum):
    """How a run ended: it ran to its end, it stopped to ask (an interrupt, resumed by a later run), or it failed."""

    COMPLETED = auto()
    INTERRUPTED = auto()
    FAILED = auto()


##### SECTIONS #####
class Usage(msgspec.Struct, frozen=True, kw_only=True):
    """Tokens a model call spent, by kind, and its cost when known; on a NODE's or a RUN's END, the total of every model
    call that ran under it."""

    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0
    reasoning_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    cost_usd: float | None = None

    def __add__(self, other: Usage) -> Usage:
        """Two spends as one: every count summed, the cost summed over what is known — unknown when neither is."""
        costs = [cost for cost in (self.cost_usd, other.cost_usd) if cost is not None]
        return Usage(
            input_tokens=self.input_tokens + other.input_tokens,
            output_tokens=self.output_tokens + other.output_tokens,
            total_tokens=self.total_tokens + other.total_tokens,
            reasoning_tokens=self.reasoning_tokens + other.reasoning_tokens,
            cache_read_tokens=self.cache_read_tokens + other.cache_read_tokens,
            cache_write_tokens=self.cache_write_tokens + other.cache_write_tokens,
            cost_usd=sum(costs) if costs else None,
        )


class ModelRef(msgspec.Struct, frozen=True, kw_only=True):
    """Which model served a call: the provider, the model's name, and the request parameters worth keeping."""

    provider: str | None = None
    name: str | None = None
    params: Payload = msgspec.field(default_factory=dict)


### the project's prices: what a model call cost in US dollars, or `None` when the model is not priced. The library
### ships no prices — they age faster than releases.
type Pricer = Callable[[ModelRef, Usage], float | None]


class Failure(msgspec.Struct, frozen=True, kw_only=True):
    """Why a span failed: the exception's type and its message."""

    type: str
    message: str | None = None


class RunScope(msgspec.Struct, frozen=True, kw_only=True):
    """One run before its first frame: its id (32 hex, the trace id too) and the conversation it belongs to."""

    run_id: str
    thread_id: str | None = None


##### VIEWS #####
class EventView(msgspec.Struct, frozen=True, kw_only=True):
    """The base of every view a client declares: a subset of the record's fields, same names, same types."""

    ##### PUBLIC #####

    @classmethod
    def names(cls) -> frozenset[str]:
        """The names of the fields this view declares."""
        return frozenset(field.name for field in msgspec.structs.fields(cls))

    @classmethod
    def build(cls, fields: Mapping[str, object]) -> Self:
        """A view validated from plain fields; a `ValueError` says which one is wrong."""
        return msgspec.convert(fields, cls)

    @classmethod
    def project(cls, event: EventView) -> Self:
        """Any event narrowed onto this view — fields this view does not declare are left behind."""
        return msgspec.convert(event, cls, from_attributes=True)

    def asdict(self) -> Payload:
        """The view's fields by name."""
        return msgspec.structs.asdict(self)


##### RECORD #####
class RunEvent(EventView, frozen=True, kw_only=True):
    """One frame of a run: who, where in the tree, what and when, and what it carried.

    `node`, `ns` and `step` are the graph coordinates when the source has a graph (the node a span runs under, its
    subgraph path, the superstep); `visit` counts how many times the run has entered that node. `message_id` and
    `call_id` tie a frame to the chat message or the tool call a client renders. `latency_ms` is set on END and ERROR.

    The run's root closes with what the run declared — `input`, what entered, and `output`, what it published, each set
    by the code that said it (`run.declare`), never inferred — and its `outcome`; no declaration, no field."""

    v: int = VERSION
    run_id: str
    thread_id: str | None = None
    seq: int
    id: str
    parent: str | None = None
    kind: EventKind
    phase: EventPhase
    name: str | None = None
    node: str | None = None
    ns: str | None = None
    step: int | None = None
    visit: int | None = None
    part: Part | None = None
    message_id: str | None = None
    call_id: str | None = None
    at: datetime = msgspec.field(default_factory=lambda: datetime.now(UTC))
    latency_ms: float | None = None
    model: ModelRef | None = None
    usage: Usage | None = None
    error: Failure | None = None
    input: str | None = None
    output: str | None = None
    outcome: Outcome | None = None
    payload: Payload = msgspec.field(default_factory=dict)
    attributes: Payload = msgspec.field(default_factory=dict)

    ##### PRIVATE #####

    @staticmethod
    def _masked_word(said: Payload, key: str) -> str | None:
        """A declared word as the mask left it: its text, or none when the mask dropped it."""
        return word if isinstance(word := said.get(key), str) else None

    ############################################################

    ##### PUBLIC #####

    @property
    def trace_id(self) -> str:
        """The W3C trace id of the run: the run id itself, so every tracer names the run the same way."""
        return self.run_id

    @property
    def dedupe_key(self) -> str:
        """What makes a frame unique across redeliveries: its run, its span and the edge of the span it marks."""
        return f"{self.run_id}:{self.id}:{self.phase}:{self.seq}"

    def extended(self, extras: Mapping[str, object]) -> Self:
        """The frame with `extras` among its attributes: its own win over an extra of the same name."""
        return msgspec.structs.replace(self, attributes={**extras, **self.attributes})

    def masked(self, redact: Redact) -> Self:
        """The frame as a mask lets it through: its payload, and the run's declared words, each passed through `redact`;
        a declared word the mask drops is gone."""
        declared = {key: text for key, text in (("input", self.input), ("output", self.output)) if text is not None}
        said = redact(declared) if declared else {}
        return msgspec.structs.replace(
            self,
            payload=redact(self.payload),
            input=self._masked_word(said, "input"),
            output=self._masked_word(said, "output"),
        )


class LogView(EventView, frozen=True, kw_only=True):
    """What a log line keeps of a frame: the coordinates and the measures, never the payload."""

    run_id: str
    thread_id: str | None = None
    seq: int
    id: str
    parent: str | None = None
    kind: EventKind
    phase: EventPhase
    name: str | None = None
    node: str | None = None
    step: int | None = None
    part: Part | None = None
    latency_ms: float | None = None
    usage: Usage | None = None
    error: Failure | None = None


class RunView(EventView, frozen=True, kw_only=True):
    """A run as its root closes it: whose, when, how long, what it took in and published, how it ended, what it carries.

    What a run-level consumer reads — one item per run, written when `ended` — with the host's attributes lifted onto
    the root (`app.*`) and the ones annotated on the way."""

    run_id: str
    thread_id: str | None = None
    parent: str | None = None
    kind: EventKind
    phase: EventPhase
    at: datetime
    latency_ms: float | None = None
    usage: Usage | None = None
    error: Failure | None = None
    input: str | None = None
    output: str | None = None
    outcome: Outcome | None = None
    attributes: Payload = msgspec.field(default_factory=dict)

    @property
    def ended(self) -> bool:
        """Whether this frame closes the run: its root's END or ERROR."""
        return self.kind is EventKind.RUN and not self.parent and self.phase in {EventPhase.END, EventPhase.ERROR}
