//! One reading from a meter log.

use std::fmt;
use std::num::ParseIntError;

/// One line of a meter log.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct MeterReading {
    /// The meter's ID, the text before the comma.
    pub meter: String,
    /// The energy the meter recorded, in watt-hours.
    pub watt_hours: u64,
}

impl MeterReading {
    /// Returns the energy the meter recorded, in kilowatt-hours.
    pub fn kilowatt_hours(&self) -> f64 {
        self.watt_hours as f64 / 1000.0
    }
}

/// Why a line of a meter log could not be read.
#[derive(Debug, Clone, PartialEq, Eq)]
#[non_exhaustive]
pub enum MeterReadingError {
    /// The line has no comma between the meter ID and the watt-hours.
    MissingComma,
    /// The watt-hours are not a whole number.
    BadWattHours(ParseIntError),
}

impl fmt::Display for MeterReadingError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::MissingComma => f.write_str("the line has no comma"),
            Self::BadWattHours(_) => f.write_str("the watt-hours are not a whole number"),
        }
    }
}

impl std::error::Error for MeterReadingError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::MissingComma => None,
            Self::BadWattHours(error) => Some(error),
        }
    }
}

/// Reads one line of a meter log, `<meter ID>,<watt-hours>`.
///
/// # Errors
///
/// Returns [`MeterReadingError::MissingComma`] when the line has no comma, and
/// [`MeterReadingError::BadWattHours`] when the watt-hours are not a whole number.
pub fn parse_reading(line: &str) -> Result<MeterReading, MeterReadingError> {
    let (meter, watt_hours) = line
        .split_once(',')
        .ok_or(MeterReadingError::MissingComma)?;
    let watt_hours = watt_hours
        .trim()
        .parse()
        .map_err(MeterReadingError::BadWattHours)?;
    Ok(MeterReading {
        meter: meter.trim().to_owned(),
        watt_hours,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reads_a_meter_and_its_watt_hours() {
        assert_eq!(
            parse_reading("M-7, 1200"),
            Ok(MeterReading {
                meter: "M-7".to_owned(),
                watt_hours: 1200,
            }),
            "the meter ID is the text before the comma, and the watt-hours the number after it"
        );
    }

    #[test]
    fn reports_a_line_with_no_comma() {
        assert_eq!(
            parse_reading("M-7 1200"),
            Err(MeterReadingError::MissingComma),
            "a line with no comma is an error, not a panic"
        );
    }
}
