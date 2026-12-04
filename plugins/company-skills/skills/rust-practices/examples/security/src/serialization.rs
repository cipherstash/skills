//! Constant-time encoding for secret bytes.

use zeroize::Zeroizing;

/// Encodes secret bytes as lower-case hex, in constant time.
///
/// The hex is as secret as the bytes, so it comes back in a [`Zeroizing`] string that is wiped when it drops.
pub fn to_hex(secret: &[u8]) -> Zeroizing<String> {
    Zeroizing::new(base16ct::lower::encode_string(secret))
}

#[cfg(test)]
mod tests {
    use super::to_hex;

    #[test]
    fn encodes_lower_case_hex() {
        assert_eq!(
            to_hex(&[0xab, 0x01]).as_str(),
            "ab01",
            "each byte should become two lower-case digits"
        );
    }
}
