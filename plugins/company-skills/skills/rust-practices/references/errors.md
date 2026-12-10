# Errors

How Rust code returns, wraps and reports errors. This reference targets edition 2024 with a minimum of Rust 1.89. Its examples are in the [examples workspace](../examples/Cargo.toml), with thiserror 2 and anyhow 1.

## Contents

- [Libraries return a typed error](#libraries-return-a-typed-error)
- [Libraries never panic](#libraries-never-panic)
- [Applications add context with anyhow](#applications-add-context-with-anyhow)
- [Option and Result](#option-and-result)

## Libraries return a typed error

A library is any crate that another crate depends on. It returns an error enum that callers can match on. Write it with `thiserror`, never as `anyhow::Error` or `Box<dyn Error>` in a public signature: those are opaque, so a caller cannot tell one failure from another.

From [`errors-library/src/lib.rs`](../examples/errors-library/src/lib.rs):

```rust
/// The errors a client call can return.
#[derive(Debug, thiserror::Error)]
#[non_exhaustive]
pub enum ClientError {
    /// The server sent an invalid greeting.
    #[error("invalid greeting: {reason}")]
    InvalidGreeting {
        /// Why the greeting is invalid.
        reason: String,
    },

    /// The server did not answer in time.
    #[error("request timed out after {duration:?}")]
    Timeout {
        /// How long the client waited.
        duration: Duration,
    },

    /// Reading from the connection failed.
    #[error(transparent)]
    Io(#[from] std::io::Error),
}
```

- Mark every public error enum `#[non_exhaustive]`, so a new variant is not a breaking change.
- Write messages in lower case, with no full stop at the end, saying what happened. Put the cause in the variant's fields, not just "failed".
- When a function gains a failure mode, update its `# Errors` section and exercise it in a test. Match the returned variant and check that its public fields identify the resource involved.
- Wrap an upstream error with `#[from]`, so `?` converts it. Use `#[error(transparent)]` when the upstream message says it all.
- Keep error types `Send + Sync + 'static`, so callers can box them and send them across threads. They are when every wrapped error is.
- Keep secret bytes, credentials and plaintext out of error messages and fields. When a domain lookup succeeds but finds no record, include the public identifier the caller supplied in the missing-record variant. When an I/O operation fails, keep its original `io::Error` in the `#[from]` field so `?` preserves the source. A CLI adds the path with `with_context` at its call site.
- At a cryptographic or authentication boundary, such as decrypting data or verifying a token, return one opaque error, as [security-crypto.md](security-crypto.md#one-opaque-error-at-a-crypto-boundary) says, not the rules above on putting the cause in fields and wrapping with `#[from]`. Variants such as `BadMac`, `BadPadding` or `WrongKey` tell an attacker which check failed, which makes an oracle. Log the cause internally instead.

A `?` converts the upstream error, and the doc comment lists the errors under `# Errors`, as every public function's does. From [`errors-library/src/lib.rs`](../examples/errors-library/src/lib.rs):

```rust
/// Reads the server's public greeting from `reader`.
///
/// # Errors
///
/// Returns [`ClientError::Io`] when reading fails, and [`ClientError::InvalidGreeting`] when the reply is empty.
pub fn read_reply(mut reader: impl Read) -> Result<String, ClientError> {
    let mut reply = String::new();
    // `?` converts the `io::Error` into `ClientError::Io` through the `From` impl that `#[from]` derives.
    reader.read_to_string(&mut reply)?;
    if reply.is_empty() {
        return Err(ClientError::InvalidGreeting {
            reason: "the server sent an empty reply".to_owned(),
        });
    }
    Ok(reply)
}
```

## Libraries never panic

Library code has no `unwrap()`, no `expect()`, no `panic!()`, `todo!()` or `unimplemented!()`, and no indexing or arithmetic that can panic on input the caller controls. Return a `Result` instead. This holds even for `expect()` with a good message: a message does not stop the panic. Tests may unwrap and expect, with a message that says what the test expected.

A builder's `build()` validates its settings and returns `Result<T, BuilderError>`, where `BuilderError` is an error type for invalid settings alone. It never returns the client's runtime error type, and never panics (Microsoft M-BUILD-RESULT).

## Applications add context with anyhow

An application, and a crate that only that application uses, may return `anyhow::Result` (Microsoft M-APP-ERROR). Pick one application error type and use it everywhere. Import the `anyhow::Context` trait to add context as the error travels up: `.context()` for a fixed message, and `.with_context(|| ...)` when the message is built with `format!`, so it is built only on failure. Use `ensure!` and `bail!` for checks that fail with a message.

From [`errors-app/src/main.rs`](../examples/errors-app/src/main.rs):

```rust
/// Reads the port number from the file at `path`.
fn read_port(path: &Path) -> Result<u16> {
    let content =
        fs::read_to_string(path).with_context(|| format!("failed to read {}", path.display()))?;
    parse_port(&content)
}

/// Parses a port number, ignoring the whitespace around it.
fn parse_port(content: &str) -> Result<u16> {
    let content = content.trim();
    ensure!(!content.is_empty(), "the port file is empty");
    content
        .parse()
        .with_context(|| format!("{content:?} is not a port number"))
}
```

Do not write your own `Context` trait or context error type: anyhow's covers it. For CLI output that can fail, write to an `io::Write` and propagate the error with `?`, as `write_status` does in the example. Print an error with `{:#}` to show its whole chain of causes. Log or report an error once, where it is handled, and return it everywhere else.

## Option and Result

- Turn a missing value into an error with `ok_or` or `ok_or_else`, not a `match` that returns early.
- Use `?` to pass an error up. Use `map_err` only to add information the caller needs, not to change one error type into another that a `From` impl can convert (Microsoft M-FROM-ERROR).
- Never use a `String` or `&str` as an error type in a library.
