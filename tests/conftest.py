"""Shared pytest fixtures for deterministic, wall-clock-free tests."""

import pytest


class FakeClock:
    """Deterministic monotonic clock for tests.

    Starts at ``start`` and only moves when :meth:`advance` is called, so no
    test ever depends on real elapsed time.

    Attributes:
        _now (float): Current fake time in seconds.
    """

    def __init__(self, start: float = 0.0) -> None:
        self._now = float(start)

    def now(self) -> float:
        """Return the current fake time in seconds.

        Returns:
            float: The fake time, suitable as a ``clock`` callable.
        """
        return self._now

    def advance(self, seconds: float) -> None:
        """Move the fake time forward.

        Args:
            seconds (float): Number of seconds to advance by.
        """
        self._now += seconds


@pytest.fixture
def fake_clock() -> FakeClock:
    """Return a fresh FakeClock for each test.

    Returns:
        FakeClock: A clock frozen at 0.0 until the test advances it.
    """
    return FakeClock()
