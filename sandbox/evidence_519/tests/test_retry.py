import pytest

from sandbox.evidence_519.retry import compute_backoff_delay


@pytest.mark.parametrize("attempt", [0, 1, 2, 3])
def test_short_retries_grow(attempt):
    delay = compute_backoff_delay(attempt, base=0.1)
    assert 0.1 * 2 ** attempt <= delay <= 0.1 * 2 ** attempt + 0.1


def test_negative_attempt_rejected():
    with pytest.raises(ValueError):
        compute_backoff_delay(-1)
