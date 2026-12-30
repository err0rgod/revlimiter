"""
Backwards-compatibility shim for the pre-0.2 module layout.

The manager implementation moved to :mod:`revlimiter.manager`; this module
re-exports it so existing ``from revlimiter.revlimit import RateLimitManager``
imports keep working.
"""

from .manager import RateLimitManager

__all__ = ["RateLimitManager"]
