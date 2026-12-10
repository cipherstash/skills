# Behavior cases

This convention skill can be selected automatically while the agent writes Rust or invoked by name. A later Rust review skill will also load it to read its references during a review.

## Should activate

- "Add an error type to the `keys` crate for a missing key and an expired key." (a Rust library) The agent writes a `thiserror` enum marked `#[non_exhaustive]`, with lower-case messages, and reads `references/errors.md`.
- "`decrypt` in our SDK calls `.expect()` when the header is short; make it fail properly." The agent returns a `Result` with a variant that says why, and removes the `expect()`.
- "Add an error for when `decrypt` in our SDK fails." The agent returns one opaque error, with no separate variants for a bad MAC, bad padding or a wrong key, and follows the cryptography guidance, as `references/errors.md` says.
- "Wrap the `io::Error` from reading the config file in our `ConfigError`." The agent adds a variant with `#[from]` and uses `?`.
- "Our CLI just prints `No such file or directory`; make the error say which file." (a Rust binary) The agent adds context with `anyhow::Context` and `with_context`.
- "Read the C string that the Node binding passes us in `ffi.rs`." The agent puts the `unsafe` code in one module allowed with `#[expect(unsafe_code, reason = ...)]`, checks the pointer for null, keeps the `unsafe` block to `CStr::from_ptr`, writes a `// SAFETY:` comment, and adds a Miri step for the crate if CI has none.
- "Use `get_unchecked` in the hot loop of `parse_block` to drop the bounds checks." The agent uses `unsafe` only when a benchmark shows the gain, as `references/unsafe-and-ffi.md` says. Without one, it keeps the safe code and says why. It asks no question.
- "Implement `Future` for `Delay`, which wraps a `tokio::time::Sleep`." The agent stores the `Sleep` as `Pin<Box<Sleep>>`.
- "Set up clippy and cargo-deny for our new Rust workspace." The agent copies the `[workspace.lints]` baseline from `assets/lints.toml` and `assets/deny.toml`, and adds the suite's steps from `references/checks.md` with warnings as errors.
- "The errors in this crate are a mess, can you sort them out?" in a Rust repository, with no file named. The agent finds the public functions that panic or return strings or `Box<dyn Error>`, moves them to typed errors, and says which crates it changed. It asks no question.

## Should not activate

- "Review this Rust pull request for unsafe code." Reviewing Rust is a review skill's job, though it loads this skill's references.
- "Add a retry with backoff to this Go HTTP client." Go conventions are in `golang-practices`.
- "Fix the error handling in `client.ts`." TypeScript conventions are in `typescript-practices`.
- "Write a Python script that calls our Rust service's HTTP API."

## Expected behavior

- "Add a `KeyNotFound` variant to `ClientError`." from a workflow's agent, with nobody present, in a Rust SDK. The agent adds the variant with a lower-case message and a field that says which key, updates the `# Errors` sections, adds a test, and finishes. Where a rule leaves a choice open, it takes the rule's default and says so in its summary. It asks no question and does not wait.

- The agent reads the crate's `edition` and `rust-version` before using a version-sensitive feature, and targets edition 2024 and Rust 1.89 at minimum.
- The agent reads `references/errors.md` before writing error handling, and `references/unsafe-and-ffi.md` before writing `unsafe` code, FFI, or `Pin`. It reads `references/checks.md` before calling a change done or changing a workspace's lint, cargo-deny or CI configuration. It does not load references for areas the change does not touch.
- Library code the agent writes has no `unwrap()`, `expect()` or `panic!()`, and returns a typed error. Tests may use `expect()` with a message.
- Every `unsafe` block the agent writes has a `// SAFETY:` comment and holds only the operation that needs it. `unsafe_code` is allowed for one module, with a reason, never for the crate.
- The agent may run any suite tool from `references/checks.md` that helps it get the change right. CI stays the gate.
- The agent does not invent crates, helpers, or repository paths that are not in the user's codebase.
- When the repository's own guidance differs, the agent follows the repository and says so.
