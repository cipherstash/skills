# Documentation

How to write rustdoc for a library's public API. This reference targets edition 2024 with a minimum of Rust 1.89. Its example is in the [examples workspace](../examples/Cargo.toml).

## Every public item has a doc comment

Every public item has a `///` doc comment: functions, types, traits, modules, constants, and each public field and enum variant. The suite builds the docs with warnings as errors, as [checks.md](checks.md) says, so a broken intra-doc link fails CI.

- The first line is one sentence that says what the item does. It is the summary in rustdoc's index.
- Link other items with intra-doc links, such as ``[`Client::builder`]``, never a URL to docs.rs.
- A function that returns `Result` has an `# Errors` section that names each error and when it happens (C-FAILURE).
- A function that can panic has a `# Panics` section. Library code should not panic, as [errors.md](errors.md) says.
- An `unsafe` function has a `# Safety` section that says what the caller must uphold, as [unsafe-and-ffi.md](unsafe-and-ffi.md) says.
- The main types and functions have an `# Examples` section (C-EXAMPLE).

## Examples are doctests

Every code block in a doc comment is a doctest, compiled and run by `cargo test --doc`. nextest does not run doctests, so the suite runs them as a check of their own. Write examples that compile and pass:

- Use `?` in an example the way a caller would. rustdoc wraps the example in a function, and a last line of `# Ok::<(), ErrorType>(())` makes it return a `Result`. A line that starts with `# ` runs but is hidden from the rendered page (C-QUESTION-MARK).
- Define or build every value the example uses, such as credentials or a client. An undefined name fails the doctest.
- Check the result with `assert_eq!` or `assert!`, so the example shows what the call returns.
- Mark a block `no_run` only when it would reach the network or the file system, and `ignore` never. `text` marks a block that is not Rust.

A crate's `//!` doc explains what the crate is for, then shows the common path in an example (C-CRATE-DOC). This crate doc runs as a doctest.

From [`api-design/src/lib.rs`](../examples/api-design/src/lib.rs):

```rust
//! A client for the accounts service.
//!
//! Build a [`Client`] with [`Client::builder`]. The client ID is required, so `build()` exists only once it is set.
//! The timeout is optional.
//!
//! # Examples
//!
//! ```
//! use std::time::Duration;
//!
//! use api_design::{BuilderError, Client, ClientId};
//!
//! let client = Client::builder("https://accounts.example.com")
//!     .timeout(Duration::from_secs(5))
//!     .client_id(ClientId::new("cli-123"))
//!     .build()?;
//!
//! assert_eq!(client.endpoint(), "https://accounts.example.com");
//! # Ok::<(), BuilderError>(())
//! ```
```

## Documentation lints

Turn on `missing_docs` for a published crate, so a public item without a doc comment fails the lint check. Each module's `//!` doc says what the module is for: the idea it holds, not a list of its types.
