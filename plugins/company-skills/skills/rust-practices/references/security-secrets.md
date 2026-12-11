# Secrets

How Rust code holds, passes and logs secrets: keys, tokens, passwords, verifiers and anything derived from them. This reference targets edition 2024 with a minimum of Rust 1.89. Its examples are in the [examples workspace](../examples/Cargo.toml), with zeroize 1. Crypto choices are in [security-crypto.md](security-crypto.md), and encoding secrets in [serialization.md](serialization.md).

## vitaminc first

Hold secret values in vitaminc's `Protected<T>`, inside a domain newtype such as `struct ApiKey(Protected<String>)`. `Protected` zeroizes on drop and redacts `Debug`. Derive `OpaqueDebug` on the newtype. If keys must be comparable, store the protected value inside vitaminc’s `Equatable` wrapper and use its constant-time comparison. Avoid extracting raw references to compare protected secrets.

A secret held outside vitaminc, such as a `Zeroizing<Vec<u8>>`, has no `Equatable`. Compare its bytes with the `subtle` crate's `ConstantTimeEq`, as `bool::from(a.ct_eq(b))`, never with `==` on the slices, which stops at the first byte that differs. `ct_eq` on two slices of different lengths returns at once, so it keeps the bytes secret but not the length.

This reference holds the rules. It does not teach the vitaminc API. When code names a vitaminc type or function, such as `Protected`, `Equatable`, `OpaqueDebug`, the AEAD derives, `IntoContext`, `HmacSha256Prf`, `ProtectedDigest`, `SafeRand` or `Generatable`, use the vitaminc skill if it is loaded, and otherwise the API documentation for the resolved version, in the locally installed crate sources or at <https://docs.rs/vitaminc>. Never write a vitaminc call from memory: the API changes between releases.

## The lint block

A crate that handles secrets, authentication or cryptographic material starts its `lib.rs` with the attribute block in [assets/lints.toml](../assets/lints.toml), under the workspace baseline:

From [`security/src/lib.rs`](../examples/security/src/lib.rs):

```rust
#![deny(unsafe_code)]
#![warn(clippy::unwrap_used)]
#![warn(clippy::expect_used)]
#![warn(clippy::panic)]
#![warn(clippy::mem_forget)]
#![deny(clippy::print_stdout)]
#![deny(clippy::print_stderr)]
#![deny(clippy::dbg_macro)]
#![warn(clippy::todo)]
#![warn(clippy::unimplemented)]
#![warn(unreachable_pub)]
#![warn(unused_results)]
#![cfg_attr(test, allow(clippy::unwrap_used))]
#![cfg_attr(test, allow(clippy::expect_used))]
#![cfg_attr(test, allow(clippy::panic))]
#![cfg_attr(test, allow(unused_results))]
```

- `clippy::mem_forget` is on because `mem::forget` skips `Drop`, so a zeroize-on-drop never runs.
- The print and `dbg!` lints keep secrets off the console.
- The `cfg_attr(test, ...)` lines relax four lints in test builds only. Production code keeps the full set, and a test module needs no `allow` of its own.

## Secret types

A secret type is an opaque wrapper. Code outside its crate never sees the raw value:

In a crate with vitaminc, store the secret in `Protected<T>` and derive `OpaqueDebug`. This standalone example uses `Zeroizing` and a redacting `Debug` implementation so it builds without aws-lc.

From [`security/src/secrets.rs`](../examples/security/src/secrets.rs):

```rust
/// A PKCE code verifier, secret until the client sends it. Its bytes are zeroized when it drops.
pub struct Verifier(Zeroizing<Vec<u8>>);

impl Verifier {
    /// Takes ownership of the verifier's bytes.
    pub fn new(bytes: Vec<u8>) -> Self {
        Self(Zeroizing::new(bytes))
    }

    /// Encodes the verifier as hex for the token request. It consumes the verifier, so no copy stays behind.
    pub fn encode(self) -> Zeroizing<String> {
        to_hex(self.expose())
    }

    /// Gives code in this crate the raw bytes. No public trait, such as `AsRef` or `Deref`, exposes them.
    pub(crate) fn expose(&self) -> &[u8] {
        &self.0
    }
}

impl fmt::Debug for Verifier {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("Verifier([REDACTED])")
    }
}
```

- Never derive `Debug` on a type that holds a secret. Write a `Debug` that prints no part of it, or use `OpaqueDebug`.
- Never implement `AsRef`, `Deref`, `Borrow` or a similar trait on a secret type. Each one hands out the raw value, which a caller can then compare with `==` or copy.
- Read the raw value only in your own crate, through a `pub(crate)` method, never through a public trait.
- Prefer methods that consume `self`, so the value moves instead of being copied.
- Do not derive or implement `Clone` without a need you document. Every copy must also zeroize on drop.
- Do not derive `Serialize` or `Deserialize` on a raw secret. Encode it with the constant-time encoders in [serialization.md](serialization.md).
- Skip non-secret fields, such as IDs and metadata, with `#[zeroize(skip)]` when the type derives `Zeroize`.
- Never use a secret as an index or a map key, and never branch on it. Cache and branch timing reveal it.
- Build random secrets inside the protected type, so the raw bytes are never held unprotected (see [security-crypto.md](security-crypto.md)).

## Logging

Never log a secret.

- Put `#[instrument(skip_all)]`, or `#[instrument(skip(...))]` naming each argument that holds or reaches a secret, on every function that takes one. Without it, `tracing` records every argument with its `Debug`.
- Never put a secret in a `tracing` macro, `Display` output, a panic message or an error. [errors.md](errors.md) keeps secrets out of errors.
- Log the ID of a key or token, never its value.
