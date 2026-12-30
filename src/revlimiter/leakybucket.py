"""Leaky Bucket rate limiting algorithm."""

import threading
import time
from collections.abc import Callable

from .exceptions import InvalidConfigurationError


class LeakyBucket:
    """
    Implementation of the Leaky Bucket algorithm for rate limiting.

    The leaky bucket algorithm smooths out bursts by processing requests at a
    constant rate. The bucket starts empty, so requests are allowed
    immediately until the storage fills up.

    Time is measured with a monotonic clock (``time.monotonic`` by default) so
    wall-clock adjustments such as NTP syncs cannot corrupt the accounting. A
    custom clock can be injected for deterministic tests.

    All state reads and writes are guarded by a ``threading.Lock``, so
    concurrent callers from multiple threads in one process cannot
    oversubscribe the bucket.

    Attributes:
        capacity (int): Maximum capacity of the bucket.
        leak_rate (float): Rate at which the bucket leaks per second.
        storage (float): Current amount of requests in the bucket.
        last_checked (float): Clock reading of the last leak check.
    """

    def __init__(
        self,
        capacity: int,
        leak_rate: float,
        *,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """
        Initialize the Leaky Bucket.

        Args:
            capacity (int): Maximum bucket capacity. Must be positive.
            leak_rate (float): Rate at which requests leak out per second.
                Must be positive.
            clock (Callable[[], float]): Monotonic time source in seconds.
                Keyword-only; defaults to ``time.monotonic``. Inject a fake
                clock in tests for deterministic behavior.

        Raises:
            InvalidConfigurationError: If ``capacity`` or ``leak_rate`` is
                not positive.
        """
        if capacity <= 0:
            raise InvalidConfigurationError(f"capacity must be positive, got {capacity!r}")
        if leak_rate <= 0:
            raise InvalidConfigurationError(f"leak_rate must be positive, got {leak_rate!r}")
        self.storage = 0.0
        self.capacity = capacity
        self.leak_rate = leak_rate
        self._clock = clock
        self.last_checked = self._clock()
        self._lock = threading.Lock()

    def _leak(self) -> None:
        """Remove leaked amount from storage based on elapsed time.

        Storage is floored at 0.0 so a long idle period cannot drive it
        negative. Must only be called with ``self._lock`` held; it mutates
        state without acquiring the lock itself.
        """
        now = self._clock()
        elapsed = now - self.last_checked
        leaked = elapsed * self.leak_rate
        self.storage = max(0.0, self.storage - leaked)
        self.last_checked = now

    def allow_request(self, requests: int = 1) -> bool:
        """
        Check if a request can be added to the bucket.

        The leak and the store happen atomically under the bucket lock.

        Args:
            requests (int): Number of requests to add. Must be positive.
                Defaults to 1.

        Returns:
            bool: True if request is added and allowed, False if bucket is full.

        Raises:
            InvalidConfigurationError: If ``requests`` is zero or negative.
        """
        if requests <= 0:
            raise InvalidConfigurationError(f"requests must be positive, got {requests!r}")
        with self._lock:
            self._leak()
            if self.storage + requests <= self.capacity:
                self.storage += requests
                return True
            return False

    def get_remaining(self) -> int:
        """
        Get the remaining capacity of the bucket.

        Leaks under the lock before reading.

        Returns:
            int: Number of additional whole requests the bucket can hold. The
                fractional part is truncated, so the value never overstates
                what :meth:`allow_request` would accept.
        """
        with self._lock:
            self._leak()
            return int(self.capacity - self.storage)
