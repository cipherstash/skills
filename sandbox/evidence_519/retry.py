"""Retry with exponential backoff, used only as a review fixture."""

import random
import time

MAX_DELAY = 5.0


def compute_backoff_delay(attempt: int, base: float = 0.1) -> float:
    """Return the delay before retry number `attempt`, capped at MAX_DELAY."""
    if attempt < 0:
        raise ValueError("attempt must be zero or more")
    if base < 0:
        raise ValueError("base must be zero or more")
    delay = min(base * 2 ** attempt, MAX_DELAY)
    return delay + random.uniform(0, base)


def retry(call, attempts: int = 5, base: float = 0.1):
    """Call `call` until it succeeds or `attempts` calls have failed."""
    for attempt in range(attempts):
        try:
            return call()
        except Exception:
            if attempt == attempts - 1:
                raise
            time.sleep(compute_backoff_delay(attempt, base))
