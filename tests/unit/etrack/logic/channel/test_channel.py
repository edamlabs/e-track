"""tests/unit/etrack/logic/channel/channel: the log as the bus — validate, publish, forward, never touch the host's config."""

import logging
from typing import Any

import msgspec
import pytest
import structlog
from structlog.testing import capture_logs

from etrack.infra.errors import ChannelError
from etrack.logic.channel.channel import EVENT, LEVELS, EventChannel
from etrack.models.shared.event import EventPhase, RunEvent
from unit.etrack.conftest import RUN, Collector, frame


async def test_channel_emit_publishes_as_is(collector: Collector) -> None:
    event = frame()
    EventChannel(collector).emit(event)
    assert collector.events == [event]


async def test_channel_log_keys_validated(collector: Collector, keys: dict[str, Any]) -> None:
    EventChannel(collector).log.info(EVENT, **keys)
    expected = msgspec.convert({**keys, "at": collector.events[0].at}, RunEvent)
    assert collector.events[0] == expected


async def test_channel_log_contextvars(collector: Collector, keys: dict[str, Any]) -> None:
    own = {key: value for key, value in keys.items() if key != "run_id"}
    with structlog.contextvars.bound_contextvars(run_id=RUN, thread_id="t9"):
        EventChannel(collector).log.info(EVENT, **own)
    assert (collector.events[0].run_id, collector.events[0].thread_id) == (RUN, "t9")


@pytest.mark.parametrize(
    "broken",
    [{"kind": "planet"}, {"seq": "x"}, {"id": None}],
    ids=["kind", "seq", "id"],
)
async def test_channel_log_rejects(collector: Collector, broken: dict[str, Any], keys: dict[str, Any]) -> None:
    with pytest.raises(ChannelError, match="not a RunEvent"):
        EventChannel(collector).log.info(EVENT, **{**keys, **broken})
    assert collector.events == []


async def test_channel_model_subclass(collector: Collector, keys: dict[str, Any]) -> None:
    class AppEvent(RunEvent, frozen=True, kw_only=True):
        tenant: str

    channel = EventChannel(collector, model=AppEvent)
    channel.log.info(EVENT, **keys, tenant="acme")
    assert channel.model is AppEvent
    assert msgspec.structs.asdict(collector.events[0])["tenant"] == "acme"
    assert collector.events[0].attributes == {}


@pytest.mark.parametrize("phase", list(EventPhase), ids=[str(phase) for phase in EventPhase])
async def test_channel_forward_level(collector: Collector, phase: EventPhase) -> None:
    with capture_logs() as lines:
        EventChannel(collector).emit(frame(phase=phase, payload={"secret": 1}))
    (line,) = lines
    assert line["log_level"] == logging.getLevelName(LEVELS[phase]).lower()
    assert (line["event"], line["id"]) == (EVENT, "s0")
    assert "payload" not in line
    ### empty fields stay off the line.
    assert "parent" not in line


async def test_channel_forward_off(collector: Collector) -> None:
    with capture_logs() as lines:
        EventChannel(collector, forward=None).emit(frame())
    assert lines == []
    assert len(collector.events) == 1


async def test_channel_ignores_host_level(collector: Collector) -> None:
    structlog.configure(wrapper_class=structlog.make_filtering_bound_logger(50))
    try:
        EventChannel(collector).emit(frame(phase=EventPhase.DELTA))
    finally:
        structlog.reset_defaults()
    assert len(collector.events) == 1


async def test_channel_without_bus_logs_alone() -> None:
    with capture_logs() as lines:
        EventChannel().emit(frame())
    (line,) = lines
    assert (line["event"], line["id"]) == (EVENT, "s0")


async def test_channel_extras_become_attributes(collector: Collector, keys: dict[str, Any]) -> None:
    EventChannel(collector).log.info(EVENT, **keys, user="damien", cost_center=7, attributes={"user": "own"})
    assert collector.events[0].attributes == {"user": "own", "cost_center": 7}


async def test_channel_bound_context_reaches_every_record(collector: Collector, keys: dict[str, Any]) -> None:
    channel = EventChannel(collector)
    with structlog.contextvars.bound_contextvars(tenant="acme", run_id=RUN):
        channel.log.info(EVENT, **keys)
        channel.emit(frame())
        channel.emit(frame(attributes={"tenant": "own"}))
    assert [event.attributes for event in collector.events] == [
        {"tenant": "acme"},
        {"tenant": "acme"},
        {"tenant": "own"},
    ]


async def test_channel_forward_carries_extras_flat(collector: Collector, keys: dict[str, Any]) -> None:
    with capture_logs() as lines:
        EventChannel(collector).log.info(EVENT, **keys, user="damien")
    assert lines[0]["user"] == "damien"


async def test_channel_malformed_attributes_refused(collector: Collector, keys: dict[str, Any]) -> None:
    with pytest.raises(ChannelError, match="not a RunEvent"):
        EventChannel(collector).log.info(EVENT, **keys, attributes="flat")


async def test_channel_strict_refuses_extras(collector: Collector, keys: dict[str, Any]) -> None:
    channel = EventChannel(collector, strict=True)
    channel.log.info(EVENT, **keys)
    with pytest.raises(ChannelError, match=r"strict: no field \['user'\]"):
        channel.log.info(EVENT, **keys, user="damien")
    with structlog.contextvars.bound_contextvars(tenant="acme"):
        channel.emit(frame())
    assert [event.attributes for event in collector.events] == [{}, {}]
