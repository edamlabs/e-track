# Upgrading

0.7 and 0.6 are pre-1.0 minors: each breaks, each break small and named here.

## To 0.7

0.7 puts the tree under e-law: the brand modules became packages, the ports and their values left `ports/` for
`ports/providers/` and `models/`, and an absent text is `null`. Every move is a new import path; nothing else about a
name changed. Run `ruff` with the import fixer after replacing the paths, the order of the names moves too.

### Imports

| 0.6 | 0.7 |
|---|---|
| `etrack.models.event` | `etrack.models.shared.event` |
| `etrack.models.fact` | `etrack.models.shared.fact` |
| `etrack.models.processors.FoldFrame` | `etrack.processors.fold.models` |
| `etrack.models.providers.EdgeFields` | `etrack.providers.adapters.source.langgraph.models` |
| `etrack.ports.provider.ProviderPort` | `etrack.ports.providers.base` |
| `etrack.ports.provider.ProviderSpec`, `Locality`, `Workload`, `Isolation` | `etrack.models.providers.base` |
| `etrack.ports.bus.BusPort` | `etrack.ports.providers.bus` |
| `etrack.ports.bus.Delivery`, `Select` | `etrack.models.providers.bus` |
| `etrack.ports.outbox.OutboxPort` | `etrack.ports.providers.outbox` |
| `etrack.ports.outbox.Entry`, `EntryState` | `etrack.models.providers.outbox` |
| `etrack.ports.server.ServerPort` | `etrack.ports.providers.server` |
| `etrack.ports.server.Asgi` | `etrack.models.providers.server` |
| `etrack.ports.sink.SinkPort`, `SignerPort`, `WatchPort`, `KindViewPort` | `etrack.ports.providers.sink` |
| `etrack.ports.sink.Item`, `LiveFrame`, `LiveSummary`, `Refusal` | `etrack.models.providers.sink` |
| `etrack.ports.source.FoldPort`, `LocatePort`, `SourcePort` | `etrack.ports.providers.source` |
| `etrack.ports.source.Edge` | `etrack.models.providers.source` |
| `etrack.ports.topology.TopologyPort`, `ArcViewPort`, `DrawnPort`, `DrawnNodePort`, `StringifiablePort` | `etrack.ports.providers.topology` |
| `etrack.ports.topology.Topology`, `TopologyNode`, `TopologyEdge` | `etrack.models.providers.topology` |
| `etrack.logic.api` (`Tracker`, `Tracked`) | `etrack.logic.tracker.tracker` |
| `etrack.logic.channel` (`EventChannel`) | `etrack.logic.channel.channel` |
| `etrack.logic.handle` (`run`, `RunHandle`) | `etrack.logic.run.handle` |
| `etrack.logic.viewer` (`Viewer`) | `etrack.logic.viewer.viewer` |
| `etrack.processors.fold` (`FoldProcessor`) | `etrack.processors.fold.processor` |
| `etrack.processors.layout` (`LayoutProcessor`) | `etrack.processors.layout.processor` |
| `etrack.providers.adapters.bus.anyio` | `etrack.providers.adapters.bus.anyio.adapter` |
| `etrack.providers.adapters.outbox.sqlite` | `etrack.providers.adapters.outbox.sqlite.adapter` |
| `etrack.providers.adapters.sink.live` | `etrack.providers.adapters.sink.live.adapter` |
| `etrack.providers.adapters.sink.prometheus` | `etrack.providers.adapters.sink.prometheus.adapter` |
| `etrack.providers.adapters.source.langgraph` | `etrack.providers.adapters.source.langgraph.adapter` |
| `etrack.providers.adapters.topology.langgraph` | `etrack.providers.adapters.topology.langgraph.adapter` |
| `etrack.providers.drivers.sink.http` | `etrack.providers.drivers.sink.http.driver` |
| `etrack.providers.drivers.sink.otlp` | `etrack.providers.drivers.sink.otlp.driver` |
| `etrack.infra.auth.AuthSigner` | `etrack.providers.drivers.sink.auth` |

### An absent text is `null`

The record's version is 2. What version 1 wrote as `""` — `thread_id`, `parent`, `name`, `node`, `ns`, `message_id`,
`call_id`, a model's `provider` and `name`, a failure's `message`, a topology label, an outbox entry's `reason` — is
`null`. A frame of version 1 still reads: `""` is a text, and `RunView.ended` and the sinks treat it as absent.

| What | 0.6 | 0.7 |
|---|---|---|
| A custom `EventView` or `RunEvent` subclass | `name: str = ""` | `name: str \| None = None` — a frame whose name is absent no longer validates into a `str` field |
| A receiver of the HTTP or OTLP wire | `"parent": ""` for a root | `"parent": null` |
| `LocatePort.locate()`, `FoldPort.delta(call_id=…)`, `FoldProcessor.span(parent=…)`, `FoldProcessor.root` | `""` for none | `None` |
| `ETRACK_HTTP_ENDPOINT`, `GoogleAuth.quota_project` | `""` | unset (`None`) — an `HttpDriver` with no endpoint refuses for good, at once |

### Moved inside

`LiveThread` is private to the live adapter (`…sink.live.handle`): its state is read through methods, no longer through
fields. The msgspec calls that were in `logic/` are methods of the record: `EventView.names()`, `.build(fields)`,
`.asdict()`, `RunEvent.extended(extras)`, `Topology.named(labels, kinds)`, `Fact.closed()`, `Fact.valid()`.

## To 0.6

0.6 breaks each thing small and named here.

### From 0.5

| What | 0.5 | 0.6 |
|---|---|---|
| Overriding a provider's settings in code | `OtlpDriver(OtlpSettings(targets=…))`, `HttpDriver(HttpSettings(…))` | keyword arguments: `OtlpDriver(targets=…)`, `HttpDriver(endpoint=…, batch=1)` |
| Settings classes | `etrack.infra.config.providers.drivers.sink.otlp.OtlpSettings`, `….http.HttpSettings`… | gone; `OtlpTarget`, `Encoding` from `etrack.infra.config.providers` |
| When the environment is read | at a provider's first use | at e-track's first import: set `ETRACK_*` before it |
| A refused HTTP batch | dropped and raised from `flush` | final refusals retried item by item; what is refused in the end goes to `refused(items, refusal)`, never raised — drop a `flush` override that swallowed `SinkError` |
| A custom signer | overwrite `_signer` after `__aenter__` | `HttpDriver(signer=…)`, any object with `async headers()` |
| `visit` | counted by node name across the run | counted per mount: one subgraph mounted twice counts its nodes apart |
| A node's END payload | `{"keys": […]}`, empty for a `Command` | `{"keys": […]}`, and `goto` when it returned `Command`s |
| `usage` on NODE and RUN END | absent | the total of the model calls under it — sum model calls only |
| Prometheus | `tokens_total{model,type}`, `cost_usd_total{model}`; facts not counted | `tokens_total{model,node,type}`, `cost_usd_total{model,node}`; `phases` gains `instant` and facts count |
| A custom bus | `subscribe(sink, select=None)` | `subscribe(sink, select=None, *, redact=None, delivery=Delivery.BEST_EFFORT)` |
| `Redact` | `etrack.processors.fold.Redact` | `etrack.models.event.Redact` |

### New, nothing to change

The run reached from inside it (`etrack.logic.handle.run`: `span`, `declare`, `annotate`, `fact`) → [The run from
inside](runs.md); a mask per subscription; `RunView` and a gate that fails closed, guaranteed delivery through an outbox
→ [Custom drivers](drivers.md); cost per node and per run with your `Pricer`.
