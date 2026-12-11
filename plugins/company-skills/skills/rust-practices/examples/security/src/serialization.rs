//! Constant-time encoding for secret bytes.

use serde::{Deserialize, Deserializer, Serialize, Serializer};
use zeroize::Zeroizing;

/// Encodes secret bytes as lower-case hex, in constant time.
///
/// The hex is as secret as the bytes, so it comes back in a [`Zeroizing`] string that is wiped when it drops.
pub fn to_hex(secret: &[u8]) -> Zeroizing<String> {
    Zeroizing::new(base16ct::lower::encode_string(secret))
}

/// A 32-byte key with zeroizing storage.
pub struct Key(Zeroizing<Vec<u8>>);

impl Serialize for Key {
    fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        serdect::slice::serialize_hex_lower_or_bin(&*self.0, serializer)
    }
}

impl<'de> Deserialize<'de> for Key {
    fn deserialize<D: Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        let mut bytes = Zeroizing::new(vec![0; 32]);
        let decoded = serdect::array::deserialize_hex_or_bin(&mut bytes, deserializer)?;
        if decoded.len() != 32 {
            return Err(serde::de::Error::invalid_length(decoded.len(), &"32 bytes"));
        }
        Ok(Self(bytes))
    }
}

#[cfg(test)]
mod given_secret_bytes {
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

#[cfg(test)]
mod given_an_encoded_key {
    use super::*;

    #[test]
    fn round_trips_lowercase_hex() {
        let json = format!("\"{}\"", "ab".repeat(32));
        let key: Key = serde_json::from_str(&json).expect("the example has exactly 32 bytes");
        assert_eq!(
            serde_json::to_string(&key).expect("serialize key"),
            json,
            "expected lowercase hex"
        );
    }

    #[test]
    fn rejects_incomplete_or_invalid_hex() {
        for input in [r#""ab""#.to_owned(), format!("\"{}zz\"", "ab".repeat(31))] {
            assert!(
                serde_json::from_str::<Key>(&input).is_err(),
                "expected decoding to fail"
            );
        }
    }
}
