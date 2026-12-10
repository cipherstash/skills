# napi-rs boundaries

How to test a crate that exposes Rust to JavaScript through napi-rs. This reference targets edition 2024 with a minimum of Rust 1.89. Its example is in the [examples workspace](../examples/Cargo.toml). The rules in [testing.md](testing.md) and [testing-mocks.md](testing-mocks.md) apply here too, and the `unsafe` and FFI rules are in [unsafe-and-ffi.md](unsafe-and-ffi.md).

## Test the Rust side directly

Test the functions behind each `#[napi]` export in `#[cfg(test)]` modules, as plain Rust, with nextest. Keep the logic in plain Rust functions that the `#[napi]` wrapper calls, so the tests need no Node.js and do not load the native module.

## Map each error to a stable code

JavaScript callers match on an error code, not a message. Map every error variant to a code in one function, return each error as a napi error whose reason is `CODE: message`, and test the mapping. Keep the exhaustive `match` in the crate that defines the error. A separate binding crate must include a wildcard for a `#[non_exhaustive]` enum, so have the binding call the defining crate’s mapping:

From [`testing/src/codes.rs`](../examples/testing/src/codes.rs):

```rust
/// Returns the stable code a JavaScript caller matches on.
///
/// The napi-rs boundary returns each error to JavaScript with the reason `CODE: message`.
pub fn error_code(err: &AuthError) -> &'static str {
    match err {
        AuthError::AccessDenied => "ACCESS_DENIED",
        AuthError::InvalidClient => "INVALID_CLIENT",
        AuthError::Status(_) => "UNEXPECTED_STATUS",
        AuthError::Http(_) => "HTTP_ERROR",
    }
}
```

Test every variant, so a changed code fails a test:

From [`testing/src/codes.rs`](../examples/testing/src/codes.rs):

```rust
#[cfg(test)]
mod given_a_domain_error {
    use super::*;

    #[test]
    fn maps_each_variant_to_its_code() {
        let http = reqwest::Client::new()
            .get("not a url")
            .build()
            .expect_err("a request to an invalid URL should not build");
        let cases = [
            (AuthError::AccessDenied, "ACCESS_DENIED"),
            (AuthError::InvalidClient, "INVALID_CLIENT"),
            (AuthError::Status(502), "UNEXPECTED_STATUS"),
            (AuthError::Http(http), "HTTP_ERROR"),
        ];
        for (err, code) in cases {
            assert_eq!(error_code(&err), code, "{err:?} should map to {code}");
        }
    }
}
```

Also test that the reason a caller sees starts with `CODE: `.

## One-shot handles

A handle that a call consumes, such as a device-code flow that can be polled once, must fail on a second use. Test that the second call returns an error saying the handle has been consumed, and does not panic. A panic must never cross into JavaScript.

## Mock servers for JavaScript tests

To let the JavaScript tests use a mock server, expose it as a `#[napi]` struct behind a `test-utils` Cargo feature, with `mocktail` as an optional dependency: a `#[napi(factory)]` async `start()`, and a method for each mock the tests need. Build the test copy of the module with that feature, and never ship it. The JavaScript tests, in vitest, load the module and check each error's `code` property.
