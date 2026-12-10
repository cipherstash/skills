//! Totals over a whole meter log.

use crate::reading::parse_reading;

/// Returns the total energy, in watt-hours, of the readings in `log`, one reading per line.
pub fn total_watt_hours(log: &str) -> u64 {
    log.lines()
        .map(|line| parse_reading(line).unwrap().watt_hours)
        .sum()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn adds_the_watt_hours_of_every_line() {
        assert_eq!(
            total_watt_hours("M-7,1200\nM-8,300"),
            1500,
            "1200 + 300 watt-hours"
        );
    }

    #[test]
    fn an_empty_log_totals_zero() {
        assert_eq!(total_watt_hours(""), 0, "no lines, no energy");
    }
}
