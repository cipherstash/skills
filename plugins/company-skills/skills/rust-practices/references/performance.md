# Performance

How to find and fix slow Rust code. This reference targets edition 2024 with a minimum of Rust 1.89. It adapts the performance rules of Microsoft's Pragmatic Rust Guidelines, cited by their M-* IDs, and has no code examples: benchmarks are advice, not a check of the Rust check suite.

## Measure first

- Find the hot path early, profile it, and write a benchmark for it before you change it (Microsoft M-HOTPATH). Change code for speed only when a profile or benchmark shows the gain, and keep the benchmark so the gain stays.
- Benchmark with `criterion`, or the `divan` crate, in `benches/`, with `harness = false`. Wrap inputs and results in `std::hint::black_box` so the compiler cannot remove the work being measured.
- Profile a release build with debug symbols (`[profile.release] debug = true`), using `cargo flamegraph`, `perf` or `samply`.
- Compare against a baseline from the same machine. Numbers from a laptop and from CI do not compare.
- A measured speed-up is one of the three reasons that allow `unsafe` code, as [unsafe-and-ffi.md](unsafe-and-ffi.md) says. Without a benchmark that shows it, keep the safe code.

## Throughput

- Optimise for throughput: do useful work in batches, and avoid empty cycles, such as polling in a loop that finds nothing to do or waking a task for one item at a time (Microsoft M-THROUGHPUT).
- A long-running async task that does CPU work yields to the runtime at regular points, such as every few hundred items, with `tokio::task::yield_now().await`, so other tasks are not starved (Microsoft M-YIELD-POINTS). Long CPU-bound work moves off the async workers, as [async.md](async.md) says.

## Allocation

- Reuse buffers in a hot loop: `clear()` a `Vec` or `String` and fill it again, instead of building a new one each time.
- Size a collection up front with `Vec::with_capacity` or `reserve` when you know how many items it will hold.
- Borrow instead of cloning, as [ownership-and-traits.md](ownership-and-traits.md) says. Return `Cow<'_, str>` when the input usually comes back unchanged.
- An application may use the `mimalloc` allocator for a free gain in allocation-heavy code (Microsoft M-MIMALLOC-APPS). A library never sets the global allocator.

## Data and iteration

- Prefer iterators to index loops. They skip bounds checks the compiler cannot prove away, and they never go out of bounds.
- Keep the data a hot loop reads together, in a `Vec` of plain structs or several `Vec`s of fields, rather than behind pointers such as `Vec<Box<T>>`.
- Use `HashMap` with the default hasher for input that callers control: it resists hash-flooding. Use a faster hasher, such as `foldhash` or `rustc-hash`, only for keys an attacker cannot choose.

## Build settings

- Measure only release builds. A debug build can be ten times slower or more, and its profile is not the release one.
- Try `lto = "thin"` and `codegen-units = 1` in `[profile.release]` for a binary, and keep them only if a benchmark shows they help.
