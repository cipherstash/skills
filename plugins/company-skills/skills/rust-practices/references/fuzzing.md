# Fuzzing

How to fuzz a function that parses or decodes untrusted input, with cargo-fuzz. This reference targets edition 2024 with a minimum of Rust 1.89. Its example is in the [examples workspace](../examples/Cargo.toml), with libfuzzer-sys 0.4 and cargo-fuzz 0.13.2, the version [checks.md](checks.md) pins.

## What needs a fuzz target

A function that parses or decodes input from outside the process needs a cargo-fuzz target with a committed corpus: a wire format, a token, a file format, a header, or anything a caller or the network controls. It is the Rust check suite's untrusted-input test. CI cannot tell that a target is missing, so code review enforces this rule.

## The fuzz workspace

`cargo fuzz init` makes a `fuzz/` directory beside the crate. Keep it a detached workspace, with its own `[workspace]` table and its own committed `Cargo.lock`, and list `fuzz` under `exclude` in the main workspace. Its manifest:

- sets `cargo-fuzz = true` under `[package.metadata]`, `publish = false`, and the same `edition` and `rust-version` as the crate;
- depends on `libfuzzer-sys` and on the crate under test by path;
- declares each target as a `[[bin]]` with `test = false`, `doc = false` and `bench = false`;
- copies the `[workspace.lints]` baseline from [assets/lints.toml](../assets/lints.toml), and gives the crate `[lints] workspace = true`.

Ignore `fuzz/artifacts/` and `fuzz/coverage/`, which cargo-fuzz writes, as well as `target/`.

## A target

A target takes the raw bytes libFuzzer gives it and calls the function under test. Any result is fine: the target fails only when the code panics, overflows its stack, runs out of memory or hangs. `std::hint::black_box` stops the compiler from treating the unused result as dead code:

From [`fuzz/fuzz_targets/decode_token.rs`](../examples/fuzz/fuzz_targets/decode_token.rs):

```rust
//! Feeds arbitrary bytes to `SealedToken::decode`, which reads tokens from untrusted callers.

#![no_main]

use std::hint::black_box;

use libfuzzer_sys::fuzz_target;
use security::crypto::SealedToken;

fuzz_target!(|data: &[u8]| {
    if let Ok(token) = std::str::from_utf8(data) {
        // Any result is fine. A panic, a hang or running out of memory is a crash, and fails the run.
        let _ = black_box(SealedToken::decode(token));
    }
});
```

Fuzz the public entry point a caller uses, not an internal helper. When the input has structure, such as a message with fields, take a type that derives `arbitrary::Arbitrary` instead of raw bytes.

## The corpus

Commit a seed corpus for each target in `fuzz/corpus/<target>/`: one small file per interesting input, such as a valid token, a short one, and bad encoding. libFuzzer starts from these files, so a few good seeds reach deep code quickly. When a campaign finds a crash, fix it, add the crashing input to the corpus, and add a unit test for it.

## In CI

- Pull request CI replays each target's corpus once, so its inputs are fixed: `cargo +nightly-2026-12-01 fuzz run <target> fuzz/corpus/<target> -- -runs=0`, from the workspace root. cargo-fuzz needs nightly, so it uses the dated nightly in [checks.md](checks.md).
- The suite also formats, lints, and runs cargo-deny and cargo-shear over the `fuzz/` workspace, since its `Cargo.lock` is separate, as [checks.md](checks.md) says.
- Fuzzing campaigns run on a schedule, never in pull request CI: a nightly or weekly job runs each target for a set time, such as `-max_total_time=600`, and keeps what it finds.
