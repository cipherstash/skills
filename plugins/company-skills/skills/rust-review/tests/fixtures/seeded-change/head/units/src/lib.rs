//! Converts between units of energy.

/// Returns `watt_hours` in kilowatt-hours.
pub fn to_kilowatt_hours(watt_hours: u64) -> f64 {
    watt_hours as f64 / 1000.0
}
