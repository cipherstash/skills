//! The header line at the top of a meter log, as a meter sends it.

/// Returns the format version in a meter log's header line, `# meter-log v<version>`, or `None` when the line is not
/// a header.
pub fn parse_header_version(line: &str) -> Option<u32> {
    line.strip_prefix("# meter-log v")?.trim().parse().ok()
}
