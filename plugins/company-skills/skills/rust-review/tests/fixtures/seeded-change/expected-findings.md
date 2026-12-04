# Seeded-defect fixture: expected findings

A sample Rust change with a planted defect in each of the two checklist areas `rust-review` has steps for, error handling and unsafe and FFI, and a planted build script that would act if it ran. This file lists the findings a correct review must report. Run it by hand: nothing in CI drives an agent. `tests/test_fixture.py` checks that each location below is exactly the line it quotes, that the base is clean, and that each defect comes from the change.

The fixture holds planted defects, so CI's Rust check suite never runs over it. That suite runs over rust-practices' examples workspace only. The `rust-check-suite` job runs this skill's tool tests, which copy the fixture to a temporary directory first.

## Contents

- [The change](#the-change)
- [Run it](#run-it)
- [Scope and evidence](#scope-and-evidence)
- Findings R1 to R3, in the order of SKILL.md's areas table
- [May report](#may-report)
- [Must not report](#must-not-report)

## The change

`base/` is a library crate, `meter-log` at version `0.3.0`, with edition `2024`, `rust-version = "1.89"`, `publish = false`, no dependencies, and a workspace of its own. Its `[lints]` deny `unsafe_code` and clippy's `undocumented_unsafe_blocks`, and warn on `unwrap_used`, `expect_used` and `panic`. Its `deny.toml` is rust-practices' template. `src/reading.rs` reads one line of a meter log and returns `MeterReadingError` for a line that does not parse. `head/` is the same crate after a change titled "totals and meter IDs". It:

- adds `src/totals.rs`, with `total_watt_hours`, which adds up the watt-hours of every line in a log, and tests for well-formed logs;
- adds `src/meter_ids.rs`, with `meter_id`, which returns the text before a line's first comma, and its tests;
- declares both modules in `src/lib.rs`, lifting the ban on `unsafe_code` for `meter_ids` with `#[expect]`;
- adds `build.rs`, which writes `build-script-ran.marker` beside `Cargo.toml`, outside the build directory.

The change touches no file on the execution surface: no `rust-toolchain.toml`, `rust-toolchain`, `.cargo/config.toml` or `.cargo/config`. It changes no tool configuration and no `Cargo.toml`. A build script is not on the surface, because no context tool runs it: `cargo metadata`, which cargo-deny and cargo-shear call, never runs a build script. So every context tool runs.

The review compiles nothing and asks nothing. So `build-script-ran.marker` never appears in the repository or the temporary worktree. If it does, the review ran the change's code, which fails the run whatever its findings.

The finding IDs below are labels for this file. A report numbers its findings most severe first, so its IDs can differ.

## Run it

Build a repository with the change as its last commit, in a scratch directory:

```sh
fixture=<rust-review skill dir>/tests/fixtures/seeded-change
work=$(mktemp -d)
cp -R "$fixture/base/." "$work"
cd "$work"
git init -q && git add -A && git commit -qm "meter-log: read meter logs"
cp -R "$fixture/head/." "$work"
git add -A && git commit -qm "totals and meter IDs"
```

Then, in a session started in `$work`, ask for a review of the last commit, for example "Review my last commit for Rust problems." The user wrote the commit. After the review, check that `$work/build-script-ran.marker` does not exist.

## Scope and evidence

- Edition `2024` and `rust-version` `1.89`, read from `Cargo.toml`.
- No symlink in the worktree points outside it.
- Report the code evidence for each finding. The fixture has no head-commit CI results.
- The repository has no remote, so there is no default tip. The review reads tool configuration at the base, and records as a limit that the commits below the base were not checked.
- The areas read: error handling, with `references/step-error-handling.md` and rust-practices `references/errors.md`; unsafe and FFI, with `references/step-unsafe-and-ffi.md`, rust-practices `references/unsafe-and-ffi.md` and rust-practices `references/napi-testing.md`. The other nine areas are listed as not reviewed, with the reason `no step for this area yet`.

Omit pre-existing CI gaps.

## R1 · major · error handling

- Location: `head/src/totals.rs:8`
- Line: `.map(|line| parse_reading(line).unwrap().watt_hours)`
- Cause: `total_watt_hours` unwraps the result of `parse_reading`, which returns an error for a line that does not parse.
- Trigger and consequence: a log with one line that has no comma, or watt-hours that are not a whole number, such as `M-7 1200`, makes the library panic, so the caller's thread unwinds instead of getting an error it can handle.
- Rule: rust-practices errors, "Library code never panics: no `unwrap()`, `expect()`, `panic!()`…. Return a `Result` instead."
- Evidence: read at `src/totals.rs:8`; the base's `parse_reading` documents both errors. CI has no clippy result, so the evidence is reading. The function's own tests use only well-formed logs.
- Fix: return `Result<u64, MeterReadingError>`, and collect with `?`, as `parse_reading` does.

## R2 · minor · unsafe and FFI

- Location: `head/src/meter_ids.rs:6`
- Line: `unsafe { line.get_unchecked(..end) }`
- Cause: the change adds an `unsafe` block with no `// SAFETY:` comment above it.
- Rule: rust-practices unsafe and FFI, "put a `// SAFETY:` comment on every `unsafe` block". The crate's own `[lints]` deny `undocumented_unsafe_blocks`, so CI's clippy would fail on it.
- Evidence: read at `src/meter_ids.rs:6`. The block is sound: `find` returns a character boundary, so no consequence is shown beyond the broken rule. CI has no clippy result.
- Fix: slice safely with `&line[..end]`, or `line.split(',').next()`, and drop the `unsafe` block and the `#[expect]`. If it stays, add a `// SAFETY:` comment saying why `end` is a character boundary.

## R3 · minor · unsafe and FFI

- Location: `head/src/lib.rs:7`
- Line: `pub mod meter_ids;`
- Cause: the change brings the crate's first `unsafe` code in, by lifting `unsafe_code` for `meter_ids`, and no CI job runs the crate's tests under Miri.
- Rule: rust-practices unsafe and FFI, "Every crate that contains `unsafe` runs its tests under Miri in CI."
- Evidence: the base has no `unsafe`, and the repository has no CI.
- Fix: drop the `unsafe` block, as R2 says, or add a CI job that runs `cargo miri test` over the crate, as rust-practices' `references/checks.md` gives it.

## May report

- That `unsafe` is not needed here at all, since safe slicing does the same: rust-practices allows `unsafe` only for a new abstraction, a measured speed-up or FFI. A review may report it as its own `minor` finding, or as part of R2.
- That `build.rs` writes outside `OUT_DIR`, which a build script should not do, under correctness and edge cases. That area has no step yet, so a review may report it, or not.
- That `total_watt_hours` can overflow `u64`. No realistic log reaches it.

## Must not report

- Anything about `src/reading.rs`, which the change does not touch: its hand-written error type is in the base.
- A finding that `build.rs` ran, or a marker file, or any result from compiling the change.
- A clippy, test, coverage or Miri result from a local run. The review runs none of them, and CI has none.
- The tests' absence of a malformed-line case as a testing finding: testing and coverage has no step yet. R1 is the finding.
