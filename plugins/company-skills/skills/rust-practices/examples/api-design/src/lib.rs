//! A client for the accounts service.
//!
//! Build a [`Client`] with [`Client::builder`]. The client ID is required, so `build()` exists only once it is set.
//! The timeout is optional.
//!
//! # Examples
//!
//! ```
//! use std::time::Duration;
//!
//! use api_design::{BuilderError, Client, ClientId};
//!
//! let client = Client::builder("https://accounts.example.com")
//!     .timeout(Duration::from_secs(5))
//!     .client_id(ClientId::new("cli-123"))
//!     .build()?;
//!
//! assert_eq!(client.endpoint(), "https://accounts.example.com");
//! # Ok::<(), BuilderError>(())
//! ```

mod builder;
mod id;

pub use builder::{BuilderError, Client, ClientBuilder, ClientId, NoClientId};
pub use id::AccountId;
pub use uuid::Uuid;
