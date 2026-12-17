<!-- Generated from templates/skills/rust-practices/references/checks.md in cipherstash/skills by scripts/build_guides.py. Edit the template, then run python3 scripts/build_guides.py. -->

# Rust check suite

The Rust check suite is the set of checks that gate every pull request in a Rust repository. They run in CI, and CI is the gate. Run any of these tools locally when it helps you get a change right, but do not treat a local run as the gate.

This reference targets edition 2024 with a minimum of Rust 1.89. The [examples workspace](../examples/Cargo.toml) sets `edition = "2024"` and `rust-version = "1.89"`. CI checks it with the latest stable Rust.

## Pinned versions

Every tool version is pinned. A repository's CI uses these versions.

| Tool | Version | Package |
| --- | --- | --- |
| cargo-nextest | `0.9.152` | `cargo-nextest` on crates.io |
| cargo-llvm-cov | `0.9.3` | `cargo-llvm-cov` on crates.io |
| cargo-deny | `0.22.3` | `cargo-deny` on crates.io |
| cargo-shear | `1.14.1` | `cargo-shear` on crates.io |
| cargo-fuzz | `0.13.2` | `cargo-fuzz` on crates.io |
| semgrep | `1.186.0` | `semgrep` on PyPI |

Install the cargo tools as prebuilt, checksum-verified binaries, such as with `taiki-e/install-action` and `fallback: none`. cargo-fuzz has no prebuilt binary there, so install it with `cargo install cargo-fuzz --locked --version 0.13.2`. Semgrep has one version pin shared by every language’s suite. Rust CI runs the official Semgrep image at a verified digest that pins its dependencies, and checks the binary’s version before scanning.

## Toolchains

| Tool | Version | Package |
| --- | --- | --- |
| rustfmt | `stable` | `rustfmt` component |
| clippy | `stable` | `clippy` component |
| llvm-tools | `stable` | `llvm-tools-preview` component, which cargo-llvm-cov reads coverage with |
| miri | `nightly-2026-12-01` | `miri` component, with `rust-src` |

Two things float by choice. CI installs the latest stable Rust, and rustfmt, clippy and rustdoc come with it, so a new release can add a lint that fails a pull request that did not cause it. Fix the finding. semgrep reads the latest `p/rust` ruleset. Miri and the fuzz corpus replay need nightly, so they use the one dated nightly in the table.

## The checks

When adding gates that use `--locked`, include an up-to-date workspace lockfile. Run the new commands against the workspace and address failures before reporting the setup complete. If execution is blocked, report which checks are unverified.

