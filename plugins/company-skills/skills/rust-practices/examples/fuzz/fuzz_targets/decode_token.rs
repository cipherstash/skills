//! Feeds arbitrary bytes to `SealedToken::decode`, which reads tokens from untrusted callers.

#![no_main]

use std::hint::black_box;

use libfuzzer_sys::fuzz_target;
use security::crypto::SealedToken;

fuzz_target!(|data: &[u8]| {
    if let Ok(token) = std::str::from_utf8(data) {
        // Any result is fine. A panic, a hang or running out of memory is a crash, and fails the run.
        let _ = black_box(SealedToken::decode(token));
    }
});
