"""Rate limit manager for handling multiple clients."""

import threading
from typing import Any

from .exceptions import InvalidConfigurationError, UnknownAlgorithmError
from .leakybucket import LeakyBucket
from .tokenbucket import TokenBucket

_ALGORITHMS = ("token-bucket", "leaky-bucket")


class RateLimitManager:
    """
    Manager class to handle rate limiting for multiple clients.

    Creates one bucket per client ID on demand, using the algorithm and
    configuration given at construction.

    The clients map is guarded by a ``threading.Lock``, so concurrent
    :meth:`get_bucket` calls for the same client cannot create two buckets.
    """

    def __init__(self, algorithm: str, **kwargs_config: Any) -> None:
        """
        Initialize the RateLimitManager.

        Args:
            algorithm (str): 'token-bucket' or 'leaky-bucket'.
            **kwargs_config: Configuration for the buckets. 'token-bucket'
                requires ``capacity`` and ``refill_rate``; 'leaky-bucket'
                requires ``capacity`` and ``leak_rate``.

        Raises:
            UnknownAlgorithmError: If ``algorithm`` is not a supported
                algorithm name.
        """
        if algorithm not in _ALGORITHMS:
            raise UnknownAlgorithmError(
                f"Unknown algorithm: {algorithm!r}. Expected one of: {', '.join(_ALGORITHMS)}."
            )
        self._algorithm = algorithm
        self._config = kwargs_config
        self._clients: dict[str, TokenBucket | LeakyBucket] = {}
        self._lock = threading.Lock()

    def _require(self, key: str) -> Any:
        """Return the config value for ``key``.

        Args:
            key (str): Configuration key to look up.

        Returns:
            Any: The configured value.

        Raises:
            InvalidConfigurationError: If ``key`` is missing from the config.
        """
        if key not in self._config:
            raise InvalidConfigurationError(
                f"Missing required configuration key {key!r} for algorithm {self._algorithm!r}."
            )
        return self._config[key]

    def _create_bucket(self) -> TokenBucket | LeakyBucket:
        """
        Create a new bucket instance based on the configured algorithm.

        Returns:
            TokenBucket | LeakyBucket: A new bucket instance.

        Raises:
            InvalidConfigurationError: If a required configuration key is
                missing or invalid.
        """
        if self._algorithm == "token-bucket":
            return TokenBucket(
                capacity=self._require("capacity"),
                refill_rate=self._require("refill_rate"),
            )
        return LeakyBucket(
            capacity=self._require("capacity"),
            leak_rate=self._require("leak_rate"),
        )

    def get_bucket(self, client_id: str) -> TokenBucket | LeakyBucket:
        """
        Retrieve or create a rate limit bucket for a specific client.

        The get-or-create happens atomically under the manager lock, so a
        client ID always maps to exactly one bucket.

        Args:
            client_id (str): Unique identifier for the client.

        Returns:
            TokenBucket | LeakyBucket: The bucket assigned to the client.

        Raises:
            InvalidConfigurationError: If the bucket configuration is missing
                required keys or contains invalid values.
        """
        with self._lock:
            if client_id not in self._clients:
                self._clients[client_id] = self._create_bucket()
            return self._clients[client_id]
