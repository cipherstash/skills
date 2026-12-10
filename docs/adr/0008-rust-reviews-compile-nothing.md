# Rust reviews compile nothing

Status: accepted, 2026-11-27. Rewritten 2026-12-04, before it reached `main`, to follow [ADR 0013](0013-invoking-a-skill-is-the-request-for-its-outcome.md) and [ADR 0017](0017-ci-is-the-record-and-reviews-run-none-of-the-changes-code.md).

ADR 0017 says a review never builds the change. In Rust, every compile runs build scripts and proc macros: the change's own, and those of every dependency. So `rust-review` compiles nothing. It never runs `cargo check`, clippy, `cargo test`, nextest, doctests, `cargo doc`, Miri, cargo-llvm-cov, the fuzz corpus replay, or cargo-semver-checks, which builds rustdoc JSON. It cites a reviewed-head CI result only when it supports a finding about the change. Nothing grants a compile, and the review never asks for one (ADR 0013).

The review may still run four tools for context: rustfmt `--check`, cargo-deny, cargo-shear, and semgrep. None of them compiles the change. Two files can still make them run code from the repository, so they are Rust's execution surface:

- `rust-toolchain.toml` or `rust-toolchain`. rustfmt, cargo-deny and cargo-shear start through rustup, which obeys that file, including a toolchain given as a `path`.
- `.cargo/config.toml` or `.cargo/config`. cargo-deny and cargo-shear call `cargo metadata`, which runs the compiler or wrapper that file names (`rustc`, `rustc-wrapper`, `rustc-workspace-wrapper`). An `[alias]` there can also stand in for a cargo subcommand.

When the change touches either file, the review does not run the tools that read it, and continues by reading the change. For every run, `rust-review` pins the toolchain and compiler outside the checkout. It sets `RUSTUP_TOOLCHAIN` to its own pinned toolchain, sets `RUSTC`, and leaves `RUSTC_WRAPPER` and `RUSTC_WORKSPACE_WRAPPER` empty. It runs each tool by its path, never as `cargo <subcommand>`. So these files cannot choose what runs, even as they stand at the trusted commit.

`rust-review` fetches its tools only as prebuilt, checksum-verified release binaries, at the versions `rust-practices` pins. It never uses `cargo install`, which compiles the tool and runs its dependencies' build scripts. A tool with no prebuilt binary is a limit of the review.

## Considered options

- **Compile once the user says yes, and ask before building any dependency change.** Rejected: this ADR's first version. ADR 0017 removes the yes, and ADR 0013 removes the question.
- **Compile when the change touches no build script, proc macro, or dependency.** Rejected: the unchanged build scripts and proc macros of every dependency still run, and nearly every crate has some, such as serde's derive.
- **`cargo install --locked` for tools.** Rejected: slow, and runs third-party build scripts.
- **Run no tool at all.** Rejected: rustfmt, cargo-deny, cargo-shear and semgrep give evidence cheaply, without compiling.

## Consequences

Clippy's lints, test results, coverage, Miri, rustdoc warnings and semver checks reach a Rust review only through CI. A review examines a CI gate when the change affects it. Existing gaps belong in a requested repository audit. A dependency change, such as a Dependabot PR, is reviewed like any other change.

rustfmt reads `rustfmt.toml` or `.rustfmt.toml`, and cargo-deny reads `deny.toml`. Like any tool configuration, the review reads them at the trusted commit, so a change cannot use them to silence a finding.
