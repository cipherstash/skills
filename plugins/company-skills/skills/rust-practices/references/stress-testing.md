# Stress tests

How to test concurrency properties, such as a fetch that runs once however many callers ask, or a limit on requests in flight. This reference targets edition 2024 with a minimum of Rust 1.89. Its example is in the [examples workspace](../examples/Cargo.toml), with tokio 1. The names and assertion rules in [testing.md](testing.md) apply here.

## Where they go

Put concurrency tests in a `stress_tests` module of their own, so they can be run or grouped apart, such as in a nextest test group with fewer threads. Run them on a multi-threaded runtime, `#[tokio::test(flavor = "multi_thread", worker_threads = 4)]`, so the callers really run at the same time. The default test runtime has one thread.

## Count what is in flight

A `CountingState` counts calls with atomics: the total, how many are in flight now, and the most that were ever in flight. Clones share the counters, so the code under test and the test read the same numbers:

From [`testing/src/stress_tests.rs`](../examples/testing/src/stress_tests.rs):

```rust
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
```

`enter` records the peak with `fetch_max`, from the count before this call plus one. Each call to `enter` has a matching `exit`.

## The test

Start many callers at once with `tokio::spawn`, make the shared work slow enough that they overlap, await every handle, then check the counts:

From [`testing/src/stress_tests.rs`](../examples/testing/src/stress_tests.rs):

```rust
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
```

- Await every `JoinHandle` and check its result, so a task that panicked fails the test.
- Assert on the counts that state the property, such as `total() == 1` for a single fetch and `peak() == 1` for one in flight.
- To test a client's behaviour against a slow server, run a real Axum server on `127.0.0.1:0` whose handler calls `enter`, sleeps, then calls `exit`. mocktail cannot add latency to a response.
- Keep the delay short, in milliseconds. These tests use real time, not paused time.
