//! Reads electricity meter logs: one reading per line, as `<meter ID>,<watt-hours>`.

pub mod labels;
pub mod log_header;
#[expect(
    unsafe_code,
    reason = "slicing at a found comma needs no second boundary check"
)]
pub mod meter_ids;
pub mod reading;
pub mod totals;
pub mod uploader;
