# Serialization

How to encode and serialize secret bytes, such as keys, that vitaminc does not serialize for you. This reference targets edition 2024 with a minimum of Rust 1.89. Its example is in the [examples workspace](../examples/Cargo.toml), with base16ct 1 and zeroize 1. Secret types are in [security-secrets.md](security-secrets.md).

## Constant-time encoders

Never encode a secret with the `hex` or `base64` crates. Their run time depends on the bytes, so timing can reveal the secret. Use the RustCrypto constant-time encoders:

- `serdect` for serde: `serdect::slice::serialize_hex_lower_or_bin` and `serdect::array::deserialize_hex_or_bin`. It writes hex for a text format and raw bytes for a binary one.
- `base16ct` for hex.
- `base64ct` for base64. Prefer `Base64UrlUnpadded`.

Prefer MessagePack (`rmp_serde`) to JSON for binary key material.

## The encoded secret is secret too

The hex or base64 of a key is the key. Return it in a type that zeroizes on drop, never a plain `String`, which leaves the secret in freed memory:

From [`security/src/serialization.rs`](../examples/security/src/serialization.rs):

```rust
/// Encodes secret bytes as lower-case hex, in constant time.
///
/// The hex is as secret as the bytes, so it comes back in a [`Zeroizing`] string that is wiped when it drops.
pub fn to_hex(secret: &[u8]) -> Zeroizing<String> {
    Zeroizing::new(base16ct::lower::encode_string(secret))
}
```

`encode_string` builds its `String` once and `Zeroizing::new` takes it without copying, so no copy is left behind. A caller that must hand the text on, such as into a request body, keeps the `Zeroizing<String>` until that is done.

## Zeroize every intermediate buffer

Any buffer that holds secret bytes on the way in or out is zeroized before the function returns, on the error path too:

- In `Serialize`, hold the key's bytes in `Zeroizing<Vec<u8>>`, or call `zeroize()` on the buffer after the encoder has run and before returning its result.
- In `Deserialize`, decode into a fixed buffer, build the key from it, and zeroize the buffer whether that worked or not. Keep the result in a variable, zeroize, then return the result, so no `?` skips the zeroize.
- Do not derive `Serialize` or `Deserialize` on a raw secret type. Write the impls by hand with `serdect`, so the encoding is constant time and the buffers are zeroized.