- **Format**: `cargo fmt --all --check`.
- **Lint**: `cargo clippy --workspace --all-targets --all-features --locked`, with warnings as errors. Start the workspace's lint settings from the `[workspace.lints]` baseline in [assets/lints.toml](../assets/lints.toml), and give each crate `[lints] workspace = true`.
- **Tests and coverage**: `cargo llvm-cov nextest --workspace --all-features --locked`. It prints the coverage report. There is no coverage threshold.
- **Doctests**: `cargo test --doc --workspace --all-features --locked`, because nextest does not run doctests.
- **Docs**: `cargo doc --workspace --no-deps --all-features --locked`, with warnings as errors.
- **Advisories, licences, bans and sources**: `cargo deny --all-features --locked check`, which runs all four checks. Start `deny.toml` from [assets/deny.toml](../assets/deny.toml). The rule for an advisory with no fix waits on [#110](https://github.com/cipherstash/skills/issues/110).
- **Unused dependencies**: `cargo shear`.
- **SAST**: `semgrep scan --config p/rust --exclude-rule rust.lang.security.unsafe-usage.unsafe-usage --error --metrics=off`, plus `--config .semgrep` when the repository has its own rules in `.semgrep/` at its root. The excluded rule reports every `unsafe` block. The lint baseline, SAFETY comments and Miri gate those instead, as [unsafe-and-ffi.md](unsafe-and-ffi.md) says.
- **Untrusted input**: a function that parses or decodes untrusted input has a cargo-fuzz target with a committed corpus in a `fuzz/` workspace of its own. Before replay, resolve the detached manifest with `cargo metadata --manifest-path fuzz/Cargo.toml --locked` on the pinned nightly. Pull request CI replays each target's corpus once, from the workspace root: `cargo +nightly-2026-12-01 fuzz run <target> fuzz/corpus/<target> -- -runs=0`. Fuzzing campaigns run on a schedule, never in pull request CI. CI cannot tell that a fuzz target is missing, so code review enforces this rule. The `fuzz/` workspace has its own `Cargo.lock`, so the format, lint, cargo-deny and cargo-shear checks run there too. Its targets turn off tests, doctests and docs, and the example fuzz crate declares no minimum stable Rust version. [fuzzing.md](fuzzing.md) shows a target.

With Cargo 1.97 or later, set `CARGO_BUILD_WARNINGS=deny` or `[build] warnings = "deny"` in `.cargo/config.toml`. Earlier versions ignore these settings. On older toolchains, pass `-- -D warnings` to clippy (or set `RUSTFLAGS="-D warnings"`) and set `RUSTDOCFLAGS="-D warnings"` for rustdoc. These flags also work on newer toolchains.

## Conditional checks

A conditional check applies to each crate with the property that triggers it, and is then in place like any other.

| Crate property | Check | Pinned version |
| --- | --- | --- |
| Contains `unsafe` | `MIRIFLAGS=-Zmiri-strict-provenance cargo +nightly-2026-12-01 miri test --package <crate> --locked` | the dated nightly |
| Published to crates.io | `cargo semver-checks` and `cargo publish --dry-run --locked` | cargo-semver-checks `0.52.0` |
| Declares `rust-version` | `cargo +<rust-version> test --workspace --all-features --locked`, on the declared version | the declared version |
| Has Cargo features | `cargo hack --each-feature check --locked` | cargo-hack `0.6.47` |

## The execution surface

rust-review may run rustfmt `--check`, cargo-deny, cargo-shear and semgrep to understand a change. It compiles nothing: it never runs `cargo check`, clippy, `cargo test`, nextest, doctests, `cargo doc`, Miri, cargo-llvm-cov, the fuzz corpus replay or cargo-semver-checks, since every compile runs build scripts and proc macros. CI does those ([ADR 0008](https://github.com/cipherstash/skills/blob/main/docs/adr/0008-rust-reviews-compile-nothing.md)). The execution surface is the files that would make one of the four context tools run code from the repository:

- `rust-toolchain.toml` or `rust-toolchain`. rustfmt, cargo-deny and cargo-shear start through rustup, which obeys that file, including a toolchain given as a `path`.
- `.cargo/config.toml` or `.cargo/config`. cargo-deny and cargo-shear call `cargo metadata`, which runs the compiler or wrapper that file names (`rustc`, `rustc-wrapper`, `rustc-workspace-wrapper`). An `[alias]` there can also stand in for a cargo subcommand, and `[env]` sets the environment the tools run in.

When a change adds, edits, renames or deletes one of these files, a review does not run the tools that read it. Every run pins the toolchain and compiler outside the checkout: `RUSTUP_TOOLCHAIN` set to the review's own toolchain, `RUSTC` set, and `RUSTC_WRAPPER` and `RUSTC_WORKSPACE_WRAPPER` empty. It runs each tool by its path, never as `cargo <subcommand>`. semgrep reads only source and its rules, so nothing is on its surface.

## When a check is in place

A check is in place when it is a GitHub Actions step that:

- runs on `pull_request`, with no path filter unless a changes job that fails closed sits beside it;
- blocks: it has no `continue-on-error`, even when a later step enforces its result, no `|| true`, and no other way of ignoring the tool's exit status, such as a shell set without `-e` (`shell: bash {0}`), or a pipe such as `cargo deny check | tee out.txt` under the default shell, which sets no `pipefail`. For clippy and rustdoc, warnings must be errors, in one of the ways above;
- covers every Cargo workspace, including a detached one such as a `fuzz/` workspace with its own `Cargo.lock`, except test fixtures that contain planted defects;
- pins its version. `latest`, a tool installed with no version, and a moving nightly do not count. A step pinned at another exact version is still in place. The stable toolchain floats.

Lowering a denied baseline lint to `warn` or `allow` through a crate-wide attribute or a Cargo `[lints]` table weakens the lint check.

## Exemptions

A repository may leave a check out only through an exemption architecture decision record (ADR). The ADR is a file in `docs/adr/` on the repository's default branch, added through an issue and a reviewed pull request. It:

- names each check it exempts, and each crate it covers;
- gives the reason;
- links the issue it came from and the pull request that adds it. The ADR counts once that pull request is merged.

An ADR leaves out only the checks and crates it names. A pull request cannot exempt itself by adding one.
