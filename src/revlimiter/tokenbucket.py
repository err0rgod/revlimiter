"""Token Bucket rate limiting algorithm."""

import threading
import time
from collections.abc import Callable

from .exceptions import InvalidConfigurationError


class TokenBucket:
    """
    Implementation of the Token Bucket algorithm for rate limiting.

    The token bucket algorithm allows for bursts of requests while maintaining
    a steady average rate. The bucket starts full, so the first ``capacity``
    tokens' worth of requests is allowed immediately.

    Time is measured with a monotonic clock (``time.monotonic`` by default) so
    wall-clock adjustments such as NTP syncs cannot corrupt the accounting. A
    custom clock can be injected for deterministic tests.

    All state reads and writes are guarded by a ``threading.Lock``, so
    concurrent callers from multiple threads in one process cannot
    oversubscribe the bucket.

    Attributes:
        capacity (int): Maximum number of tokens the bucket can hold.
        refill_rate (float): Number of tokens added to the bucket per second.
        tokens (float): Current number of tokens in the bucket.
        last_refill (float): Clock reading of the last token refill.
    """

    def __init__(
        self,
        capacity: int,
        refill_rate: float,
        *,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """
        Initialize the Token Bucket.

        Args:
            capacity (int): Maximum bucket capacity. Must be positive.
            refill_rate (float): Rate at which tokens are added per second.
                Must be positive.
            clock (Callable[[], float]): Monotonic time source in seconds.
                Keyword-only; defaults to ``time.monotonic``. Inject a fake
                clock in tests for deterministic behavior.

        Raises:
            InvalidConfigurationError: If ``capacity`` or ``refill_rate`` is
                not positive.
        """
        if capacity <= 0:
            raise InvalidConfigurationError(f"capacity must be positive, got {capacity!r}")
        if refill_rate <= 0:
            raise InvalidConfigurationError(f"refill_rate must be positive, got {refill_rate!r}")
        self.capacity = capacity
        self.refill_rate = refill_rate
        self.tokens = float(capacity)
        self._clock = clock
        self.last_refill = self._clock()
        self._lock = threading.Lock()

    def _refill(self) -> None:
        """Add new tokens to the bucket based on elapsed time.

        Must only be called with ``self._lock`` held; it mutates state without
        acquiring the lock itself.
        """
        now = self._clock()
        elapsed = now - self.last_refill
        new_tokens = elapsed * self.refill_rate
        self.tokens = min(self.capacity, self.tokens + new_tokens)
        self.last_refill = now

    def allow_request(self, tokens: int = 1) -> bool:
        """
        Check if a request can be allowed and consume tokens.

        The refill and the consume happen atomically under the bucket lock.

        Args:
            tokens (int): Number of tokens to consume. Must be positive.
                Defaults to 1.

        Returns:
            bool: True if tokens were consumed and request is allowed, False otherwise.

        Raises:
            InvalidConfigurationError: If ``tokens`` is zero or negative.
        """
        if tokens <= 0:
            raise InvalidConfigurationError(f"tokens must be positive, got {tokens!r}")
        with self._lock:
            self._refill()
            if self.tokens >= tokens:
                self.tokens -= tokens
                return True
            return False

    def get_remaining(self) -> int:
        """
        Get the current number of available tokens.

        Refills under the lock before reading.

        Returns:
            int: Number of whole tokens remaining. The fractional part is
                truncated, so the value never overstates what
                :meth:`allow_request` would accept.
        """
        with self._lock:
            self._refill()
            return int(self.tokens)
