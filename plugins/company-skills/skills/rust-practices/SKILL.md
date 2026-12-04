---
name: rust-practices
description: "Applies CipherStash conventions for writing Rust: error handling, unsafe code and FFI, the workspace lint baseline, cargo-deny configuration, and the Rust check suite. Use when writing or changing Rust code or its build and CI files (.rs files, Cargo.toml, Cargo.lock, deny.toml, rust-toolchain.toml, .cargo/config.toml, or a CI step that runs cargo), such as adding an error type, a function that returns Result, anyhow context in an application, an unsafe block, an extern C function or other FFI, Pin, a lint setting, or a check suite step. Does not apply to other languages, or to reviewing a Rust change. Library API design, secrets and cryptography, and tests stay with rust-sdk-dx, rust-security and rust-testing."
user-invocable: false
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

### Errors

- A library returns a `thiserror` enum marked `#[non_exhaustive]`, never `anyhow::Error`, `Box<dyn Error>` or a string, in a public signature.
- Wrap an upstream error with `#[from]`. Write messages in lower case with no full stop. Keep secrets out of errors.
- At a cryptographic or authentication boundary, such as decrypting or verifying a token, return one opaque error and follow rust-security. Separate causes there are an oracle.
- Library code never panics: no `unwrap()`, `expect()`, `panic!()`, `todo!()` or `unimplemented!()`. Return a `Result`.
- A builder's `build()` returns `Result<T, BuilderError>`.
- An application may return `anyhow::Result`, with context added through `anyhow::Context`.

### Unsafe code and FFI

- Use `unsafe` only for a new abstraction, a measured speed-up, or FFI. Keep every non-`unsafe` function sound.
- `unsafe_code` is denied by default. Allow it per module, with `#[expect(unsafe_code, reason = "...")]`.
- Put a `// SAFETY:` comment on every `unsafe` block, and keep the block to the one operation that needs it.
- Test every crate that contains `unsafe` under Miri in CI.
- Check FFI pointers for null at the boundary, and never let a panic reach an `extern "C"` function's edge.

## References

Read the reference for each area the change touches. Each one states the edition and minimum Rust version it targets. Its examples are quoted from the [examples workspace](examples/Cargo.toml), where CI builds, lints and tests them.

| Read | When the change involves |
| --- | --- |
| [references/errors.md](references/errors.md) | Error types, `Result` and `Option`, `thiserror` and `#[from]`, `anyhow` and context, panics, `unwrap` and `expect`, a builder's `build()` error |
| [references/unsafe-and-ffi.md](references/unsafe-and-ffi.md) | `unsafe` blocks, functions, traits or impls, raw pointers, `extern "C"` and `#[unsafe(no_mangle)]`, C strings, SAFETY comments, allowing `unsafe_code`, Miri, `Pin` and self-referential types |
| [references/checks.md](references/checks.md) | The checks CI runs on every pull request: rustfmt, clippy, nextest, doctests, cargo-llvm-cov, rustdoc, cargo-deny, cargo-shear, semgrep, the fuzz corpus replay, the conditional checks, their pinned versions and toolchains, and the files that run code during a check |
