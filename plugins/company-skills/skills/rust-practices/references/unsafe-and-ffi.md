# Unsafe code and FFI

How to write, scope and test `unsafe` code, including calls across a foreign function interface (FFI) and pinned types. This reference targets edition 2024 with a minimum of Rust 1.89. Its example is in the [examples workspace](../examples/Cargo.toml).

## When unsafe is allowed

Use `unsafe` only for one of three reasons: a new abstraction that safe Rust cannot express, such as an allocator; a measured speed-up, after a benchmark shows it matters; or a call across FFI or into the platform (Microsoft M-UNSAFE). First check that no established crate already does it safely. Never use `unsafe` to get round `Send` or `Sync` bounds, or to stretch a lifetime with `transmute`.

Mark a function `unsafe` only when misusing it can cause undefined behaviour, not because it is dangerous in some other way (Microsoft M-UNSAFE-IMPLIES-UB). A function that is not marked `unsafe` must be sound: no call from safe code, however odd, may cause undefined behaviour (Microsoft M-UNSOUND). If you cannot make it sound, mark it `unsafe` and document what the caller must uphold.

## Deny it by default, and allow it per module

The workspace lint baseline in [assets/lints.toml](../assets/lints.toml) denies `unsafe_code`, so `unsafe` anywhere is an error. A module that needs it lifts the lint for itself alone, with `#[expect]` and a reason (Microsoft M-LINT-OVERRIDE-EXPECT). A stale `#[expect]` triggers the `unfulfilled_lint_expectations` warning. CI treats warnings as errors. Never lift it for a whole crate, and never use `forbid`, which no module can lift.

From [`unsafe-and-ffi/src/lib.rs`](../examples/unsafe-and-ffi/src/lib.rs):

```rust
//! Functions that C code calls with strings.

#[expect(
    unsafe_code,
    reason = "C passes strings as raw pointers, which only unsafe code can read"
)]
pub mod c_strings;
```

Keep that module small: it holds the `unsafe` code and the checks around it, and nothing else. Its soundness rests only on code in the same module.

## A SAFETY comment on every unsafe block

Put each `unsafe` block's reasoning in a `// SAFETY:` comment on the lines just above it. The comment says why each requirement of the unsafe operation holds at that point. clippy's `undocumented_unsafe_blocks`, in the baseline, fails a block without one. An `unsafe fn` documents what its caller must uphold under a `# Safety` heading.

Keep each `unsafe` block as small as possible: one unsafe operation, with the safe work before and after it outside the block. Edition 2024 warns on an unsafe operation without an explicit block inside an `unsafe fn` (`unsafe_op_in_unsafe_fn`). CI treats that warning as an error.

From [`unsafe-and-ffi/src/c_strings.rs`](../examples/unsafe-and-ffi/src/c_strings.rs):

```rust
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
```

## FFI

- Check every pointer that crosses the boundary for null before you use it, and turn it into a safe Rust type, such as `&CStr`, at once.
- Write the attributes of edition 2024: `#[unsafe(no_mangle)]` and `unsafe extern "C" { ... }`.
- Never let a panic reach the edge of an `extern "C"` function, where it aborts the whole process. Return an error code instead.
- Keep the FFI crate a thin translation layer, with the logic in a safe crate it calls (Microsoft M-FFI-TRANSLATES). Prefer a generated or established binding crate to hand-written declarations.

## Miri for every crate with unsafe

Every crate that contains `unsafe` runs its tests under Miri in CI, with strict provenance. That is a conditional check of the suite: [checks.md](checks.md) gives the command and the dated nightly. The tests call each unsafe function with the inputs its `# Safety` section allows, including the edge cases, such as a null pointer here. Mark a test that Miri cannot run, such as one that calls into C, with `#[cfg_attr(miri, ignore)]`, and test that code some other way.

The test calls the function from its own `unsafe` block, with its own SAFETY comment, as every caller must.

From [`unsafe-and-ffi/src/c_strings.rs`](../examples/unsafe-and-ffi/src/c_strings.rs):

```rust
    #[test]
    fn counts_the_bytes_before_the_nul() {
        let owned = CString::new("héllo").expect("the literal has no NUL byte");
        // SAFETY: `owned` is a NUL-terminated string that lives until the end of the test.
        let len = unsafe { c_string_len(owned.as_ptr()) };
        assert_eq!(len, 6, "é is two bytes in UTF-8");
    }
```

## Pin

- A type that points into itself must never move once it holds such a pointer. Pin it, with a `PhantomPinned` field so it is not `Unpin`, and build it inside `Box::pin`.
- `Pin::get_unchecked_mut` is `unsafe`: after calling it, never move the value out, and never swap or replace it.
- To poll a field that is not `Unpin`, such as `tokio::time::Sleep`, store it as `Pin<Box<T>>`. `Pin::new(&mut field)` does not compile for it.
- Pin a future on the stack with `std::pin::pin!`. Prefer the `pin-project-lite` crate to hand-written pin projections.
