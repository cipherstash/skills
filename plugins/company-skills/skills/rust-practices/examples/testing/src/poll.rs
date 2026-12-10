//! A poll loop, tested with tokio's clock paused.

use std::time::Duration;

use tokio::time::MissedTickBehavior;

/// Calls `check` at once, then every `interval`, until it returns a value.
///
/// A check slower than `interval` delays the next one: the checks it overran do not run back to back.
pub async fn poll_until<T, F, Fut>(interval: Duration, mut check: F) -> T
where
    F: FnMut() -> Fut,
    Fut: Future<Output = Option<T>>,
{
    let mut ticker = tokio::time::interval(interval);
    // The default, `Burst`, runs every missed tick at once, which trips a rate limit such as OAuth's `slow_down`.
    ticker.set_missed_tick_behavior(MissedTickBehavior::Delay);
    loop {
        ticker.tick().await;
        if let Some(value) = check().await {
            return value;
        }
    }
}

#[cfg(test)]
mod given_a_polling_interval {
    use tokio::time::Instant;

    use super::*;

    #[tokio::test(start_paused = true)]
    async fn returns_on_the_third_check() {
        let start = Instant::now();
        let mut checks = 0;

        let token = poll_until(Duration::from_secs(5), || {
            checks += 1;
            let ready = checks == 3;
            async move { ready.then_some("token") }
        })
        .await;

        assert_eq!(token, "token", "the poll should return the check's value");
        assert_eq!(
            start.elapsed(),
            Duration::from_secs(10),
            "the third check should come two intervals in"
        );
    }

    #[tokio::test(start_paused = true)]
    async fn waits_an_interval_after_a_slow_check() {
        let start = Instant::now();
        let mut checks = 0;

        let token = poll_until(Duration::from_secs(5), || {
            checks += 1;
            let slow = checks == 1;
            let ready = checks == 3;
            async move {
                if slow {
                    tokio::time::sleep(Duration::from_secs(20)).await;
                }
                ready.then_some("token")
            }
        })
        .await;

        assert_eq!(token, "token", "the poll should return the check's value");
        assert_eq!(
            start.elapsed(),
            Duration::from_secs(25),
            "the checks after a slow one should still come an interval apart"
        );
    }
}
