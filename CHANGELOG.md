# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and this project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.2.0] - 2026-12-30

### Added
- Typed exception hierarchy rooted at `RevlimiterError` (inherits `ValueError`, so existing
  `except ValueError` handlers keep working): `InvalidConfigurationError` for invalid
  constructor parameters, missing configuration keys, and non-positive per-call amounts, and
  `UnknownAlgorithmError` for unrecognized algorithm names.
- Keyword-only `clock` parameter on `TokenBucket` and `LeakyBucket`, defaulting to
  `time.monotonic`, so tests can inject a deterministic fake clock.
- Thread safety: a per-instance `threading.Lock` guards all state reads and writes on both
  buckets, and the manager's client map is locked so one client ID maps to exactly one bucket.
- `py.typed` marker and the `Typing :: Typed` classifier; the package is typed per PEP 561.
- `revlimiter.__version__` and an `__all__` covering the whole public API.
- `dev` extra with pytest, pytest-cov, ruff, build, and twine.
- Deterministic pytest suite built on an injected `FakeClock` (no wall-clock sleeps),
  covering both algorithms, the manager, thread safety, and error paths.
- `tests/test_docs_examples.py` pins every README `python` fence verbatim and executes the
  pinned constants, so documented snippets cannot rot.
- This CHANGELOG.

### Changed
- `revlimit.py` renamed to `manager.py`; a backwards-compatibility shim keeps
  `from revlimiter.revlimit import RateLimitManager` working.
- Invalid configuration now raises the typed `InvalidConfigurationError` /
  `UnknownAlgorithmError` instead of a bare `ValueError` or a raw `KeyError`.
- Package metadata: author corrected to err0rgod, license wired to the LICENSE file, more
  classifiers and project URLs.
- README rewritten: both algorithms, a configuration reference, the error hierarchy, a
  thread-safety note, and honest limitations.

### Fixed
- Negative per-call amounts no longer corrupt bucket state: `allow_request(tokens=-5)` used
  to add tokens to a `TokenBucket`, and `allow_request(requests=-3)` used to shrink
  `LeakyBucket` storage and free capacity artificially. Zero and negative amounts now raise
  `InvalidConfigurationError`.
- Wall-clock `time.time()` replaced by `time.monotonic()`, so NTP syncs and other clock
  adjustments can no longer corrupt rate accounting.
- A missing configuration key raised a raw `KeyError`; it now raises
  `InvalidConfigurationError` naming the missing key and the algorithm.
- Check-then-act races under threads: concurrent `allow_request` calls could oversubscribe a
  bucket, and concurrent `get_bucket` calls could create two buckets for one client. Both are
  now atomic under locks.
- Unknown algorithm names are rejected at `RateLimitManager` construction instead of on the
  first `get_bucket()` call.

## [0.1.0] - 2026-06-16

### Added
- Initial release: `TokenBucket`, `LeakyBucket`, and `RateLimitManager` with in-memory,
  per-process state.
