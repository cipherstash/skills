/// A wire format the client can send a request in.
///
/// Only this crate implements it, so adding a method is not a breaking change.
pub trait Format: private::Sealed {
    /// Returns the format's media type.
    fn media_type(&self) -> &'static str;
}

/// The JSON wire format.
#[derive(Debug, Clone, Copy, Default)]
pub struct Json;

impl private::Sealed for Json {}

impl Format for Json {
    fn media_type(&self) -> &'static str {
        "application/json"
    }
}

mod private {
    /// A public trait in a private module: other crates cannot name it, so they cannot implement `Format`.
    pub trait Sealed {}
}
