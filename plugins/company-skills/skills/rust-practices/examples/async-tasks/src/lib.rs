//! A task that stops when it is cancelled, and a lock that is not held across `.await`.

mod sessions;

use std::time::Duration;

pub use tokio::sync::mpsc::{Sender, error::SendError};
pub use tokio_util::sync::CancellationToken;

pub use sessions::Sessions;

/// Ticks every `period` until `token` is cancelled, then returns how many ticks ran.
pub async fn run_until_cancelled(token: CancellationToken, period: Duration) -> u64 {
    let mut ticks = 0;
    let mut interval = tokio::time::interval(period);
    loop {
        tokio::select! {
            // Polled first, so a cancel wins when a tick is ready at the same time.
            biased;
            () = token.cancelled() => return ticks,
            _ = interval.tick() => ticks += 1,
        }
    }
}

#[cfg(test)]
mod given_a_cancelled_worker {
    use super::*;

    #[tokio::test(start_paused = true)]
    async fn stops_when_cancelled() {
        let token = CancellationToken::new();
        let worker = tokio::spawn(run_until_cancelled(token.clone(), Duration::from_secs(1)));

        tokio::time::sleep(Duration::from_millis(2500)).await;
        token.cancel();

        let ticks = worker.await.expect("the worker should not panic");
        assert_eq!(
            ticks, 3,
            "the ticks at 0, 1 and 2 seconds should run before the cancel"
        );
    }
}
