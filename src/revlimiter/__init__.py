"""
revlimiter - A simple and efficient rate limiting library.

This package provides implementations of common rate limiting algorithms
including Token Bucket and Leaky Bucket, along with a manager to handle
multiple clients.
"""

from .exceptions import (
    InvalidConfigurationError,
    RevlimiterError,
    UnknownAlgorithmError,
)
from .leakybucket import LeakyBucket
from .manager import RateLimitManager
from .tokenbucket import TokenBucket

__version__ = "0.2.0"

__all__ = [
    "InvalidConfigurationError",
    "LeakyBucket",
    "RateLimitManager",
    "RevlimiterError",
    "TokenBucket",
    "UnknownAlgorithmError",
]
