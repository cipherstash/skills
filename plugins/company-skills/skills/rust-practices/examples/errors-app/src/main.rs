//! An application that adds context to its errors with anyhow.

use std::fs;
use std::io::{self, Write};
use std::path::Path;

use anyhow::{Context, Result, ensure};

/// Reads the port number from the file at `path`.
fn read_port(path: &Path) -> Result<u16> {
    let content =
        fs::read_to_string(path).with_context(|| format!("failed to read {}", path.display()))?;
    parse_port(&content)
}

/// Parses a port number, ignoring the whitespace around it.
fn parse_port(content: &str) -> Result<u16> {
    let content = content.trim();
    ensure!(!content.is_empty(), "the port file is empty");
    content
        .parse()
        .with_context(|| format!("{content:?} is not a port number"))
}

/// Writes the status line and returns any I/O error, including a closed output pipe.
fn write_status(mut output: impl Write, port: u16) -> io::Result<()> {
    writeln!(output, "listening on port {port}")
}

fn main() -> Result<()> {
    let port = read_port(Path::new("port.txt")).context("failed to load the configuration")?;
    write_status(io::stdout().lock(), port)?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use std::path::Path;

    use super::{parse_port, read_port};

    #[test]
    fn says_which_file_it_could_not_read() {
        let error =
            read_port(Path::new("no-such-port-file.txt")).expect_err("the file does not exist");
        let message = format!("{error:#}");
        assert!(
            message.starts_with("failed to read no-such-port-file.txt: "),
            "context comes first: {message}"
        );
    }

    #[test]
    fn says_what_is_not_a_port() {
        let error = parse_port("eighty\n").expect_err("a word is not a port");
        let message = format!("{error:#}");
        assert!(
            message.starts_with("\"eighty\" is not a port number: "),
            "context comes first: {message}"
        );
    }

    #[test]
    fn rejects_an_empty_file() {
        let error = parse_port(" \n").expect_err("an empty file holds no port");
        assert_eq!(
            error.to_string(),
            "the port file is empty",
            "ensure! sets the message"
        );
    }

    #[test]
    fn reads_a_port() {
        assert_eq!(
            parse_port("8080\n").expect("8080 is a port"),
            8080,
            "the port is parsed"
        );
    }
}
