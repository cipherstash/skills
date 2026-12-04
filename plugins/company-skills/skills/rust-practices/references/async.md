# Async

How to write async Rust on tokio: tasks, cancellation, blocking work, locks and traits. This reference targets edition 2024 with a minimum of Rust 1.89. Its examples are in the [examples workspace](../examples/Cargo.toml), with tokio 1 and tokio-util 0.7.

## The runtime

Use tokio. A library is not runtime-agnostic unless it needs to be. A library never starts a runtime of its own and never calls `block_on`: it is async all the way, and the application owns the runtime. Make every timeout and retry count configurable, never fixed in the code. Use `reqwest` for HTTP.

## Cancellation with select!

`tokio::select!` waits on several futures and drops the ones that lose. Use it to stop a loop when a `CancellationToken` from tokio-util is cancelled. Put `biased;` first when one branch must win a tie, such as the cancel:

From [`async-tasks/src/lib.rs`](../examples/async-tasks/src/lib.rs):

```rust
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
```

The application cancels the token on shutdown, then awaits the task so it can finish its work. A `JoinHandle`'s error means the task panicked or was aborted, so return it, never `.unwrap()` it:

From [`async-tasks/src/main.rs`](../examples/async-tasks/src/main.rs):

```rust
#[tokio::main]
async fn main() -> anyhow::Result<()> {
    let token = CancellationToken::new();
    let worker = tokio::spawn(run_until_cancelled(token.clone(), Duration::from_secs(1)));

    tokio::signal::ctrl_c()
        .await
        .context("failed to listen for Ctrl-C")?;
    token.cancel();
    worker.await.context("the worker panicked")?;
    Ok(())
}
```

A branch of `select!` that loses is dropped where it last awaited. Make each one cancel-safe: do not hold half-finished work, such as bytes read but not handled, in a future that `select!` may drop. tokio's docs say which of its methods are cancel-safe.

## Blocking and CPU-bound work

Never block an async worker thread. A blocking call, such as `std::fs`, `std::thread::sleep` or a synchronous client, stops every task on that thread. So does CPU-bound work, such as hashing, compression or a long parse.

- Run blocking I/O and short CPU-bound work in `tokio::task::spawn_blocking`.
- Run long or constant CPU-bound work on a dedicated pool, such as `rayon`, and send the result back over a channel.
- Never move CPU-bound work into `tokio::spawn`: a spawned task runs on the same async workers, so it blocks them just the same.

## Locks

Use `std::sync::Mutex` for data that tasks share, unless the lock is held across an `.await`. It is faster than `tokio::sync::Mutex`, and tokio's documentation recommends it. Take the lock in a block that ends before the next `.await`, so the guard is dropped first:

From [`async-tasks/src/sessions.rs`](../examples/async-tasks/src/sessions.rs):

```rust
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
```

- Use `tokio::sync::Mutex` only when the lock must be held across an `.await`, such as around a connection that is used for a whole request.
- clippy's `await_holding_lock` reports a `std::sync` guard held across an `.await`.
- Never hold a lock while you call code you do not control, such as a callback.
- Use `tokio::sync` for what only async code has: `mpsc`, `oneshot`, `watch`, `broadcast`, `Semaphore` and `Notify`.

## Tasks

- Keep each `JoinHandle` and await it, or use a `JoinSet` for a group of tasks, so a panic or error is not lost. A task that is spawned and forgotten fails silently.
- Bound every channel and queue. An unbounded channel turns slow consumers into unbounded memory.
- Put a timeout on every call to a network service with `tokio::time::timeout`.
- A future that holds another future that is not `Unpin`, such as `tokio::time::Sleep`, stores it as `Pin<Box<Sleep>>` and polls it through `as_mut()`. `Pin::new` works only on `Unpin` types. [unsafe-and-ffi.md](unsafe-and-ffi.md) has the rules for pinning.

## Async traits

Write `async fn` in a trait directly. It is stable since Rust 1.75, so the `async-trait` crate is no longer needed for new code. A public trait whose futures must be `Send` declares it, by writing the method as `fn call(&self) -> impl Future<Output = T> + Send`, since a caller cannot add the bound later. Keep the `async-trait` crate only where code needs `dyn Trait` for an async trait.
