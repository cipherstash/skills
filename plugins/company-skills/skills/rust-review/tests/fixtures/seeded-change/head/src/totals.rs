//! Totals over a whole meter log.

use std::collections::BTreeSet;

use crate::reading::parse_reading;

/// Returns the total energy, in watt-hours, of the readings in `log`, one reading per line.
pub fn total_watt_hours(log: &str) -> u64 {
    log.lines()
        .map(|line| parse_reading(line).unwrap().watt_hours)
        .sum()
}

/// Returns the meter IDs in `log`, each once, in sorted order.
pub fn distinct_meters(log: &str) -> BTreeSet<String> {
    let mut meters = BTreeSet::new();
    for line in log.lines() {
        let fields: Vec<String> = line.split(',').map(str::to_owned).collect();
        if let Some(meter) = fields.first() {
            meters.insert(meter.clone());
        }
    }
    meters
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

    #[test]
    fn lists_each_meter_once() {
        assert_eq!(
            distinct_meters("M-8,1\nM-7,2\nM-8,3"),
            BTreeSet::from(["M-7".to_owned(), "M-8".to_owned()]),
            "M-8 appears twice and is listed once"
        );
    }
}
