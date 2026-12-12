//! Functions that C code calls with strings.

#[expect(
    unsafe_code,
    reason = "C passes strings as raw pointers, which only unsafe code can read"
)]
pub mod c_strings;
