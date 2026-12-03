"""providers/drivers/sink/otlp/vendor: the SDK's id generator, corrected to hand out the ids the frames already carry."""

from typing import override

from opentelemetry.sdk.trace.id_generator import IdGenerator, RandomIdGenerator


class RunIds(IdGenerator):
    """The SDK asks for ids when a span starts: the ones pinned just before, random when none is pinned."""

    __slots__ = ("_fallback", "span", "trace")

    def __init__(self) -> None:
        self._fallback = RandomIdGenerator()
        self.trace: int | None = None
        self.span: int | None = None

    @override
    def generate_trace_id(self) -> int:
        return self.trace or self._fallback.generate_trace_id()

    @override
    def generate_span_id(self) -> int:
        return self.span or self._fallback.generate_span_id()
