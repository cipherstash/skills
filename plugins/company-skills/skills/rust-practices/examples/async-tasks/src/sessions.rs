use std::collections::HashMap;
use std::sync::{Mutex, PoisonError};

use tokio::sync::mpsc::Sender;
use tokio::sync::mpsc::error::SendError;

/// Counts the requests each session makes. Tasks share it through an `Arc`.
#[derive(Debug, Default)]
pub struct Sessions {
    counts: Mutex<HashMap<String, u64>>,
}

impl Sessions {
    /// Counts a request for `session`, then sends the new count to `audit`.
    ///
    /// # Errors
    ///
    /// Returns the count back in a [`SendError`] when the audit channel is closed.
    pub async fn record(&self, session: &str, audit: &Sender<u64>) -> Result<(), SendError<u64>> {
        let count = {
            // A poisoned lock still holds valid counts, so take them.
            let mut counts = self.counts.lock().unwrap_or_else(PoisonError::into_inner);
            let count = counts.entry(session.to_owned()).or_default();
            *count += 1;
            *count
        }; // The guard drops here, before the `.await`.
        audit.send(count).await
    }
}

#[cfg(test)]
mod given_two_sessions {
    use super::*;

    #[tokio::test]
    async fn counts_each_session_apart() {
        let sessions = Sessions::default();
        let (audit, mut counts) = tokio::sync::mpsc::channel(4);

        for session in ["a", "a", "b"] {
            sessions
                .record(session, &audit)
                .await
                .expect("the channel should be open");
        }

        let mut received = Vec::new();
        counts.recv_many(&mut received, 4).await;
        assert_eq!(received, [1, 2, 1], "each session should count from 1");
    }
}
