//! Sends readings to the billing server in the background.

use std::sync::{Arc, Mutex, PoisonError};
use std::thread;
use std::time::Duration;

use crate::reading::MeterReading;

/// Where to send readings, and the token that signs in to the billing server.
#[derive(Debug, Clone)]
pub struct UploadConfig {
    /// The billing server's URL.
    pub server_url: String,
    /// The bearer token the billing server accepts.
    pub bearer_token: String,
}

impl UploadConfig {
    /// Returns the billing server's URL.
    pub fn get_server_url(&self) -> &str {
        &self.server_url
    }
}

/// Starts a thread that takes the pending readings every `interval` and passes them to `send`.
pub fn start_uploader(
    config: UploadConfig,
    pending: Arc<Mutex<Vec<MeterReading>>>,
    interval: Duration,
    send: fn(&UploadConfig, &[MeterReading]),
) {
    thread::spawn(move || {
        loop {
            thread::sleep(interval);
            let batch =
                std::mem::take(&mut *pending.lock().unwrap_or_else(PoisonError::into_inner));
            send(&config, &batch);
        }
    });
}
