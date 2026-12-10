//! The errors a sign-in returns, and the codes a napi-rs binding gives them.

/// The errors a sign-in can return.
#[derive(Debug, thiserror::Error)]
#[non_exhaustive]
pub enum AuthError {
    /// The user refused access.
    #[error("access denied")]
    AccessDenied,

    /// The service does not know the client.
    #[error("the client is not registered")]
    InvalidClient,

    /// The service answered with a status the client does not expect.
    #[error("unexpected response status {0}")]
    Status(u16),

    /// The request did not reach the service, or its answer could not be read.
    #[error(transparent)]
    Http(#[from] reqwest::Error),
}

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
