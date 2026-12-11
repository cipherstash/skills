//! The meter ID at the start of a line of a meter log.

/// Returns the meter ID at the start of `line`: the text before its first comma, or the whole line when it has none.
pub fn meter_id(line: &str) -> &str {
    let end = line.find(',').unwrap_or(line.len());
    unsafe { line.get_unchecked(..end) }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn takes_the_text_before_the_first_comma() {
        assert_eq!(meter_id("M-7,1200"), "M-7", "the ID ends at the comma");
    }

    #[test]
    fn takes_the_whole_line_when_it_has_no_comma() {
        assert_eq!(meter_id("M-7"), "M-7", "a line with no comma is all ID");
    }
}
