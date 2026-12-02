"""tests/unit/etrack/ops/lexical: class names as metric names."""

import pytest

from etrack.ops.lexical import lexical_snake


@pytest.mark.parametrize(
    ("name", "snake"),
    [("BoundaryCrossed", "boundary_crossed"), ("HTTPRefused", "http_refused"), ("Handed", "handed"), ("A", "a")],
)
async def test_snake(name: str, snake: str) -> None:
    assert lexical_snake(name) == snake
