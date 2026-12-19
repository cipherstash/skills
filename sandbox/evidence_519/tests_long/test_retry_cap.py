from sandbox.evidence_519.retry import MAX_DELAY, compute_backoff_delay


def test_long_retry_is_capped():
    # Attempt 20 would wait 0.1 * 2**20 seconds without the cap.
    assert compute_backoff_delay(20, base=0.1) <= MAX_DELAY + 0.1
