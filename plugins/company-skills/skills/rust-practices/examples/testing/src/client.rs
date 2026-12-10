//! An HTTP-only token client for a local mock server. A production HTTPS endpoint needs a TLS backend.

use std::time::Duration;

use crate::{AuthError, Token};

/// A client for the service's token endpoint.
#[derive(Debug, Clone)]
pub struct TokenClient {
    base_url: String,
    http: reqwest::Client,
    timeout: Duration,
}

impl TokenClient {
    /// Creates a client for the service at `base_url`.
    pub fn new(base_url: impl Into<String>) -> Self {
        Self {
            base_url: base_url.into(),
            http: reqwest::Client::new(),
            timeout: Duration::from_secs(30),
        }
    }

    /// Sets the deadline for one token request, including the response body.
    #[must_use]
    pub fn with_timeout(mut self, timeout: Duration) -> Self {
        self.timeout = timeout;
        self
    }

    /// Asks the service for a token.
    ///
    /// # Errors
    ///
    /// Returns [`AuthError::InvalidClient`] for a 401, [`AuthError::AccessDenied`] for a 403,
    /// [`AuthError::Status`] for any other status but 200, and [`AuthError::Http`] when the request fails.
    pub async fn fetch_token(&self) -> Result<Token, AuthError> {
        let url = format!("{}/oauth/token", self.base_url.trim_end_matches('/'));
        let response = self.http.post(url).timeout(self.timeout).send().await?;
        match response.status().as_u16() {
            200 => Ok(Token::new(response.text().await?)),
            401 => Err(AuthError::InvalidClient),
            403 => Err(AuthError::AccessDenied),
            status => Err(AuthError::Status(status)),
        }
    }
}

#[cfg(test)]
mod tests {
    use mocktail::prelude::*;

    use super::*;

    /// Starts a server of its own for one test, so no test sees another's mocks.
    async fn start_server(mocks: MockSet) -> MockServer {
        let server = MockServer::new_http("token").with_mocks(mocks);
        server.start().await.expect("the mock server should start");
        server
    }

    fn client_for(server: &MockServer) -> TokenClient {
        TokenClient::new(server.url("").to_string())
    }

    mod given_a_registered_client {
        use super::*;

        #[tokio::test]
        async fn returns_the_token() {
            let mut mocks = MockSet::new();
            mocks.mock(|when, then| {
                when.post().path("/oauth/token");
                then.text("token-123");
            });
            let server = start_server(mocks).await;

            let token = client_for(&server)
                .fetch_token()
                .await
                .expect("the fetch should succeed");

            assert_eq!(
                token.expose(),
                "token-123",
                "the client should return the body as the token"
            );
        }
    }

    mod given_an_unknown_client {
        use super::*;

        #[tokio::test]
        async fn returns_invalid_client() {
            let mut mocks = MockSet::new();
            mocks.mock(|when, then| {
                when.post().path("/oauth/token");
                then.unauthorized();
            });
            let server = start_server(mocks).await;

            let err = client_for(&server)
                .fetch_token()
                .await
                .expect_err("a 401 should fail");

            assert!(
                matches!(err, AuthError::InvalidClient),
                "expected InvalidClient, got: {err:?}"
            );
        }
    }
}

#[cfg(test)]
mod given_a_server_that_never_replies {
    use super::*;
    use std::time::Duration;
    use tokio::net::TcpListener;

    #[tokio::test]
    async fn times_out_the_token_request() {
        let listener = TcpListener::bind("127.0.0.1:0")
            .await
            .expect("bind loopback");
        let endpoint = listener.local_addr().expect("read loopback address");
        // The listening socket accepts TCP handshakes but sends no HTTP response.
        let client =
            TokenClient::new(format!("http://{endpoint}")).with_timeout(Duration::from_millis(100));
        let result = tokio::time::timeout(Duration::from_secs(3), client.fetch_token())
            .await
            .expect("the client should enforce its own deadline");
        assert!(
            matches!(result, Err(AuthError::Http(error)) if error.is_timeout()),
            "the request deadline should expire before the unresponsive server closes"
        );
    }
}
