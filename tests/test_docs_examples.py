"""README code snippets, pinned verbatim and executed.

Two layers keep the docs honest:

1. Drift guard: every ```python fence in README.md is extracted at test time
   and compared, in order, against the string constants below. Editing a fence
   without updating the constant here (or vice versa) fails with a diff naming
   the drifted fence. ```bash fences are ignored.
2. Executable coverage: each behavior test executes the constants via ``exec``
   instead of re-typing the code, so the tested code can never diverge from
   the documented text.

Every fence is self-contained (each carries its own imports), so each one runs
in a fresh namespace, exactly as a reader copying a single snippet would. All
fences run instantly against the real monotonic clock; the only time control
is the fake clock fence, which injects its own time source.
"""

import difflib
import re
from pathlib import Path

import pytest

from revlimiter import (
    InvalidConfigurationError,
    LeakyBucket,
    RateLimitManager,
    TokenBucket,
    UnknownAlgorithmError,
)

README_PATH = Path(__file__).resolve().parents[1] / "README.md"

# --- Verbatim copies of every ```python fence in README.md, in order --------

TOKEN_BUCKET_QUICKSTART = """from revlimiter import TokenBucket

# Bursts up to 10 requests, then a steady 2 requests per second.
bucket = TokenBucket(capacity=10, refill_rate=2.0)

allowed = bucket.allow_request()  # True: consumes 1 token, 9 left
allowed = bucket.allow_request(tokens=3)  # True: consumes 3 tokens, 6 left
remaining = bucket.get_remaining()  # 6 whole tokens

# A request that does not fit is rejected without consuming anything:
too_many = bucket.allow_request(tokens=10)  # False: only 6 available
"""


LEAKY_BUCKET_QUICKSTART = """from revlimiter import LeakyBucket

# Queues up to 5 requests, draining 1 per second.
bucket = LeakyBucket(capacity=5, leak_rate=1.0)

# The bucket starts empty, so the first 5 requests fit immediately:
for _ in range(5):
    assert bucket.allow_request()

allowed = bucket.allow_request()  # False: the bucket is full
too_many = bucket.allow_request(requests=6)  # False: 6 can never fit in capacity 5
remaining = bucket.get_remaining()  # 0 additional requests fit right now
"""


MANAGER_EXAMPLE = """from revlimiter import RateLimitManager

manager = RateLimitManager(
    algorithm="token-bucket",  # or "leaky-bucket" with leak_rate instead of refill_rate
    capacity=10,
    refill_rate=2.0,
)

bucket = manager.get_bucket("user_123")
assert manager.get_bucket("user_123") is bucket  # one bucket per client ID
assert manager.get_bucket("user_456") is not bucket  # other clients get their own

allowed = bucket.allow_request()
if allowed:
    ...  # process the request
else:
    ...  # reject with 429 Too Many Requests
"""


CLOCK_INJECTION = '''from revlimiter import TokenBucket


class FakeClock:
    """A clock you control by hand."""

    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


clock = FakeClock()
bucket = TokenBucket(capacity=10, refill_rate=2.0, clock=clock)

assert bucket.allow_request(tokens=10)  # drain the bucket
assert not bucket.allow_request()  # empty: no time has passed

clock.now = 5.0  # 5 seconds pass: 5 * 2.0 = 10 tokens refill
assert bucket.allow_request(tokens=10)
'''


ERROR_HANDLING = """from revlimiter import (
    InvalidConfigurationError,
    RateLimitManager,
    TokenBucket,
    UnknownAlgorithmError,
)

try:
    TokenBucket(capacity=0, refill_rate=1.0)
except InvalidConfigurationError:
    ...  # capacity and rates must be positive

try:
    RateLimitManager(algorithm="sliding-window", capacity=10)
except UnknownAlgorithmError:
    ...  # only "token-bucket" and "leaky-bucket" are supported

try:
    TokenBucket(capacity=10, refill_rate=1.0).allow_request(tokens=-5)
except InvalidConfigurationError:
    ...  # per-call amounts must be positive too

# Every revlimiter error is also a ValueError, so legacy handlers keep working:
try:
    RateLimitManager(algorithm="bogus")
except ValueError:
    ...
"""


THREAD_SAFETY = """from threading import Thread

from revlimiter import TokenBucket

bucket = TokenBucket(capacity=100, refill_rate=1.0)
allowed = []  # list.append is thread-safe under the GIL


def worker() -> None:
    for _ in range(10):
        if bucket.allow_request():
            allowed.append(True)


threads = [Thread(target=worker) for _ in range(20)]  # 200 attempts against 100 tokens
for thread in threads:
    thread.start()
for thread in threads:
    thread.join()

assert len(allowed) == 100  # exactly capacity: never oversubscribed
"""


