---
name: rust-practices
description: "Applies CipherStash conventions for writing Rust: errors, library and SDK API design, rustdoc, ownership and traits, async code on tokio, unsafe code and FFI, secrets and cryptography, encoding key material, tests (nextest, given_* scenarios, mocktail, paused time, stress and napi-rs tests), fuzzing, dependencies, performance, and the Rust check suite. Use when writing or changing Rust code, its tests, or its build and CI files (.rs files, Cargo.toml, Cargo.lock, deny.toml, .config/nextest.toml, rust-toolchain.toml, .cargo/config.toml, a fuzz target, or a CI step that runs cargo), such as adding an error type, a public type, builder or trait, a tokio task, an unsafe block or extern C function, code that encrypts, hashes or handles keys, tokens or passwords, a log line that may hold a secret, a test or mock server, or a dependency. Defers vitaminc APIs to the vitaminc skill. Does not apply to other languages, or to reviewing a Rust change."
---

# Rust practices

Rules for writing Rust. Apply them to every such change, and read the reference for each area the change touches before writing code in it.

## Rules

### General

- The rules target edition 2024 with a minimum of Rust 1.89. Read the crate's `edition` and `rust-version` before using a feature that needs a newer one.
- If the repository's own guidance differs from these rules, follow the repository. Say that you did.
- The Rust check suite in [references/checks.md](references/checks.md) lists the checks CI runs on every pull request. Before calling a change done, run any suite tool that helps you get it right. CI is the gate.
- Start a workspace's lints from the `[workspace.lints]` baseline in [assets/lints.toml](assets/lints.toml), and give each crate `[lints] workspace = true`. A crate that handles secrets also takes the attribute block in that file.
- Start `deny.toml` from [assets/deny.toml](assets/deny.toml).
- Lift a lint for one module or item only, with `#[expect(lint, reason = "...")]`, never for a whole crate. The one exception is the secrets attribute block's `#![cfg_attr(test, allow(...))]` lines, which lift four lints for the whole crate in test builds only.

### Errors and APIs

- A library returns a `thiserror` enum marked `#[non_exhaustive]`, never `anyhow::Error`, `Box<dyn Error>` or a string, in a public signature. An application may return `anyhow::Result`, with context.
- When wrapping a library I/O error, put `#[from] std::io::Error` in a variant and propagate with `?`. An application can attach the file path when it handles the error. Write lower-case messages with no full stop. A domain lookup that returns no record includes the public ID in its missing-record variant. Keep secrets out of errors.
- When adding an error variant, update the affected functions’ `# Errors` sections and add a test that calls the failing path and checks the variant and its public fields.
- At a cryptographic or authentication boundary, such as decrypting or verifying a token, return one opaque error, as Secrets and cryptography below says. Separate causes there are an oracle.
- Library code never panics: no `unwrap()`, `expect()`, `panic!()`, `todo!()` or `unimplemented!()`. Return a `Result`.
- Give a type with more than two settings a builder. A required setting is part of the builder's type, and `build()` returns `Result<T, BuilderError>`.
- Wrap domain identifiers in newtypes. Take `&str` and `&[T]`, not `&String` and `&Vec<T>`. Never slice a string at a byte offset that can fall inside a character.
- Every public item has a doc comment. A fallible function has an `# Errors` section, and every doc example runs as a doctest.

### Async, unsafe code and FFI

- Never block an async worker: blocking and CPU-bound work goes to `spawn_blocking` or a dedicated pool. Prefer `std::sync::Mutex`, and never hold its guard across an `.await`.
- Use `unsafe` only for a new abstraction, a measured speed-up, or FFI. Allow `unsafe_code` per module with `#[expect(unsafe_code, reason = "...")]`, put a `// SAFETY:` comment on every `unsafe` block, and check the pull request workflow. If it lacks a Miri gate for the crate, add one in the same change using [references/checks.md](references/checks.md).

### Secrets and cryptography

- Hold secrets in vitaminc's `Protected<T>` inside a newtype with a redacted `Debug`, and never expose the raw value through `AsRef` or `Deref`. For comparison, use `Equatable` around the protected value so both keys stay protected. Check its API in the vitaminc skill or the installed version’s documentation, locally or on docs.rs. If neither is available, report the missing documentation before writing calls.
- Use vitaminc for encryption, keyed hashing and secret randomness, with a context on every ciphertext. For stored ciphertext, read the destination schema and bind the context to the actual field and record ID. Store credentials only as Argon2id hashes.
- Return one opaque error at a crypto boundary. Encode secret bytes in constant time, and zeroize the encoded text and every buffer.
- Never log a secret: `#[instrument(skip_all)]` on functions that take one.

