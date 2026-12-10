//! Concurrency tests of the token cache, on a multi-threaded runtime.

use std::sync::Arc;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::time::Duration;

use crate::{Token, TokenCache};

/// Counts fetches: how many are in flight now, the most ever in flight, and the total.
#[derive(Debug, Clone, Default)]
struct CountingState {
    total: Arc<AtomicUsize>,
    current: Arc<AtomicUsize>,
    peak: Arc<AtomicUsize>,
}

impl CountingState {
    fn enter(&self) {
        self.total.fetch_add(1, Ordering::SeqCst);
        let previous = self.current.fetch_add(1, Ordering::SeqCst);
        self.peak.fetch_max(previous + 1, Ordering::SeqCst);
    }

    fn exit(&self) {
        self.current.fetch_sub(1, Ordering::SeqCst);
    }

    fn total(&self) -> usize {
        self.total.load(Ordering::SeqCst)
    }

    fn peak(&self) -> usize {
        self.peak.load(Ordering::SeqCst)
    }
}

const CONCURRENCY: usize = 50;

mod given_fifty_concurrent_callers {
    use super::*;

    #[tokio::test(flavor = "multi_thread", worker_threads = 4)]
    async fn fetches_once_for_many_concurrent_callers() {
        let counting = CountingState::default();
        let fetch_counting = counting.clone();
        let cache = Arc::new(TokenCache::new(move || {
            let counting = fetch_counting.clone();
            async move {
                counting.enter();
                // A slow fetch, so the callers overlap.
                tokio::time::sleep(Duration::from_millis(50)).await;
                counting.exit();
                Ok(Token::new("shared".to_owned()))
            }
        }));

        let handles: Vec<_> = (0..CONCURRENCY)
            .map(|_| {
                let cache = Arc::clone(&cache);
                tokio::spawn(
                    async move { cache.get().await.map(|token| token.expose().to_owned()) },
                )
            })
            .collect();
        for handle in handles {
            let token = handle
                .await
                .expect("the task should not panic")
                .expect("the fetch should succeed");
            assert_eq!(token, "shared", "every caller should get the same token");
        }

        assert_eq!(counting.total(), 1, "only one fetch should be made");
        assert_eq!(
            counting.peak(),
            1,
            "at most one fetch should be in flight at a time"
        );
    }
}
