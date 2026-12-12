# API design

How to shape the public API of a library, SDK or shared crate: names, builders, types, derives, signatures, crate layout and features. This reference targets edition 2024 with a minimum of Rust 1.89. Its examples are in the [examples workspace](../examples/Cargo.toml). Errors are in [errors.md](errors.md), rustdoc in [documentation.md](documentation.md), and types that hold secrets in [security-secrets.md](security-secrets.md).

## Contents

- [Names](#names)
- [Builders](#builders)
- [Types](#types)
- [Signatures](#signatures)
- [Crate layout](#crate-layout)
- [Features](#features)

## Names

Follow the Rust API Guidelines (C-* IDs):

- `UpperCamelCase` for types, traits and enum variants; `snake_case` for crates, modules, functions and methods; `SCREAMING_SNAKE_CASE` for constants and statics. An acronym is one word: `Uuid`, `HttpClient` (C-CASE). A crate name has no `-rs` or `-rust` suffix.
- Conversions are `as_` for a free borrow, `to_` for an expensive or owned result, and `into_` for one that consumes `self` (C-CONV). A getter is named after its field, with no `get_` prefix: `client.timeout()`, not `client.get_timeout()` (C-GETTER).
- Iterator methods are `iter`, `iter_mut` and `into_iter`, and the iterator types are named after the method that returns them (C-ITER, C-ITER-TY).
- Name a feature after what it turns on, such as `serde`, never `use-serde` or `with-serde` (C-FEATURE).
- Name an error type after its operation or crate with an `Error` suffix, such as `ClientError` or `BuilderError`.

## Builders

Give any type with more than two settings a builder. Make a required setting part of the builder's type, so leaving it out does not compile (C-BUILDER): a typestate builder has `build()` only once the setting is in. `build()` checks the settings and returns `Result<T, BuilderError>`, never panics (see [errors.md](errors.md)). Optional settings have defaults, held as `Option<T>` inside.

From [`api-design/src/builder.rs`](../examples/api-design/src/builder.rs):

```rust
impl ClientBuilder<NoClientId> {
    /// Sets the client ID, which `build()` needs.
    pub fn client_id(self, client_id: ClientId) -> ClientBuilder<ClientId> {
        ClientBuilder {
            endpoint: self.endpoint,
            timeout: self.timeout,
            client_id,
        }
    }
}

impl<Id> ClientBuilder<Id> {
    /// Sets how long a request may take. The default is 30 seconds.
    pub fn timeout(mut self, timeout: Duration) -> Self {
        self.timeout = Some(timeout);
        self
    }
}

impl ClientBuilder<ClientId> {
    /// Checks the settings and builds the client.
    ///
    /// # Errors
    ///
    /// Returns [`BuilderError::InsecureEndpoint`] when the endpoint does not start with `https://`, and
    /// [`BuilderError::ZeroTimeout`] when the timeout is zero.
    pub fn build(self) -> Result<Client, BuilderError> {
        if !self.endpoint.starts_with("https://") {
            return Err(BuilderError::InsecureEndpoint(self.endpoint));
        }
        let timeout = self.timeout.unwrap_or(DEFAULT_TIMEOUT);
        if timeout.is_zero() {
            return Err(BuilderError::ZeroTimeout);
        }
        Ok(Client {
            endpoint: self.endpoint,
            timeout,
            client_id: self.client_id,
        })
    }
}
```

Start the builder from `Type::builder()` with only the required arguments, or from `Builder::new()`. Mark the builder `#[must_use]`, so a builder that is never built is a warning. A type with two or three optional settings needs only a plain builder that derives `Default`.

## Types

Wrap each domain identifier in a newtype, `AccountId(Uuid)`, never a raw `Uuid` or `String`, so two kinds of ID cannot be swapped (C-NEWTYPE):

From [`api-design/src/id.rs`](../examples/api-design/src/id.rs):

```rust
/// The ID of an account.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub struct AccountId(Uuid);

impl From<Uuid> for AccountId {
    fn from(id: Uuid) -> Self {
        Self(id)
    }
}

impl fmt::Display for AccountId {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        self.0.fmt(f)
    }
}
```

- Every public type implements `Debug`. A type that holds a secret has a redacted `Debug` instead, as [security-secrets.md](security-secrets.md) says.
- Derive `Clone` unless the type owns a unique resource, such as a connection, or holds a secret. Derive `PartialEq` and `Eq` for values, IDs and enums, `Hash` for a type that may be a map key, and `Default` where there is an obvious default (C-COMMON-TRAITS).
- Public types are `Send` and `Sync` unless they cannot be (C-SEND-SYNC).
- Mark public enums, and structs with public fields, `#[non_exhaustive]`, so adding a variant or field is not a breaking change. Keep a struct's fields private where you can (C-STRUCT-PRIVATE).
- Put `serde::Serialize` and `serde::Deserialize` behind a `serde` feature.
- Use `#[must_use]` on a type or function only when ignoring its value is a bug, such as a builder or a guard. Never add it to a function that returns `Result`: `Result` is already `#[must_use]`, and clippy's `double_must_use` reports the pair.
- Use an enum with two variants, not a `bool` parameter, so the call site says what it means (C-CUSTOM-TYPE). Use an enum or newtype for a fixed set of values, never a `&str`.
- Seal a trait that other crates should use but not implement, as [ownership-and-traits.md](ownership-and-traits.md) shows (C-SEALED).

## Signatures

- Take `&str`, `&[T]` and `&Path`, never `&String`, `&Vec<T>` or `&PathBuf` (see [ownership-and-traits.md](ownership-and-traits.md)).
- Take `impl Into<String>` where the function keeps an owned string. The call site is simpler: a caller passes `"a literal"`, a `String` or a `Cow<str>` with no `.to_string()`. It does not save an allocation, since a `&str` is copied into a new `String` either way.
- Take `impl AsRef<Path>` or `impl AsRef<[u8]>` where the function only reads its input.
- Return concrete types. Return `impl Trait` only when the type cannot be named, such as a closure or an iterator chain, since a caller cannot name an `impl Trait` to store it in a field.
- Take `&mut self` when a method changes the value. Do not hide a change behind `&self` with a `Mutex` or `RefCell` to make a signature look simpler.
- Keep generic bounds to what the function needs. `where T: AsRef<str> + Into<String> + Clone + Send + 'static` is worse than `String`.
- Return something useful, such as the resource a call created, rather than `()`.

## Crate layout

Keep modules private and re-export the main types at the crate root, so a user writes `use my_crate::Client`. List each re-export: never `pub use crate::internal::*`. A public signature never names a type from a private module. Re-export a dependency's type that appears in your public API, so callers use the same version.

## Features

- Start with `default = []`. Put each optional dependency behind a feature named after it, enabled with `dep:`: `serde = ["dep:serde"]`.
- Features add things and never remove them, because Cargo turns a feature on for every crate in the build when any one crate asks for it.
- Gate a module or re-export with `#[cfg(feature = "...")]`, not lines scattered through other code.
- Put test helpers, such as `fake::Dummy` impls and mock servers, behind a `test-utils` feature, as [testing.md](testing.md) says.
- [checks.md](checks.md) runs cargo-hack over every feature of a crate that has them.
