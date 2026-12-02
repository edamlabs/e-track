"""tests/unit/etrack/ops/hash: W3C ids derived from etrack ids — hex taken as is, anything else hashed, never zero."""

import pytest

from etrack.ops.hash import hash_digest, hash_span, hash_trace


async def test_hash_trace_is_run_hex(run: str) -> None:
    assert hash_trace(run) == int(run, 16)


async def test_hash_span_is_low_half(run: str) -> None:
    assert hash_span(run) == int(run[-16:], 16)


@pytest.mark.parametrize("raw", ["not-hex", "0" * 32, ""], ids=["digest", "zero", "empty"])
async def test_never_zero(raw: str) -> None:
    assert hash_trace(raw) > 0
    assert hash_span(raw) > 0


async def test_digest_stable() -> None:
    assert hash_trace("run-a") == hash_trace("run-a") != hash_trace("run-b")


async def test_digest_sha256_hex() -> None:
    assert hash_digest(b"") == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
