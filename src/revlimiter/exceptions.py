"""
Typed exception hierarchy for revlimiter.

Every exception raised by the library inherits from :class:`RevlimiterError`,
which itself inherits from :class:`ValueError`. Existing code that catches
``ValueError`` keeps working unchanged, while new code can catch precise
error types.
"""


class RevlimiterError(ValueError):
    """Base class for every error raised by revlimiter.

    Inherits from :class:`ValueError` so that legacy ``except ValueError``
    handlers remain fully backwards compatible.
    """


class InvalidConfigurationError(RevlimiterError):
    """Raised when configuration values or call arguments are invalid.

    Covers invalid constructor parameters (non-positive capacity or rates),
    missing required configuration keys, and invalid per-call amounts such
    as zero or negative token/request counts.
    """


class UnknownAlgorithmError(RevlimiterError):
    """Raised when an unrecognized rate limiting algorithm name is given."""
