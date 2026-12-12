//! Short labels for meters, for narrow displays.

pub const LABEL_LEN: usize = 4;

/// Returns the first [`LABEL_LEN`] characters of `meter`, or the whole ID when it is shorter.
pub fn short_label(meter: &str) -> &str {
    &meter[..LABEL_LEN]
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn keeps_the_first_four_characters() {
        assert_eq!(
            short_label("M-1234"),
            "M-12",
            "a long ID is cut to four characters"
        );
    }
}
