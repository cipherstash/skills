//! A secret that only this crate can read.

use std::fmt;

use zeroize::Zeroizing;

use crate::serialization::to_hex;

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

#[cfg(test)]
mod given_a_secret_verifier {
    use super::Verifier;

    #[test]
    fn debug_shows_no_secret() {
        let verifier = Verifier::new(b"s3cret".to_vec());
        assert_eq!(
            format!("{verifier:?}"),
            "Verifier([REDACTED])",
            "Debug should redact the bytes"
        );
    }
}
