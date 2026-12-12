//! A structured hash, and one opaque error at a crypto boundary.

use base64ct::{Base64UrlUnpadded, Encoding};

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

#[cfg(test)]
mod given_token_claims_with_different_fields {
    use super::*;

    #[test]
    fn field_boundaries_change_the_digest() {
        let ab_c = TokenClaim {
            user_id: "ab".into(),
            scope: "c".into(),
        };
        let a_bc = TokenClaim {
            user_id: "a".into(),
            scope: "bc".into(),
        };
        assert_ne!(
            ab_c.digest(),
            a_bc.digest(),
            "moving a byte between fields should change the hash"
        );
    }
}

#[cfg(test)]
mod given_an_invalid_token {
    use super::*;

    #[test]
    fn every_bad_token_gets_the_same_error() {
        for token in ["not base64!", "c2hvcnQ"] {
            let err = SealedToken::decode(token).unwrap_err();
            assert_eq!(err, Unspecified, "{token:?} should fail without saying why");
        }
    }
}
