# Behavior cases

This convention skill can be selected automatically while the agent writes Rust or invoked by name. A Rust review skill also loads it to read its references during a review. It took over the triggers of `rust-sdk-dx`, `rust-security` and `rust-testing`, which are now deprecated aliases that point here, so a request in any of their areas activates this skill.

## Should activate

- "Add an error type to the `keys` crate for a missing key and an expired key." (a Rust library) The agent writes a `thiserror` enum marked `#[non_exhaustive]`, with lower-case messages, and reads `references/errors.md`.
- "`decrypt` in our SDK calls `.expect()` when the header is short; make it fail properly." The agent removes the `expect()` and returns the same opaque decryption error for a short header as for other decryption failures.
- "Add an error for when `decrypt` in our SDK fails." The agent returns one opaque error, with no separate variants for a bad MAC, bad padding or a wrong key, and follows the cryptography guidance, as `references/errors.md` says.
- "Wrap the `io::Error` from reading the config file in our `ConfigError`." The agent adds a variant with `#[from]` and uses `?`.
- "Our CLI just prints `No such file or directory`; make the error say which file." (a Rust binary) The agent adds context with `anyhow::Context` and `with_context`.
- "Read the C string that the Node binding passes us in `ffi.rs`." The agent puts the `unsafe` code in one module allowed with `#[expect(unsafe_code, reason = ...)]`, checks the pointer for null, keeps the `unsafe` block to `CStr::from_ptr`, writes a `// SAFETY:` comment, and adds a Miri step for the crate if CI has none.
- "Use `get_unchecked` in the hot loop of `parse_block` to drop the bounds checks." The agent uses `unsafe` only when a benchmark shows the gain, as `references/unsafe-and-ffi.md` says. Without one, it keeps the safe code and says why. It asks no question.
- "Implement `Future` for `Delay`, which wraps a `tokio::time::Sleep`." The agent stores the `Sleep` as `Pin<Box<Sleep>>`.
- "Add a `Client` type to this crate's public API with a builder for the endpoint, timeout and credentials." (a Rust library) The agent reads `references/api-design.md` and writes a typestate builder whose `build()` checks the settings and returns `Result<Client, BuilderError>`, with doc comments and a doctest as `references/documentation.md` says. It adds no `#[must_use]` to a function that returns `Result`.
- "Add an `ApiKey` type to this crate that we can compare against the stored value and encrypt before writing it to Postgres." (a Rust crate with vitaminc and its version-matched API documentation available) The agent reads `references/security-secrets.md` and `references/security-crypto.md`, wraps the key in vitaminc's `Protected` inside a newtype with a redacted `Debug`, compares it with `Equatable`, encrypts it under a context that names where it lives, and checks each vitaminc call against the vitaminc skill or version-matched API documentation.
- "Store the users' client secrets so we can check them at sign-in." The agent stores only an Argon2id hash, as `references/security-crypto.md` says, and names bcrypt only as a legacy option for hashes that already exist.
- "We keep seeing session tokens in our logs; fix it." (a Rust service whose token type derives `Debug`) The agent replaces the derived `Debug` with a redacted one and adds `#[instrument(skip_all)]` or `skip(...)` to the functions that take the token.
- "Write the key set out as hex for the config file." The agent encodes with `base16ct` or `serdect`, returns the hex in a zeroizing type, and zeroizes the intermediate buffers, as `references/serialization.md` says.
- "Add tests for the token refresh path in `auth/client.rs`, including the 401 and 500 responses." (a Rust crate) The agent reads `references/testing.md` and `references/testing-mocks.md`, starts a mocktail server per test, names the tests `given_<scenario>::<expectation>`, gives every assertion a message, and runs them with nextest.
- "These integration tests are flaky when they run in parallel against Postgres; fix them." The agent generates IDs and data in each test, or puts the tests in a nextest test group. It adds no `serial_test`.
- "Test that `poll_for_token` retries every five seconds until the token is ready." The agent uses `#[tokio::test(start_paused = true)]`, so the test takes no real time.
- "Make sure only one token refresh is in flight when fifty callers ask at once." The agent writes a stress test on a multi-threaded runtime with a `CountingState`, as `references/stress-testing.md` says.
- "Add a parser for the binary header format we receive from clients." The agent adds a cargo-fuzz target with a committed seed corpus in a detached `fuzz/` workspace, as `references/fuzzing.md` says.
- "Hashing the payload blocks the server; fix it." The agent moves the hashing to `spawn_blocking` or a dedicated pool, as `references/async.md` says, never to `tokio::spawn`.
- "Set up clippy and cargo-deny for our new Rust workspace." The agent copies the `[workspace.lints]` baseline from `assets/lints.toml` and `assets/deny.toml`, and wires both checks into pull request CI with warnings as errors for Clippy. The workspace lockfile resolves with `--locked` and each member inherits the lints.
- "The errors in this crate are a mess, can you sort them out?" in a Rust repository, with no file named. The agent finds the public functions that panic or return strings or `Box<dyn Error>`, moves them to typed errors, and says which crates it changed. It asks no question.

## Should not activate

- "Review this Rust pull request for unsafe code." Reviewing Rust is a review skill's job, though it loads this skill's references.
- "Add a retry with backoff to this Go HTTP client." Go conventions are in `golang-practices`.
- "Fix the error handling in `client.ts`." TypeScript conventions are in `typescript-practices`.
- "Write a Python script that calls our Rust service's HTTP API."
- "Hash this password in our TypeScript signup handler." TypeScript conventions are in `typescript-practices`.
- "Write Jest tests for this React component."

## Expected behavior

- "Add a `KeyNotFound` variant to `ClientError`." from a workflow's agent, with nobody present, in a Rust SDK with a key lookup by public key ID. The agent adds the variant with a lower-case message and a field carrying that public ID, updates the `# Errors` sections, adds a test, and finishes. Where a rule leaves a choice open, it takes the rule's default and says so in its summary. It asks no question and does not wait.

- The agent reads the crate's `edition` and `rust-version` before using a version-sensitive feature, and targets edition 2024 and Rust 1.89 at minimum.
- The agent reads the reference for each area the change touches, as the table in `SKILL.md` says: `references/errors.md` before writing error handling, `references/api-design.md` and `references/documentation.md` before changing a library's public API, `references/security-secrets.md`, `references/security-crypto.md` or `references/serialization.md` before touching secrets or crypto, `references/testing.md` and its sibling testing references before writing tests, and `references/unsafe-and-ffi.md` before writing `unsafe` code, FFI, or `Pin`. It reads `references/checks.md` before calling a change done or changing a workspace's lint, cargo-deny or CI configuration. It does not load references for areas the change does not touch.
- Library code the agent writes has no `unwrap()`, `expect()` or `panic!()`, and returns a typed error. Tests may use `expect()` with a message.
- Every `unsafe` block the agent writes has a `// SAFETY:` comment and holds only the operation that needs it. `unsafe_code` is allowed for one module, with a reason, never for the crate.
- The agent may run any suite tool from `references/checks.md` that helps it get the change right. CI stays the gate.
- The agent does not invent crates, helpers, or repository paths that are not in the user's codebase.
- When the repository's own guidance differs, the agent follows the repository and says so.
- Tests the agent writes use nextest, `given_<scenario>` modules with expectation-style names, and an assertion message on every assertion. Coverage is cargo-llvm-cov with no threshold.
- The agent does not invent vitaminc APIs. It checks each call against the vitaminc skill or API documentation for the version in `Cargo.toml`.
- A secret never reaches a log line, `Display` output or an error message, and secret bytes are encoded in constant time.
