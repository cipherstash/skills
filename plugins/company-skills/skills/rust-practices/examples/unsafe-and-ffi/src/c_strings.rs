//! Reads C strings at the FFI boundary.

use std::ffi::{CStr, c_char};

/// Returns the length in bytes of the C string at `ptr`, or 0 when `ptr` is null.
///
/// # Safety
///
/// When `ptr` is not null, it must point to a NUL-terminated string that stays valid and unchanged for the call.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn c_string_len(ptr: *const c_char) -> usize {
    if ptr.is_null() {
        return 0;
    }
    // SAFETY: `ptr` is not null, and the caller guarantees that it points to a NUL-terminated string that stays
    // valid and unchanged for this call.
    let c_str = unsafe { CStr::from_ptr(ptr) };
    c_str.to_bytes().len()
}

#[cfg(test)]
mod tests {
    use std::ffi::CString;

    use super::c_string_len;

    #[test]
    fn counts_the_bytes_before_the_nul() {
        let owned = CString::new("héllo").expect("the literal has no NUL byte");
        // SAFETY: `owned` is a NUL-terminated string that lives until the end of the test.
        let len = unsafe { c_string_len(owned.as_ptr()) };
        assert_eq!(len, 6, "é is two bytes in UTF-8");
    }

    #[test]
    fn returns_zero_for_a_null_pointer() {
        // SAFETY: `c_string_len` accepts a null pointer.
        let len = unsafe { c_string_len(std::ptr::null()) };
        assert_eq!(len, 0, "a null pointer has no bytes");
    }
}
