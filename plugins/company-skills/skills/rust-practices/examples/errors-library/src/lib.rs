//! A library error type that callers can match on.

use std::io::Read;
use std::time::Duration;

/// The errors a client call can return.
#[derive(Debug, thiserror::Error)]
#[non_exhaustive]
pub enum ClientError {
    /// The server sent an invalid greeting.
    #[error("invalid greeting: {reason}")]
    InvalidGreeting {
        /// Why the greeting is invalid.
        reason: String,
    },

    /// The server did not answer in time.
    #[error("request timed out after {duration:?}")]
    Timeout {
        /// How long the client waited.
        duration: Duration,
    },

    /// Reading from the connection failed.
    #[error(transparent)]
    Io(#[from] std::io::Error),
}

/// Reads the server's public greeting from `reader`.
///
/// # Errors
///
/// Returns [`ClientError::Io`] when reading fails, and [`ClientError::InvalidGreeting`] when the reply is empty.
pub fn read_reply(mut reader: impl Read) -> Result<String, ClientError> {
    let mut reply = String::new();
    // `?` converts the `io::Error` into `ClientError::Io` through the `From` impl that `#[from]` derives.
    reader.read_to_string(&mut reply)?;
    if reply.is_empty() {
        return Err(ClientError::InvalidGreeting {
            reason: "the server sent an empty reply".to_owned(),
        });
    }
    Ok(reply)
}

#[cfg(test)]
mod tests {
    use std::io::{self, Read};

    use super::{ClientError, read_reply};

    #[test]
    fn wraps_a_read_failure_with_from() {
        let result = read_reply(io::repeat(0xFF).take(1));
        assert!(
            matches!(result, Err(ClientError::Io(_))),
            "invalid UTF-8 is an I/O error: {result:?}"
        );
    }

    #[test]
    fn rejects_an_empty_reply() {
        let result = read_reply(io::empty());
        assert!(
            matches!(result, Err(ClientError::InvalidGreeting { .. })),
            "an empty greeting is invalid: {result:?}"
        );
    }

    #[test]
    fn returns_the_reply() {
        let reply = read_reply("welcome".as_bytes()).expect("a non-empty reply is accepted");
        assert_eq!(reply, "welcome", "the reply is returned unchanged");
    }
}
