# API at a glance

Every public piece, by what it is for, with the line that imports it. Signatures and docstrings in full: the
generated reference under **Reference** in the navigation.

## Track

| | Import | |
|---|---|---|
| `Tracker` | `from etrack.logic.tracker.tracker import Tracker` | opens runs: `tracker.track(thread, config, run_id=None)` → [Track a run](../basics/tracking.md) |
| `EventChannel` | `from etrack.logic.channel.channel import EventChannel` | validates, publishes and logs every frame; `emit(event)`, `log.info("run.event", …)` |
| `FoldProcessor` | reached as `run.fold` | spans and facts of your own code: `span(...)`, `instant(...)` → [Own spans](../advanced/spans.md) |
| `run` | `from etrack.logic.run.handle import run` | the run in progress, from code it calls: `span(...)`, `declare(input, output)`, `annotate(**attributes)`, `fact(value)` → [The run from inside](../advanced/runs.md) |
| `LanggraphSourceAdapter` | `from etrack.providers.adapters.source.langgraph.adapter import LanggraphSourceAdapter` | reads LangGraph runs → [LangGraph](../integrations/langgraph.md) |

## Carry and deliver

| | Import | |
|---|---|---|
| `AnyioAdapter` | `from etrack.providers.adapters.bus.anyio.adapter import AnyioAdapter` | the bus: `subscribe(sink, select=None, *, redact=None, delivery=…)`, `dropped`, `failed` → [Send events](../basics/events.md) |
| `LiveAdapter` | `from etrack.providers.adapters.sink.live.adapter import LiveAdapter` | the live buffer: `watch(thread, after)`, `threads()`, `offset(thread)` |
| `OtlpDriver` | `from etrack.providers.drivers.sink.otlp.driver import OtlpDriver` | OpenTelemetry spans and logs: `flush()`, `processor()` → [OpenTelemetry](../integrations/opentelemetry.md) |
| `HttpDriver` | `from etrack.providers.drivers.sink.http.driver import HttpDriver` | any HTTP endpoint, batched and retried, guaranteed with an outbox; the base of a custom driver: `flush()`, `report()`, `sent`, `failed`, `missing` → [Custom drivers](../advanced/drivers.md) |
| `SqliteAdapter` | `from etrack.providers.adapters.outbox.sqlite.adapter import SqliteAdapter` | the outbox in a SQLite file: `of(key)`, `requeue(key)`, `report()` → [Guaranteed delivery](../advanced/drivers.md#guaranteed-delivery) |
| `PrometheusAdapter` | `from etrack.providers.adapters.sink.prometheus.adapter import PrometheusAdapter` | run metrics: `app` to scrape, `registry` → [Prometheus and Grafana](../integrations/prometheus.md) |
| `AuthSigner` | `from etrack.providers.drivers.sink.auth import AuthSigner` | one `Auth` signed onto requests: `ready()`, `headers()`, `session()` → [Authentication](../advanced/auth.md) |

## Watch

| | Import | |
|---|---|---|
| `Viewer` | `from etrack.logic.viewer.viewer import Viewer` | the live canvas: `Viewer(watch, topology, labels={})`, `.app`, `.topology` → [Watch it live](../basics/viewer.md) |
| `GranianAdapter` | `from etrack.providers.adapters.server.granian import GranianAdapter` | serves an ASGI app in your loop: `.url` → [Web apps](../integrations/web.md) |
| `LanggraphTopologyAdapter` | `from etrack.providers.adapters.topology.langgraph.adapter import LanggraphTopologyAdapter` | `read(graph or Graph.to_json())` → `Topology` → [Graphs & labels](../advanced/graphs.md) |
| `LayoutProcessor` | `from etrack.processors.layout.processor import LayoutProcessor` | `place(topology)`: rank, lane, loops |

## The record and its values

| | Import | |
|---|---|---|
| `RunEvent` | `from etrack.models.shared.event import RunEvent` | one frame of a run → [The record](../advanced/record.md) |
| `EventKind`, `EventPhase`, `Part` | `from etrack.models.shared.event import EventKind, EventPhase, Part` | what a span is, where it is in its life, what a delta carries |
| `Usage`, `ModelRef`, `Failure`, `RunScope` | `from etrack.models.shared.event import Usage, ModelRef, Failure, RunScope` | typed sections of a frame; a run's ids |
| `Outcome`, `Redact`, `Pricer` | `from etrack.models.shared.event import Outcome, Redact, Pricer` | how a run ended; a mask; your prices |
| `EventView`, `LogView`, `RunView` | `from etrack.models.shared.event import EventView, LogView, RunView` | narrow a frame to the fields a client reads; a run as its root closes it |
| `Fact` | `from etrack.models.shared.fact import Fact` | the base of a typed business event → [The run from inside](../advanced/runs.md) |
| `Refusal` | `from etrack.models.providers.sink import Refusal` | why an endpoint did not take an item |
| `Entry`, `EntryState` | `from etrack.models.providers.outbox import Entry, EntryState` | an item in an outbox and where it stands |
| `Delivery`, `DeliveryReport` | `from etrack.models.providers.bus import Delivery` · `from etrack.providers.drivers.sink.http.driver import DeliveryReport` | what a subscription is promised; where a driver's items stand |
| `Edge` | `from etrack.models.providers.source import Edge` | a span as you report it to `run.fold.instant` |
| `Topology`, `TopologyNode`, `TopologyEdge` | `from etrack.models.providers.topology import Topology, TopologyNode, TopologyEdge` | a declared graph |
| `LiveFrame`, `LiveSummary` | `from etrack.models.providers.sink import LiveFrame, LiveSummary` | a watched frame with its offset; a kept thread |

## Contracts — to write your own

| | Import | Meet it to write |
|---|---|---|
| `SinkPort` | `from etrack.ports.providers.sink import SinkPort` | a sink → [Custom sinks](../advanced/sinks.md) |
| `WatchPort` | `from etrack.ports.providers.sink import WatchPort` | a live store the viewer can read |
| `SourcePort`, `FoldPort`, `LocatePort` | `from etrack.ports.providers.source import SourcePort, FoldPort, LocatePort` | a source for another framework; one that tells where the caller stands |
| `OutboxPort` | `from etrack.ports.providers.outbox import OutboxPort` | a store for guaranteed delivery (a job table of your own) |
| `SignerPort` | `from etrack.ports.providers.sink import SignerPort` | an identity that signs a driver's requests |
| `TopologyPort` | `from etrack.ports.providers.topology import TopologyPort` | a graph reader for another framework |
| `ServerPort` | `from etrack.ports.providers.server import ServerPort` | another embedded server |
| `ProviderPort` | `from etrack.ports.providers.base import ProviderPort` | the lifecycle every provider shares: `async with`, `health()`, `spec` |
| `ProviderSpec` | `from etrack.models.providers.base import ProviderSpec` | what a provider declares of itself: where it works, what it consumes, how it isolates |

## Settings and errors

| | Import |
|---|---|
| `OtlpTarget`, `Encoding` | `from etrack.infra.config.providers import OtlpTarget, Encoding` |
| `OtlpConfig`, `HttpConfig`, `AnyioConfig`, `LiveConfig`, `GranianConfig`, `PrometheusConfig` | `from etrack.infra.config.providers import …` — each provider's keyword arguments |
| `BearerAuth` and the other auths | `from etrack.infra.config.auth import NoAuth, HeadersAuth, BearerAuth, BasicAuth, GoogleAuth` |
| `CoreError` and its family | `from etrack.infra.errors import CoreError, ChannelError, FactError, BusError, SinkError, SourceError, ServerError, LayoutError` |

Every variable each setting reads → [Settings](../advanced/settings.md).
