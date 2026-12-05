# Output format

Read this in step 9. The review's output goes to the user in the conversation. It is not written to the repository or posted anywhere.

## Contents

- [Report shape](#report-shape)
- [Fields](#fields)
- [Handing on](#handing-on)

## Report shape

Use this shape. Keep every section, even when it is empty, so a reader can see what the review covered. The example reviews a different change from any in this skill's tests.

````markdown
# Rust review: <target as given>

Reviewed `<base short SHA>`..`<head short SHA>` (full: `<base SHA>`..`<head SHA>`) in `<repository path or PR URL>`
Edition: 2024; Rust version: 1.89 (`crates/ledger-sync/Cargo.toml`, from `[workspace.package]` in `Cargo.toml`); toolchain file: none
Source: rust-review · <model ID, or unknown> · host <Claude Code, Codex, or unknown>
Skills: `rust-review`, `rust-practices`

## Checks

| Check or tool | Scope | Outcome |
| --- | --- | --- |
| Format, in CI | `.` | CI passed: job `rust / fmt` on the head commit, `<run URL>` |
| Lint, in CI | `.` | CI failed: job `rust / clippy` on the head commit, `clippy::undocumented_unsafe_blocks` at `crates/ledger-sync/src/batch.rs:41`, `<run URL>` |
| Tests and coverage, in CI | `.` | CI passed: job `rust / test` on the head commit, `<run URL>`. Coverage 81.2% of lines |
| Doctests, in CI | `.` | CI passed: job `rust / doctest` on the head commit, `<run URL>` |
| Docs, in CI | `.` | CI passed: job `rust / doc` on the head commit, `<run URL>` |
| Advisories, licences, bans and sources, in CI | `.` | CI passed: job `rust / deny` on the head commit, `<run URL>` |
| Unused dependencies, in CI | `.` | CI passed: job `rust / shear` on the head commit, `<run URL>` |
| SAST, in CI | | CI has none |
| Fuzz corpus replay, in CI | `fuzz/` | CI passed: job `rust / fuzz-replay` on the head commit, `<run URL>` |
| Miri, in CI | | CI has none |
| Semver checks and publish dry run, in CI | | not needed: publishing holds for no crate |
| Minimum Rust version, in CI | `.` | CI passed: job `rust / msrv` on the head commit, `<run URL>` |
| Features, in CI | | not needed: features holds for no crate |
| `rustfmt --edition 2024 --check`, through standard input (1.92.0) | changed files | ran: no output |
| `cargo-deny check bans licenses sources` (0.22.3, fetched) | `.` | not run: cargo metadata cannot resolve the dependencies offline (`no matching package named `uuid` found`) |
| `cargo-deny check advisories` | `.` | not run: needs the RustSec advisory database over the network |
| `cargo-shear --locked --offline` (1.14.1) | `.` | not run: cargo metadata cannot resolve the dependencies offline |
| `semgrep` | | not run: needs its rulesets over the network |

Reviews run none of the change's code: clippy, the tests, coverage, doctests, rustdoc, Miri and the fuzz replay are CI's results on the head commit.

## Check suite in CI

- SAST: no workflow step runs semgrep.
- Miri: no workflow step runs it, and `ledger-sync` contains `unsafe`.

## API changes

- Changed: `pub fn apply_batch(entries: &[Entry])` is now `pub fn apply_batch(entries: &[Entry], clock: &dyn Clock)` (`crates/ledger-sync/src/batch.rs:22`). Every existing caller stops compiling.
- Added: `Clock`, `SystemClock`.
- Version: `ledger-sync` is published at `1.4.0`, and the head leaves it there: version bump needed: `1.4.0` to `2.0.0`. CI's cargo-semver-checks reports `function_parameter_count_changed` on the head commit, `<run URL>`.

## Coverage and limits

- Areas, in the order of SKILL.md's areas table, with the files read for each reviewed one:
  1. Error handling: read `references/step-error-handling.md`, rust-practices `references/errors.md`
  2. Correctness and edge cases: read `references/step-correctness.md`, rust-practices `references/errors.md`, rust-practices `references/ownership-and-traits.md`
  3. Testing and coverage: read `references/step-testing.md`, rust-practices `references/testing.md`, rust-practices `references/testing-mocks.md`, rust-practices `references/fuzzing.md`
  4. Security: read `references/step-security.md`, rust-practices `references/security-secrets.md`, rust-practices `references/security-crypto.md`, rust-practices `references/serialization.md`
  5. Unsafe and FFI: read `references/step-unsafe-and-ffi.md`, rust-practices `references/unsafe-and-ffi.md`, rust-practices `references/napi-testing.md`
  6. Concurrency and async: read `references/step-concurrency.md`, rust-practices `references/async.md`
  7. Naming and style: read `references/step-naming.md`, rust-practices `references/api-design.md`
  8. Performance: read `references/step-performance.md`, rust-practices `references/performance.md`
  9. Dependency management: read `references/step-dependencies.md`, rust-practices `references/dependencies.md`
  10. Documentation: read `references/step-documentation.md`, rust-practices `references/documentation.md`
  11. Breaking changes: read `references/step-breaking-changes.md`, rust-practices `references/api-design.md`, rust-practices `references/dependencies.md`
- Symlinks that point outside the worktree: none.
- Limits: cargo-deny and cargo-shear not run, so licences, bans, sources and unused dependencies rest on CI's results; advisories and semgrep not run locally, and CI has no SAST; CI has no Miri job, so undefined behaviour in the new `unsafe` block rests on reading.

## Findings

### R1 · major · `crates/ledger-sync/src/batch.rs:28` · a malformed entry panics the sync

- Area: error handling
- Cause: `apply_batch` calls `.expect("entry is valid")` on `Entry::decode`, which returns an error for an entry the server sent truncated.
- Trigger and consequence: a truncated entry in a sync response makes the library panic inside the caller's sync task, which tokio reports as a failed `JoinHandle`, and the batch's other entries are never applied.
- Rule: rust-practices errors, "Library code never panics".
- Evidence: read at `crates/ledger-sync/src/batch.rs:28`; `Entry::decode` documents `DecodeError::Truncated`. CI's clippy reports `expect_used` at line 28 on the head commit.
- Fix: return `Result<(), SyncError>` from `apply_batch`, with a `SyncError::Decode(#[from] DecodeError)` variant, and pass the error up with `?`.
- Source: rust-review · <model ID>

### R2 · major · `crates/ledger-sync/src/batch.rs:22` · `apply_batch` takes a new parameter with no major version

- Area: breaking changes
- Cause: the change adds a `clock` parameter to the public `apply_batch`, and leaves the published crate at `1.4.0`.
- Trigger and consequence: every caller that updates within `^1.4` stops compiling, since Cargo treats `1.5.0` as compatible.
- Rule: rust-practices dependencies, "A published crate follows semantic versioning."
- Evidence: read at `crates/ledger-sync/src/batch.rs:22` at the base and the head; `Cargo.toml` has no `publish = false`. CI's cargo-semver-checks reports `function_parameter_count_changed` on the head commit.
- Fix: keep `apply_batch` as it was and add `apply_batch_with_clock`, or raise the version to `2.0.0`.
- Source: rust-review · <model ID>

### R3 · minor · `crates/ledger-sync/src/batch.rs:41` · `unsafe` block with no SAFETY comment

- Area: unsafe and FFI
- Cause: the change adds `unsafe { buf.set_len(n) }` with no `// SAFETY:` comment above it.
- Rule: rust-practices unsafe and FFI, "put a `// SAFETY:` comment on every `unsafe` block".
- Evidence: read at `crates/ledger-sync/src/batch.rs:38` to `:41`: `read_into` filled the first `n` bytes, so the block is sound. CI's clippy reports `undocumented_unsafe_blocks` at line 41.
- Fix: add a SAFETY comment saying that `read_into` initialised the first `n` bytes and that `n` is at most the capacity.
- Source: rust-review · <model ID>

Next: `review-cross-check`, `review-post`, `review-fix`, if you ask.

## Verdict

REQUEST_CHANGES: <one to three sentences: what blocks the change, and any limit the reader must know.>
````

## Fields

- **Reviewed**: full SHAs for base and head. For uncommitted changes, write `HEAD <SHA> plus uncommitted changes`. A snapshot has no commit for `review-post` to post against, so say the user must commit before posting.
- **Edition** and **Rust version**: one line per crate when the change touches several, with the file each came from. Write `not found` where a crate names no `rust-version`, and say the review used Rust 1.89. Name a `rust-toolchain.toml` channel when there is one.
- **Checks**: one row for each check of the Rust check suite, conditional checks included, with one of the outcomes that [Recording outcomes](checks.md#recording-outcomes) defines, such as CI's outcome on the reviewed head commit with its job and the run's URL. The row for the tests gives CI's coverage total, and each failing test from CI's log with its file and line. The row for clippy gives each warning or error on a changed line. Then one row per context tool, with the command, the tool's version, and the scope. Its outcome is `ran: no output`, `ran: <output>`, or `not run: <reason>`, as [Recording outcomes](checks.md#recording-outcomes) defines them, with the command the user can run when it was not run. A context tool's output is context for a finding, never a pass or a fail. The line below the table always says that reviews run none of the change's code, so a request for a test run gets its answer there.
- **Check suite in CI**: one line for each suite check that is not in place in CI at the head, as `checks.md` describes under "The check suite in CI". Each line says what is missing. Write `All in place.` when none is missing. Write `not compared: <reason>` when the review could not compare CI with the suite. That is also a limit. A missing check is a line here, not a finding. A check the change removes or weakens is also a finding.
- **API changes**: every removed, renamed, or changed public item, the additions in one line, and the version note, as `step-breaking-changes.md` describes. Write `None.` when the public API is unchanged, and `not compared: <reason>` when the review could not compare it, which is also a limit. Leave the section out only when breaking changes are not in scope at the user's request.
- **Coverage and limits**: every one of the eleven areas, once, as reviewed or not reviewed with the reason: `not in scope at the user's request`, cut for scope, or `step reference not read`. An area whose step reference was not read is not reviewed and has no findings. A reviewed area lists the files read for it in step 7: its step reference and each rust-practices reference, by path. A rust-practices reference the table names for a reviewed area but not read is a limit of that area. If the skill could not be loaded, write `rust-practices not loaded:` and the references not read under limits. List each symlink that points outside the worktree, or `none`. Every context tool not run is a limit, and so is each suite row that [Recording outcomes](checks.md#recording-outcomes) calls one, as is any change to the user's tree found in step 9.
- **Findings**: most severe first, numbered `R1`, `R2`, and so on. A finding with no single line gives the files and says `design-level`. A deleted line gives the base line and says `deleted`. Write `Rule:` when the finding rests on a rule, and `Trigger and consequence:` when it rests on behaviour. Write both when both apply. With no findings, write `No findings.` and keep the coverage section, so the result is read as clean only within that coverage.
- **Verdict**: the last section. `REQUEST_CHANGES` when any finding is critical or major, otherwise `APPROVE`. An `APPROVE` summary names the limits and areas not reviewed.

## Handing on

The findings are already in the shape the other review skills take: file and line, claim, trigger, severity in `critical`, `major`, or `minor`, and source. Just above the verdict, in one line, name the next steps that apply, so the verdict stays last:

- `review-cross-check` checks the findings against a pull request's existing review comments.
- `review-post` posts them to the pull request as a comment review, against the reviewed head commit.
- `review-fix` fixes them.

Do not run any of these unless the user asks.
