# Step: performance

Area 8, medium priority. Read this, and rust-practices' `references/performance.md`, before reviewing the change for obvious inefficiencies. The practices reference holds the rules, cited by Microsoft's Pragmatic Rust Guidelines IDs (M-*). This file says what to look for, what evidence shows it, and what is not a finding. The step finds defects by reading the code. The review compiles nothing, so it runs no benchmark and no profiler: a claim about speed rests on reading, or on a benchmark result the change or CI publishes.

## Contents

- [What to report](#what-to-report)
- [Hot paths](#hot-paths)
- [Evidence](#evidence)
- [Severity](#severity)
- [Not a finding](#not-a-finding)

## What to report

Report an obvious inefficiency the change adds, where the fix is plain and costs nothing in clarity:

- **A needless `.clone()`**, `.to_owned()`, `.to_string()`, or `.to_vec()`, where a borrow would do, such as cloning a whole collection to iterate it, or an owned `String` passed to a function that only reads it.
- **An allocation in a hot loop**: a `Vec`, `String`, `format!`, or `collect()` built on every pass when it could be built once and cleared, or not built at all, such as splitting a line into a `Vec<String>` to read its first field.
- **A collection grown one item at a time** when its size is known, where `Vec::with_capacity` or `reserve` was needed.
- **Repeated work**: a lookup, a regex compile, or a parse done inside a loop when its input does not change.
- **The wrong structure**: a linear search in a loop over the same `Vec`, where a `HashMap` or `HashSet` was needed, or `Vec<Box<T>>` where `Vec<T>` would do.
- **Async throughput**: polling in a loop that finds nothing to do, waking a task for one item at a time, or a long CPU-bound task with no yield point (M-THROUGHPUT, M-YIELD-POINTS).
- **A library that sets the global allocator**, which belongs to the application (M-MIMALLOC-APPS).

## Hot paths

A loop over input of any size, a function called per request or per record, and a function a loop calls are hot. Name the loop and what grows with the input. Code that runs once, such as setup or `main`'s argument parsing, is not hot.

## Evidence

Quote the line that allocates or clones and the loop around it. CI's clippy result on the head commit is evidence for lints in clippy's `perf` group, such as `unnecessary_to_owned` or `redundant_clone` when the crate turns it on: quote the lint, its file and line, and the run. A benchmark result the change or CI publishes is evidence for a regression it shows. Never claim a slowdown in numbers the review did not see.

## Severity

- `major`: an inefficiency that grows faster than the input on a path input reaches, such as quadratic work in a request handler, or a library that sets the global allocator.
- `minor`: everything else in this area, such as a needless clone or an allocation per pass of a loop.

## Not a finding

- A clone the code needs for a second owner, or a cheap clone of an `Arc` or a `Copy` type.
- An allocation outside a loop, or in a loop over a small, fixed set.
- A speed-up with no benchmark, offered as a fix: rust-practices says to measure first. The review reports only obvious waste.
- `unsafe` code added for speed with no benchmark: report it under unsafe and FFI.
