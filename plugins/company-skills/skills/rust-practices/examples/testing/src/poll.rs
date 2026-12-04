//! A poll loop, tested with tokio's clock paused.

use std::time::Duration;

/// Calls `check` at once, then every `interval`, until it returns a value.
pub async fn poll_until<T, F, Fut>(interval: Duration, mut check: F) -> T
where
    F: FnMut() -> Fut,
    Fut: Future<Output = Option<T>>,
{
    let mut ticker = tokio::time::interval(interval);
    loop {
        ticker.tick().await;
        if let Some(value) = check().await {
            return value;
        }
    }
}

#[cfg(test)]
mod tests {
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
}
