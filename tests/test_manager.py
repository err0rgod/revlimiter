"""Tests for RateLimitManager: per-client buckets, validation, and the compat shim."""

import pytest

from revlimiter import (
    InvalidConfigurationError,
    LeakyBucket,
    RateLimitManager,
    TokenBucket,
    UnknownAlgorithmError,
)


def test_distinct_client_ids_get_independent_buckets() -> None:
    manager = RateLimitManager("token-bucket", capacity=2, refill_rate=1.0)
    first = manager.get_bucket("alice")
    second = manager.get_bucket("bob")
    assert first is not second
    # Draining one client must not affect the other.
    assert first.allow_request(2)
    assert not first.allow_request()
    assert second.allow_request(2)


def test_same_client_id_returns_identical_instance() -> None:
    manager = RateLimitManager("leaky-bucket", capacity=5, leak_rate=1.0)
    assert manager.get_bucket("alice") is manager.get_bucket("alice")


def test_unknown_algorithm_rejected_at_construction() -> None:
    with pytest.raises(UnknownAlgorithmError, match="nonsense"):
        RateLimitManager("nonsense")


@pytest.mark.parametrize(
    ("algorithm", "config", "missing"),
    [
        ("token-bucket", {"refill_rate": 1.0}, "capacity"),
        ("token-bucket", {"capacity": 1}, "refill_rate"),
        ("leaky-bucket", {"leak_rate": 1.0}, "capacity"),
        ("leaky-bucket", {"capacity": 1}, "leak_rate"),
    ],
)
def test_missing_config_key_raises_naming_the_key(
    algorithm: str, config: dict, missing: str
) -> None:
    manager = RateLimitManager(algorithm, **config)
    with pytest.raises(InvalidConfigurationError, match=missing):
        manager.get_bucket("client")


def test_invalid_bucket_values_rejected() -> None:
    manager = RateLimitManager("token-bucket", capacity=0, refill_rate=1.0)
    with pytest.raises(InvalidConfigurationError, match="capacity"):
        manager.get_bucket("client")


def test_token_bucket_algorithm_constructs() -> None:
    manager = RateLimitManager("token-bucket", capacity=1, refill_rate=1.0)
    assert isinstance(manager.get_bucket("client"), TokenBucket)


def test_leaky_bucket_algorithm_constructs() -> None:
    manager = RateLimitManager("leaky-bucket", capacity=1, leak_rate=1.0)
    assert isinstance(manager.get_bucket("client"), LeakyBucket)


def test_revlimit_compat_shim() -> None:
    from revlimiter.revlimit import RateLimitManager as ShimManager

    assert ShimManager is RateLimitManager
