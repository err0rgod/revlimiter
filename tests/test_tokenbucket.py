"""Deterministic TokenBucket tests driven by an injected FakeClock."""

import pytest

from revlimiter import InvalidConfigurationError, TokenBucket


def test_bucket_starts_full(fake_clock) -> None:
    bucket = TokenBucket(capacity=5, refill_rate=1.0, clock=fake_clock.now)
    for _ in range(5):
        assert bucket.allow_request()
    assert not bucket.allow_request()


def test_refill_math_restores_exact_tokens(fake_clock) -> None:
    bucket = TokenBucket(capacity=10, refill_rate=2.0, clock=fake_clock.now)
    assert bucket.allow_request(10)
    assert not bucket.allow_request()
    fake_clock.advance(0.5)  # 2.0 tokens/sec * 0.5 s = exactly 1 token
    assert bucket.get_remaining() == 1
    assert bucket.allow_request()
    assert not bucket.allow_request()


def test_refill_is_capped_at_capacity_after_long_idle(fake_clock) -> None:
    bucket = TokenBucket(capacity=5, refill_rate=10.0, clock=fake_clock.now)
    assert bucket.allow_request(5)
    fake_clock.advance(3600.0)
    assert bucket.get_remaining() == 5
    assert not bucket.allow_request(6)
    for _ in range(5):
        assert bucket.allow_request()


def test_burst_then_partial_refill_then_drain_again(fake_clock) -> None:
    bucket = TokenBucket(capacity=4, refill_rate=2.0, clock=fake_clock.now)
    for _ in range(4):
        assert bucket.allow_request()
    assert not bucket.allow_request()
    fake_clock.advance(0.5)  # exactly 1 token back
    assert bucket.allow_request()
    assert not bucket.allow_request()
    fake_clock.advance(1.0)  # exactly 2 tokens back
    assert bucket.allow_request(2)
    assert not bucket.allow_request()


def test_multi_token_consumption(fake_clock) -> None:
    bucket = TokenBucket(capacity=10, refill_rate=1.0, clock=fake_clock.now)
    assert bucket.allow_request(3)
    assert bucket.get_remaining() == 7
    assert not bucket.allow_request(8)
    assert bucket.allow_request(7)
    assert bucket.get_remaining() == 0


def test_get_remaining_floors_fractional_tokens(fake_clock) -> None:
    bucket = TokenBucket(capacity=10, refill_rate=1.0, clock=fake_clock.now)
    assert bucket.allow_request()
    fake_clock.advance(0.5)  # 9.5 tokens available
    assert bucket.get_remaining() == 9


@pytest.mark.parametrize("capacity", [0, -1])
def test_non_positive_capacity_rejected(capacity: int) -> None:
    with pytest.raises(InvalidConfigurationError, match="capacity"):
        TokenBucket(capacity=capacity, refill_rate=1.0)


@pytest.mark.parametrize("refill_rate", [0, -1.0])
def test_non_positive_refill_rate_rejected(refill_rate: float) -> None:
    with pytest.raises(InvalidConfigurationError, match="refill_rate"):
        TokenBucket(capacity=1, refill_rate=refill_rate)


@pytest.mark.parametrize("tokens", [0, -2])
def test_non_positive_per_call_tokens_rejected(fake_clock, tokens: int) -> None:
    bucket = TokenBucket(capacity=5, refill_rate=1.0, clock=fake_clock.now)
    with pytest.raises(InvalidConfigurationError, match="tokens"):
        bucket.allow_request(tokens)


def test_negative_per_call_tokens_cannot_inflate_bucket(fake_clock) -> None:
    bucket = TokenBucket(capacity=5, refill_rate=1.0, clock=fake_clock.now)
    assert bucket.allow_request(5)
    with pytest.raises(InvalidConfigurationError):
        bucket.allow_request(-3)
    assert bucket.get_remaining() == 0


def test_frozen_clock_never_refills(fake_clock) -> None:
    bucket = TokenBucket(capacity=3, refill_rate=1000.0, clock=fake_clock.now)
    assert bucket.allow_request(3)
    for _ in range(10):
        assert not bucket.allow_request()
    assert bucket.get_remaining() == 0
