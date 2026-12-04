use std::time::Duration;

/// How long a request may take when the builder sets no timeout.
const DEFAULT_TIMEOUT: Duration = Duration::from_secs(30);

/// The ID the service issued to this client.
#[derive(Debug, Clone, PartialEq, Eq, Hash)]
pub struct ClientId(String);

impl ClientId {
    /// Wraps the ID the service issued.
    pub fn new(id: impl Into<String>) -> Self {
        Self(id.into())
    }

    /// Returns the ID as a string.
    pub fn as_str(&self) -> &str {
        &self.0
    }
}

/// Why a [`ClientBuilder`] could not build a [`Client`].
#[derive(Debug, thiserror::Error)]
#[non_exhaustive]
pub enum BuilderError {
    /// The endpoint does not use https.
    #[error("the endpoint {0:?} does not use https")]
    InsecureEndpoint(String),

    /// The timeout is zero.
    #[error("the timeout must be more than zero")]
    ZeroTimeout,
}

/// A client for the accounts service.
#[derive(Debug, Clone)]
pub struct Client {
    endpoint: String,
    timeout: Duration,
    client_id: ClientId,
}

impl Client {
    /// Starts a builder for a client of the service at `endpoint`.
    pub fn builder(endpoint: impl Into<String>) -> ClientBuilder<NoClientId> {
        ClientBuilder {
            endpoint: endpoint.into(),
            timeout: None,
            client_id: NoClientId,
        }
    }

    /// Returns the service's endpoint.
    pub fn endpoint(&self) -> &str {
        &self.endpoint
    }

    /// Returns how long a request may take.
    pub fn timeout(&self) -> Duration {
        self.timeout
    }

    /// Returns the client's ID.
    pub fn client_id(&self) -> &ClientId {
        &self.client_id
    }
}

/// Marks a [`ClientBuilder`] that has no client ID yet, so it has no `build()`.
#[derive(Debug, Clone, Copy)]
pub struct NoClientId;

/// Builds a [`Client`]. `Id` is [`NoClientId`] until the client ID is set, then [`ClientId`].
#[derive(Debug, Clone)]
#[must_use = "a builder does nothing until `build()` is called"]
pub struct ClientBuilder<Id = NoClientId> {
    endpoint: String,
    timeout: Option<Duration>,
    client_id: Id,
}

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