SNIPPETS = (
    TOKEN_BUCKET_QUICKSTART,
    LEAKY_BUCKET_QUICKSTART,
    MANAGER_EXAMPLE,
    CLOCK_INJECTION,
    ERROR_HANDLING,
    THREAD_SAFETY,
)

_FENCE_RE = re.compile(r"^```python\n(.*?)^```$", re.MULTILINE | re.DOTALL)


def _extract_readme_fences() -> list[str]:
    """Return the bodies of every ```python fence in README.md, in order."""
    return _FENCE_RE.findall(README_PATH.read_text(encoding="utf-8"))


def _namespace(*snippets: str) -> dict:
    """Execute snippets in README order in one fresh namespace and return it."""
    namespace: dict = {}
    for snippet in snippets:
        exec(compile(snippet, "<readme>", "exec"), namespace)
    return namespace


def test_readme_fences_match_pinned_constants() -> None:
    """Any edit to a README ```python fence must be mirrored here, or fail."""
    extracted = _extract_readme_fences()
    assert len(extracted) == len(SNIPPETS), (
        f"README.md has {len(extracted)} ```python fences but "
        f"tests/test_docs_examples.py pins {len(SNIPPETS)} constants; "
        "add or remove a constant so every fence is pinned"
    )
    for index, (fence, pinned) in enumerate(zip(extracted, SNIPPETS)):
        if fence != pinned:
            diff = "\n".join(
                difflib.unified_diff(
                    pinned.splitlines(),
                    fence.splitlines(),
                    fromfile=f"tests/test_docs_examples.py constant #{index}",
                    tofile=f"README.md fence #{index}",
                    lineterm="",
                )
            )
            raise AssertionError(
                f"README.md ```python fence #{index} drifted from the pinned constant in "
                "tests/test_docs_examples.py. If the docs changed on purpose, update the "
                "constant to the new fence text; otherwise revert the README edit.\n" + diff
            )


def test_readme_token_bucket_quickstart() -> None:
    ns = _namespace(TOKEN_BUCKET_QUICKSTART)
    bucket = ns["bucket"]
    assert isinstance(bucket, TokenBucket)
    assert ns["allowed"] is True  # the last assignment consumed 3 tokens
    assert ns["remaining"] == 6
    assert ns["too_many"] is False
    # The rejected request consumed nothing.
    assert bucket.get_remaining() == 6


def test_readme_leaky_bucket_quickstart() -> None:
    ns = _namespace(LEAKY_BUCKET_QUICKSTART)
    bucket = ns["bucket"]
    assert isinstance(bucket, LeakyBucket)
    assert ns["allowed"] is False
    assert ns["too_many"] is False
    assert ns["remaining"] == 0
    # A rejected request added nothing: exactly 5 requests sit in storage.
    assert bucket.get_remaining() == 0


def test_readme_rate_limit_manager() -> None:
    ns = _namespace(MANAGER_EXAMPLE)
    manager = ns["manager"]
    assert isinstance(manager, RateLimitManager)
    assert isinstance(ns["bucket"], TokenBucket)
    assert ns["allowed"] is True
    # The fence pinned one-bucket-per-client for token-bucket; the same holds
    # for a leaky-bucket manager.
    leaky = RateLimitManager(algorithm="leaky-bucket", capacity=5, leak_rate=1.0)
    assert leaky.get_bucket("client") is leaky.get_bucket("client")


def test_readme_clock_injection() -> None:
    ns = _namespace(CLOCK_INJECTION)
    clock, bucket = ns["clock"], ns["bucket"]
    assert clock.now == 5.0

    clock.now = 6.0  # one more second at 2 tokens per second
    assert bucket.allow_request(tokens=2) is True
    assert bucket.allow_request() is False


def test_readme_error_handling() -> None:
    # The fence's except clauses only catch the typed errors, so a clean exec
    # proves each documented call raises exactly that type.
    _namespace(ERROR_HANDLING)

    with pytest.raises(InvalidConfigurationError):
        TokenBucket(capacity=0, refill_rate=1.0)
    with pytest.raises(UnknownAlgorithmError):
        RateLimitManager(algorithm="sliding-window", capacity=10)
    with pytest.raises(InvalidConfigurationError):
        TokenBucket(capacity=10, refill_rate=1.0).allow_request(tokens=-5)
    # ValueError compatibility: every typed error is catchable as ValueError.
    with pytest.raises(ValueError):
        RateLimitManager(algorithm="bogus")


def test_readme_thread_safety() -> None:
    ns = _namespace(THREAD_SAFETY)
    assert len(ns["allowed"]) == 100
    assert ns["bucket"].get_remaining() == 0
