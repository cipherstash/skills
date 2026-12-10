//! Borrowed parameters, and a trait that other crates cannot implement.

mod sealed;

pub use sealed::{Format, Json};

/// Returns at most the first `max_chars` characters of `text`.
///
/// It borrows `text` and returns part of it, so nothing is copied, and a caller can pass a `&String` or a literal.
pub fn preview(text: &str, max_chars: usize) -> &str {
    match text.char_indices().nth(max_chars) {
        // `char_indices` gives the byte offset where a character starts, so this slice cannot split a character.
        Some((end, _)) => &text[..end],
        // `text` has `max_chars` characters or fewer.
        None => text,
    }
}

#[cfg(test)]
mod given_a_preview_length_limit {
    use super::preview;

    #[test]
    fn returns_short_text_whole() {
        assert_eq!(
            preview("key", 50),
            "key",
            "text under the limit should come back whole"
        );
    }

    #[test]
    fn cuts_between_characters() {
        assert_eq!(
            preview("clé secrète", 3),
            "clé",
            "é takes two bytes but counts as one character"
        );
    }
}
