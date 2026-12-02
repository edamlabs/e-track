"""tests/unit/etrack/providers/adapters/sink/prometheus/adapter: spans counted, timed and priced; runs in flight; the scrape app."""

import httpx

from etrack.infra.config.providers import PrometheusConfig
from etrack.models.shared.event import EventKind, EventPhase, Failure, ModelRef, Usage
from etrack.ports.providers.sink import SinkPort
from etrack.providers.adapters.sink.prometheus.adapter import PrometheusAdapter
from etrack.providers.adapters.sink.prometheus.models import PrometheusView
from unit.etrack.conftest import frame


async def test_prometheus_meets_port() -> None:
    assert isinstance(PrometheusAdapter(), SinkPort)


async def test_prometheus_counts_times_and_prices() -> None:
    async with PrometheusAdapter(**PrometheusConfig(namespace="t")) as metrics:
        assert await metrics.health()
        sent = [
            frame(0, EventPhase.START, kind=EventKind.RUN, name="agent"),
            frame(
                1,
                EventPhase.END,
                kind=EventKind.LLM,
                name="gemini",
                node="plan",
                latency_ms=1200.0,
                model=ModelRef(name="gemini-2.5-flash"),
                usage=Usage(input_tokens=10, output_tokens=4, cache_read_tokens=2, cost_usd=0.5),
            ),
            frame(2, EventPhase.ERROR, kind=EventKind.TOOL, name="search", error=Failure(type="Timeout")),
            frame(3, EventPhase.START, kind=EventKind.NODE, name="plan"),
        ]
        _ = [await metrics.send(PrometheusView.project(event)) for event in sent]
        value = metrics.registry.get_sample_value
        assert value("t_runs_active") == 1
        assert value("t_spans_total", {"kind": "llm", "name": "gemini", "status": "ok"}) == 1
        assert value("t_spans_total", {"kind": "tool", "name": "search", "status": "error"}) == 1
        assert value("t_span_seconds_count", {"kind": "llm", "name": "gemini"}) == 1
        llm = {"model": "gemini-2.5-flash", "node": "plan"}
        assert value("t_tokens_total", {**llm, "type": "input"}) == 10
        assert value("t_tokens_total", {**llm, "type": "reasoning"}) is None
        assert value("t_cost_usd_total", llm) == 0.5
        ### the run's total is the call already counted: never twice.
        total = Usage(input_tokens=10, output_tokens=4, cost_usd=0.5)
        await metrics.send(
            PrometheusView.project(frame(4, EventPhase.END, kind=EventKind.RUN, name="agent", usage=total))
        )
        assert value("t_tokens_total", {**llm, "type": "input"}) == 10
        assert value("t_runs_active") == 0
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=metrics.app), base_url="http://m") as client:
            scraped = (await client.get("/")).text
    assert 't_spans_total{kind="llm",name="gemini",status="ok"} 1.0' in scraped
    assert not await metrics.health()


async def test_prometheus_counts_facts() -> None:
    labelled = {"etrack.fact": "BoundaryCrossed", "etrack.fact.labels": ["area"]}
    bare = {"etrack.fact": "Handed", "etrack.fact.labels": []}
    async with PrometheusAdapter(**PrometheusConfig(namespace="t")) as metrics:
        _ = [
            await metrics.send(frame(seq, EventPhase.INSTANT, payload={"area": "auto"}, attributes=labelled))
            for seq in range(2)
        ]
        await metrics.send(frame(2, EventPhase.INSTANT, payload={"area": "home"}, attributes=labelled))
        await metrics.send(frame(3, EventPhase.INSTANT, attributes=bare))
        await metrics.send(frame(4, EventPhase.INSTANT, kind=EventKind.INTERRUPT))
    read = metrics.registry.get_sample_value
    assert read("t_fact_boundary_crossed_total", {"area": "auto"}) == 2
    assert read("t_fact_boundary_crossed_total", {"area": "home"}) == 1
    assert read("t_fact_handed_total") == 1
