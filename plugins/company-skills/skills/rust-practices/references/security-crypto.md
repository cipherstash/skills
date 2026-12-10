# Cryptography

Which crypto libraries to use and how: encryption, hashing, errors at a crypto boundary, authentication and randomness. This reference targets edition 2024 with a minimum of Rust 1.89. Its examples are in the [examples workspace](../examples/Cargo.toml), with udigest 0.4, sha2 0.10 and base64ct 1. Secret types are in [security-secrets.md](security-secrets.md). For vitaminc's API, use the vitaminc skill or docs.rs, as that reference says.

## Contents

- [Libraries, in order](#libraries-in-order)
- [Encryption](#encryption)
- [Hashing](#hashing)
- [One opaque error at a crypto boundary](#one-opaque-error-at-a-crypto-boundary)
- [Authentication](#authentication)
- [Randomness](#randomness)

## Libraries, in order

1. **vitaminc**, built on `aws-lc-rs`: encryption, decryption, keyed hashing and secret randomness.
2. **aws-lc-rs**: a primitive that vitaminc does not cover. It is FIPS-validated and hardware-accelerated.
3. **RustCrypto crates**, such as `sha2`, `hmac` and `argon2`: an acceptable fallback.
4. **Never** write a primitive yourself.

## Encryption

- Encrypt only with authenticated encryption (AEAD), through vitaminc's AEAD API rather than a cipher called directly.
- Seal every ciphertext under associated data (AAD) that names where it lives, such as the tenant, table and record (`"users/42/email"`), so it opens only there. Open it under exactly that context.
- Give each purpose its own type when a value is encrypted for more than one purpose, such as storage and clients. Each type's methods choose its context, so a storage ciphertext never opens as a client one, and no caller can leave out a binding.
- Store the key's version or ID beside the ciphertext. Encrypt with the latest key, and decrypt with the stored one.

## Hashing

- For a blind index or an equality term, use vitaminc's keyed PRF with a context, never a keyed hash of your own.
- To hash a secret, use vitaminc's protected digest, so the input and output stay protected.
- Give every keyed hash and key derivation a fixed purpose string or context, so values derived for two purposes never collide.
- Hash structured data outside vitaminc with `udigest`, never by joining fields. Joining is ambiguous: `("ab", "c")` and `("a", "bc")` join to the same bytes.

From [`security/src/crypto.rs`](../examples/security/src/crypto.rs):

```rust
/// The claims a token grants.
#[derive(Debug, udigest::Digestable)]
#[non_exhaustive]
pub struct TokenClaim {
    /// Who the token is for.
    pub user_id: String,
    /// What the token allows.
    pub scope: String,
}

impl TokenClaim {
    /// Creates a claim for a user and scope.
    pub fn new(user_id: String, scope: String) -> Self {
        Self { user_id, scope }
    }

    /// Hashes the claim with SHA-256.
    ///
    /// udigest encodes where each field starts and ends, so `("ab", "c")` and `("a", "bc")` hash differently.
    pub fn digest(&self) -> [u8; 32] {
        udigest::hash::<sha2::Sha256>(self).into()
    }
}
```

## One opaque error at a crypto boundary

Every failure at a crypto boundary returns one error that says nothing about why. "Bad padding", "bad MAC" and "wrong key" as separate errors let an attacker learn the secret one guess at a time, a padding oracle. Logging the detail internally, with `inspect_err` and `tracing::warn!`, is fine.

From [`security/src/crypto.rs`](../examples/security/src/crypto.rs):

```rust
/// The one error a token that cannot be decoded returns. It never says why.
#[derive(Debug, Clone, Copy, PartialEq, Eq, thiserror::Error)]
#[error("unspecified error")]
pub struct Unspecified;

/// A sealed token: a 12-byte nonce, then the ciphertext.
#[derive(Debug)]
#[non_exhaustive]
pub struct SealedToken {
    /// The nonce the token was sealed with.
    pub nonce: [u8; 12],
    /// The sealed bytes.
    pub ciphertext: Vec<u8>,
}

impl SealedToken {
    /// Decodes a token from unpadded URL-safe base64.
    ///
    /// # Errors
    ///
    /// Returns [`Unspecified`] for bad base64 and for a token too short to hold a nonce alike, so a caller learns
    /// nothing about why it failed.
    pub fn decode(token: &str) -> Result<Self, Unspecified> {
        let bytes = Base64UrlUnpadded::decode_vec(token).map_err(|_| Unspecified)?;
        let (nonce, ciphertext) = bytes.split_first_chunk::<12>().ok_or(Unspecified)?;
        Ok(Self {
            nonce: *nonce,
            ciphertext: ciphertext.to_vec(),
        })
    }
}
```

At an HTTP boundary, return a generic 401, 403 or 500 with no detail. Other library errors follow [errors.md](errors.md): the opaque rule applies only at crypto and HTTP boundaries.

## Authentication

- **Stored credentials**, such as passwords and client secrets: store only a slow password hash, never the secret or a fast hash of it. Use Argon2id, with the parameters OWASP's Password Storage Cheat Sheet recommends. bcrypt is a legacy option, only for hashes that already exist; move them to Argon2id when each user next signs in.
- **JWTs**: never grant access on an unverified claim. Read an unverified token only through a type, such as `UnverifiedJwt`, that makes its status plain. Every access decision uses a verified token.
- **Tokens at rest**: encrypt them under a purpose-specific context, hold them in protected types, and expire them soon.
- **Challenge verifiers**, such as PKCE: hold them in a protected type, and compare them in constant time, with `Equatable` or `subtle::ConstantTimeEq` as [security-secrets.md](security-secrets.md#vitaminc-first) says.
- **Brute force**: rate-limit every authentication endpoint.

## Randomness

Generate every security-relevant random value through vitaminc (`SafeRand`, `Generatable`, `Protected::generate`). Never use the `rand` crate's thread-local generator for a secret: `rand::rng()` in rand 0.9 and later, or `thread_rng()` in rand 0.8, nor `rand::random()`, which uses it. Seed a generator with a fixed value only in tests.
