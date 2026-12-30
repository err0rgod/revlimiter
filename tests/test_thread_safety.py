"""Thread-safety smoke tests asserting exact admission counts under concurrency."""

import threading

from revlimiter import LeakyBucket, RateLimitManager, TokenBucket

THREADS = 8
ATTEMPTS_PER_THREAD = 100


def _hammer(bucket: TokenBucket | LeakyBucket, threads: int, attempts: int) -> int:
    """Hammer a bucket from many threads and return how many requests were allowed.

    A barrier releases every worker at the same moment to maximize contention.
    The clock stays frozen for the whole run, so no refill or leak can occur
    and the allowed count must equal the bucket capacity exactly.

    Args:
        bucket (TokenBucket | LeakyBucket): The bucket to hammer.
        threads (int): Number of worker threads.
        attempts (int): Attempts per worker thread.

    Returns:
        int: Total number of allowed requests across all threads.
    """
    barrier = threading.Barrier(threads)
    allowed = 0
    allowed_lock = threading.Lock()

    def worker() -> None:
        nonlocal allowed
        barrier.wait()
        local_allowed = 0
        for _ in range(attempts):
            if bucket.allow_request():
                local_allowed += 1
        with allowed_lock:
            allowed += local_allowed

    workers = [threading.Thread(target=worker) for _ in range(threads)]
    for worker_thread in workers:
        worker_thread.start()
    for worker_thread in workers:
        worker_thread.join()
    return allowed


def test_token_bucket_admits_exactly_capacity_under_concurrency(fake_clock) -> None:
    capacity = 50
    bucket = TokenBucket(capacity=capacity, refill_rate=1.0, clock=fake_clock.now)
    # THREADS * ATTEMPTS_PER_THREAD (800) attempts far exceed capacity (50).
    allowed = _hammer(bucket, THREADS, ATTEMPTS_PER_THREAD)
    assert allowed == capacity
    assert not bucket.allow_request()
    assert bucket.get_remaining() == 0


def test_leaky_bucket_admits_exactly_capacity_under_concurrency(fake_clock) -> None:
    capacity = 30
    bucket = LeakyBucket(capacity=capacity, leak_rate=1.0, clock=fake_clock.now)
    allowed = _hammer(bucket, THREADS, ATTEMPTS_PER_THREAD)
    assert allowed == capacity
    assert not bucket.allow_request()
    assert bucket.get_remaining() == 0


def test_manager_get_bucket_returns_one_instance_under_concurrency() -> None:
    manager = RateLimitManager("token-bucket", capacity=10, refill_rate=1.0)
    thread_count = THREADS * 2
    barrier = threading.Barrier(thread_count)
    results: list[TokenBucket] = []
    results_lock = threading.Lock()

    def worker() -> None:
        barrier.wait()
        bucket = manager.get_bucket("same-client")
        with results_lock:
            results.append(bucket)

    workers = [threading.Thread(target=worker) for _ in range(thread_count)]
    for worker_thread in workers:
        worker_thread.start()
    for worker_thread in workers:
        worker_thread.join()

    assert len(results) == thread_count
    assert len({id(bucket) for bucket in results}) == 1
    assert all(bucket is results[0] for bucket in results)