### Tests and dependencies

- Run tests with nextest and doctests with `cargo test --doc`. Name tests `given_<scenario>::<expectation>`, give every assertion a message, and generate test data rather than hard-coding it.
- Mock HTTP with a mocktail server per test, and pause tokio's clock in tests of timers. When database tests collide on a shared row, generate independent IDs and data per test. Use a nextest group when tests must share a resource. Never add `serial_test`.
- A function that parses untrusted input gets a cargo-fuzz target with a committed corpus.
- Add a dependency only when it earns its place, and update dependencies one at a time.

## References

Read the reference for each area the change touches. Each one states the edition and minimum Rust version it targets. Its examples are quoted from the [examples workspace](examples/Cargo.toml), where CI builds, lints and tests them.

| Read | When the change involves |
| --- | --- |
| [references/errors.md](references/errors.md) | Error types, `Result` and `Option`, `thiserror` and `#[from]`, `anyhow` and context, panics, `unwrap` and `expect`, a builder's `build()` error |
| [references/api-design.md](references/api-design.md) | A library's public API: names, builders, newtypes, derives, `#[non_exhaustive]`, `#[must_use]`, signatures, re-exports and crate layout, Cargo features |
| [references/documentation.md](references/documentation.md) | Doc comments, `# Errors`, `# Panics` and `# Examples` sections, doctests, crate and module docs, `missing_docs` |
| [references/ownership-and-traits.md](references/ownership-and-traits.md) | Borrowed parameters, string slicing, cloning, `Arc` and `Cow`, lifetimes, standard traits, trait design, sealed traits, iterators |
| [references/async.md](references/async.md) | tokio, tasks and `JoinHandle`s, `select!` and cancellation, blocking or CPU-bound work, `Mutex` and other locks in async code, channels, timeouts, async traits |
| [references/unsafe-and-ffi.md](references/unsafe-and-ffi.md) | `unsafe` blocks, functions, traits or impls, raw pointers, `extern "C"` and `#[unsafe(no_mangle)]`, C strings, SAFETY comments, allowing `unsafe_code`, Miri, `Pin` and self-referential types |
| [references/security-secrets.md](references/security-secrets.md) | A type that holds a key, token, password or other secret, vitaminc's `Protected`, redacted `Debug`, the secrets lint block, logging and `#[instrument]` |
| [references/security-crypto.md](references/security-crypto.md) | Choosing a crypto library, encryption and AAD contexts, keyed and structured hashes, errors at a crypto boundary, password hashing, JWTs, randomness |
| [references/serialization.md](references/serialization.md) | `Serialize` or `Deserialize` for key material, hex or base64 of secret bytes, `serdect`, `base16ct` and `base64ct`, zeroizing buffers |
| [references/testing.md](references/testing.md) | Writing or running tests, nextest and test groups, `serial_test`, test names and `given_*` modules, assertion messages, `fake` and test data, coverage, property tests |
| [references/testing-mocks.md](references/testing-mocks.md) | Testing an HTTP client with mocktail, swapping mocks during a test, `start_paused` and tests of timers or polling |
| [references/stress-testing.md](references/stress-testing.md) | Tests of concurrency properties, such as a single fetch or a limit on requests in flight, multi-threaded test runtimes |
| [references/napi-testing.md](references/napi-testing.md) | A crate that exposes Rust to JavaScript through napi-rs: error codes, one-shot handles, mock servers behind `test-utils` |
| [references/fuzzing.md](references/fuzzing.md) | A function that parses or decodes untrusted input, cargo-fuzz targets, the `fuzz/` workspace and its corpus |
| [references/dependencies.md](references/dependencies.md) | Adding, updating or removing a dependency, `[workspace.dependencies]`, `deny.toml`, cargo-deny and cargo-shear findings, `rust-version` and semver |
| [references/performance.md](references/performance.md) | Making code faster, benchmarks and profiling, allocation in hot paths, yield points in long tasks, release build settings |
| [references/checks.md](references/checks.md) | The checks CI runs on every pull request: rustfmt, clippy, nextest, doctests, cargo-llvm-cov, rustdoc, cargo-deny, cargo-shear, semgrep, the fuzz corpus replay, the conditional checks, their pinned versions and toolchains, and the files that run code during a check |
