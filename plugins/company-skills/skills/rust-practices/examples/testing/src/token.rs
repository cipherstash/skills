//! A bearer token that zeroizes on drop and prints none of itself.

use std::fmt;

use zeroize::Zeroizing;

/// A bearer token. Its text is zeroized when it drops, and its `Debug` prints no part of it.
pub struct Token(Zeroizing<String>);

impl Token {
    /// Takes ownership of the token's text.
    pub fn new(text: String) -> Self {
        Self(Zeroizing::new(text))
    }

    /// Returns the value of an `Authorization` header that carries the token, zeroized when it drops.
    pub fn authorization(&self) -> Zeroizing<String> {
        const SCHEME: &str = "Bearer ";
        // Sized up front, so the string never grows and leaves an unzeroized copy behind.
        let mut header = Zeroizing::new(String::with_capacity(SCHEME.len() + self.expose().len()));
        header.push_str(SCHEME);
        header.push_str(self.expose());
        header
    }

    /// Gives code in this crate the token's text. No public trait, such as `AsRef` or `Deref`, exposes it.
    pub(crate) fn expose(&self) -> &str {
        &self.0
    }
}

impl fmt::Debug for Token {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("Token([REDACTED])")
    }
}

#[cfg(test)]
mod given_a_bearer_token {
    use super::*;

    #[test]
    fn debug_prints_no_part_of_it() {
        let token = Token::new("live-access-token".to_owned());

        let debug = format!("{token:?}");

        assert_eq!(
            debug, "Token([REDACTED])",
            "the token's Debug should be redacted"
        );
    }

    #[test]
    fn authorization_carries_it_as_a_bearer_token() {
        let token = Token::new("live-access-token".to_owned());

        let header = token.authorization();

        assert_eq!(
            header.as_str(),
            "Bearer live-access-token",
            "the header should carry the token under the Bearer scheme"
        );
    }
}
