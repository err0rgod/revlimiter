"""Deterministic LeakyBucket tests driven by an injected FakeClock."""

import pytest

from revlimiter import InvalidConfigurationError, LeakyBucket


def test_bucket_starts_empty_and_admits_immediately(fake_clock) -> None:
    bucket = LeakyBucket(capacity=3, leak_rate=1.0, clock=fake_clock.now)
    assert bucket.get_remaining() == 3
    assert bucket.allow_request()
    assert bucket.get_remaining() == 2


def test_fills_to_capacity_then_denies(fake_clock) -> None:
    bucket = LeakyBucket(capacity=4, leak_rate=1.0, clock=fake_clock.now)
    for _ in range(4):
        assert bucket.allow_request()
    assert not bucket.allow_request()
    assert bucket.get_remaining() == 0


def test_leak_math_frees_exact_slots(fake_clock) -> None:
    bucket = LeakyBucket(capacity=10, leak_rate=2.0, clock=fake_clock.now)
    assert bucket.allow_request(10)
    assert not bucket.allow_request()
    fake_clock.advance(0.5)  # 2.0 requests/sec * 0.5 s = exactly 1 slot freed
    assert bucket.get_remaining() == 1
    assert bucket.allow_request()
    assert not bucket.allow_request()


def test_storage_never_goes_below_zero_after_long_idle(fake_clock) -> None:
    bucket = LeakyBucket(capacity=5, leak_rate=1.0, clock=fake_clock.now)
    assert bucket.allow_request(2)
    fake_clock.advance(3600.0)
    assert bucket.get_remaining() == 5
    assert bucket.allow_request(5)
    assert not bucket.allow_request()


def test_multi_request_admission(fake_clock) -> None:
    bucket = LeakyBucket(capacity=5, leak_rate=1.0, clock=fake_clock.now)
    assert bucket.allow_request(3)
    assert bucket.get_remaining() == 2
    assert not bucket.allow_request(3)
    assert bucket.allow_request(2)
    assert not bucket.allow_request()


def test_get_remaining_reflects_free_capacity(fake_clock) -> None:
    bucket = LeakyBucket(capacity=10, leak_rate=1.0, clock=fake_clock.now)
    assert bucket.allow_request(4)
    assert bucket.get_remaining() == 6
    fake_clock.advance(1.5)  # 1.5 requests leaked out
    assert bucket.get_remaining() == 7  # int(10 - 2.5) floors to 7


@pytest.mark.parametrize("capacity", [0, -1])
def test_non_positive_capacity_rejected(capacity: int) -> None:
    with pytest.raises(InvalidConfigurationError, match="capacity"):
        LeakyBucket(capacity=capacity, leak_rate=1.0)


@pytest.mark.parametrize("leak_rate", [0, -1.0])
def test_non_positive_leak_rate_rejected(leak_rate: float) -> None:
    with pytest.raises(InvalidConfigurationError, match="leak_rate"):
        LeakyBucket(capacity=1, leak_rate=leak_rate)


@pytest.mark.parametrize("requests", [0, -2])
def test_non_positive_per_call_requests_rejected(fake_clock, requests: int) -> None:
    bucket = LeakyBucket(capacity=5, leak_rate=1.0, clock=fake_clock.now)
    with pytest.raises(InvalidConfigurationError, match="requests"):
        bucket.allow_request(requests)


def test_negative_per_call_requests_cannot_free_capacity(fake_clock) -> None:
    bucket = LeakyBucket(capacity=5, leak_rate=1.0, clock=fake_clock.now)
    assert bucket.allow_request(5)
    with pytest.raises(InvalidConfigurationError):
        bucket.allow_request(-3)
    assert bucket.get_remaining() == 0


def test_frozen_clock_never_leaks(fake_clock) -> None:
    bucket = LeakyBucket(capacity=3, leak_rate=1000.0, clock=fake_clock.now)
    assert bucket.allow_request(3)
    for _ in range(10):
        assert not bucket.allow_request()
    assert bucket.get_remaining() == 0
