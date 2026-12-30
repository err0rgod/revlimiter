# revlimiter

revlimiter is an in-memory rate-limiting library for Python. It implements the two classic
shaping algorithms, token bucket and leaky bucket, behind a small thread-safe API, plus a
manager that hands out one bucket per client ID. Zero dependencies, no I/O, no background
threads.

## Installation

```bash
pip install revlimiter
```

Requires Python 3.11+.

## Quickstart

### Token bucket

Tokens are added to the bucket at a fixed rate and each request spends them. The bucket
starts full, so bursts up to `capacity` pass instantly; after that, requests are limited to
`refill_rate` per second.

```python
from revlimiter import TokenBucket

# Bursts up to 10 requests, then a steady 2 requests per second.
bucket = TokenBucket(capacity=10, refill_rate=2.0)

allowed = bucket.allow_request()  # True: consumes 1 token, 9 left
allowed = bucket.allow_request(tokens=3)  # True: consumes 3 tokens, 6 left
remaining = bucket.get_remaining()  # 6 whole tokens

# A request that does not fit is rejected without consuming anything:
too_many = bucket.allow_request(tokens=10)  # False: only 6 available
```

### Leaky bucket

Requests collect in the bucket and leak out at a fixed rate, smoothing bursts into a constant
flow. The bucket starts empty; once `capacity` requests are queued, further requests are
rejected until enough have leaked out.

```python
from revlimiter import LeakyBucket

# Queues up to 5 requests, draining 1 per second.
bucket = LeakyBucket(capacity=5, leak_rate=1.0)

# The bucket starts empty, so the first 5 requests fit immediately:
for _ in range(5):
    assert bucket.allow_request()

allowed = bucket.allow_request()  # False: the bucket is full
too_many = bucket.allow_request(requests=6)  # False: 6 can never fit in capacity 5
remaining = bucket.get_remaining()  # 0 additional requests fit right now
```

## Managing multiple clients

`RateLimitManager` creates one bucket per client ID on demand and always returns the same
bucket for the same ID:

```python
from revlimiter import RateLimitManager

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
```

`algorithm` is `"token-bucket"` or `"leaky-bucket"`; the remaining keyword arguments are the
constructor arguments of the chosen bucket (`capacity` + `refill_rate`, or `capacity` +
`leak_rate`). A missing key raises `InvalidConfigurationError` naming the key and algorithm.

## Configuration reference

| Parameter | Type | Used by | Meaning |
| --- | --- | --- | --- |
| `capacity` | `int` | both | Maximum burst size: tokens held (token bucket) or requests queued (leaky bucket). Must be positive. |
| `refill_rate` | `float` | `TokenBucket` | Tokens added per second. Must be positive. |
| `leak_rate` | `float` | `LeakyBucket` | Requests drained per second. Must be positive. |
| `clock` | `Callable[[], float]` | both | Keyword-only monotonic time source in seconds. Defaults to `time.monotonic`. |

Method semantics:

- `allow_request(tokens=1)` / `allow_request(requests=1)`: the amount must be positive
  (`InvalidConfigurationError` otherwise). Returns `True` and consumes the amount when it
  fits, `False` without consuming anything when it does not.
- `get_remaining() -> int`: for `TokenBucket`, whole tokens available; for `LeakyBucket`,
  additional whole requests that still fit. The fraction is truncated, so the value never
  overstates what `allow_request` would accept.

### Clock injection for tests

Pass a fake clock to make tests deterministic without `time.sleep`:

```python
from revlimiter import TokenBucket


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
```

## Errors

Every error raised by the library inherits from `RevlimiterError`, which itself inherits
`ValueError`, so existing `except ValueError` handlers keep working:

- `InvalidConfigurationError`: non-positive `capacity` or rates, missing configuration keys,
  and zero or negative per-call amounts.
- `UnknownAlgorithmError`: an algorithm name other than `"token-bucket"` or `"leaky-bucket"`.

```python
from revlimiter import (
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
```

## Thread safety

Both buckets guard every state read and write with a per-instance `threading.Lock`, and the
manager locks its client map, so buckets are safe to share across threads in one process. A
bucket never hands out more than its capacity, no matter how many threads race:

```python
from threading import Thread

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
```

## Limitations

- **In-memory and per-process only.** State lives in the running process: it is not shared
  across processes or machines, and it resets on restart. There is no Redis or other
  distributed backend. If you deploy more than one process, each one gets its own independent
  allowance, so the effective global limit is the per-process limit times the process count.
- **`RateLimitManager` grows unbounded.** The client map keeps one bucket per distinct
  `client_id` forever and never evicts. Bound the key space (rate-limit authenticated user
  IDs rather than raw IPs, for example), or accept the memory growth.

## Development

```bash
pip install -e '.[dev]'
pytest
ruff check .
ruff format --check .
python -m build
```

The test suite is deterministic: it injects a fake clock instead of sleeping, and
`tests/test_docs_examples.py` executes every Python snippet in this README so the docs cannot
rot.

## License

MIT License. See [LICENSE](LICENSE) for details.
