# Step: concurrency and async

Area 6, medium priority. Read this, and rust-practices' `references/async.md`, before reviewing the change's threads, tasks, locks, and channels. The practices reference holds the rules and working examples. This file says what to look for in a change, what evidence shows it, and what is not a finding. The step finds defects by reading the code. The review compiles nothing, so it never runs clippy or the tests: it quotes CI's results on the head commit as evidence.

## Contents

- [Locks held across an await](#locks-held-across-an-await)
- [Blocking the async workers](#blocking-the-async-workers)
- [Tasks with no way to stop](#tasks-with-no-way-to-stop)
- [Other concurrency defects](#other-concurrency-defects)
- [Evidence](#evidence)
- [Severity](#severity)
- [Not a finding](#not-a-finding)

## Locks held across an await

Look for a guard from `std::sync::Mutex` or `RwLock` that is still alive at an `.await`: taken with `let guard = ...lock()` in a scope that then awaits. The future is then not `Send`, or, on a single-threaded runtime, another task that takes the same lock blocks the thread for good. Look also for a `tokio::sync::Mutex` guard held across a slow `.await`, such as a network call, which makes every other task wait for it. Name the lock, the line that takes it, and the `.await` it is held across. The fix is a block that ends before the `.await`, as rust-practices' `references/async.md` shows, or `tokio::sync::Mutex` when the lock must be held. Never holding a lock while calling code you do not control, such as a callback, is the same rule.

## Blocking the async workers

In an `async fn` or a task, look for work that stops the worker thread: `std::fs`, `std::thread::sleep`, a synchronous client or database driver, a blocking `recv()`, and CPU-bound work such as hashing a password, compression, or a long parse. Every other task on that thread waits for it. The fix is `tokio::task::spawn_blocking` for blocking I/O and short CPU-bound work, or a dedicated pool such as `rayon` for long work. Moving CPU-bound work into `tokio::spawn` is not a fix: it runs on the same workers. A library that calls `block_on` or starts its own runtime is the same finding.

## Tasks with no way to stop

Look for a thread or task the change spawns, with `tokio::spawn`, `std::thread::spawn`, or `JoinSet::spawn`, that has no way to stop: a loop with no exit, no `CancellationToken`, no closed channel or shutdown signal it checks, and a `JoinHandle` that is dropped. Nobody can then stop it on shutdown, a panic inside it is lost, and each call that spawns one adds another that runs until the process exits. Name the spawn, the loop, and what would stop it. The fix is a cancellation token or shutdown channel checked in the loop, and a kept `JoinHandle` that the owner awaits, as rust-practices' `references/async.md` shows.

## Other concurrency defects

- A `select!` branch that is not cancel-safe, holding half-finished work that is lost when another branch wins.
- An unbounded channel or queue fed by input, which grows with a slow consumer.
- A call to a network service with no timeout.
- A data race through `unsafe`, `static mut`, or a hand-written `Send` or `Sync`: report it under unsafe and FFI.
- Two locks taken in different orders on two paths, which can deadlock.
- A `std::sync::Mutex` poisoned by a panic and then `.unwrap()`ed, so one panic becomes many.

## Evidence

Quote the lines that take the lock, spawn the task, or block, and the path to the `.await` or the loop. CI's clippy result on the head commit shows a `std::sync` guard held across an `.await` with `await_holding_lock`, which is on by default: quote the lint, its file and line, and the run. CI's test result shows a deadlock as a test that timed out. When CI has no result, the finding rests on reading, and the report says so.

## Severity

- `critical`: a deadlock or a lost write in a service's common path, shown by the code.
- `major`: a lock across an `.await`, blocking work on the async workers, or a spawned task with no way to stop, each with the path that reaches it.
- `minor`: a broken rule with no demonstrated consequence, such as an unbounded channel fed only by the program itself.

## Not a finding

- A `std::sync::Mutex` in async code whose guard is dropped before every `.await`.
- A detached task that runs for the life of the program by design, such as a signal handler in `main`, where the program has no shutdown to wait for.
- Blocking work in a function that only `spawn_blocking` or a thread outside the runtime calls.
- Concurrency in code the change neither adds nor makes reachable.
