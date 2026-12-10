# Step: unsafe and FFI

Area 5, high priority. Read this, and rust-practices' `references/unsafe-and-ffi.md` and `references/napi-testing.md`, before reviewing the change's `unsafe` code, raw pointers, and calls across a foreign function interface (FFI). The practices references hold the rules and working examples. This file says what to look for in a change, what evidence shows it, and what is not a finding. The step finds defects by reading the code. The review compiles nothing, so it never runs clippy or Miri: it quotes CI's clippy result on the head commit and CI's Miri result on the head commit as evidence.

## Contents

- [Unsafe blocks with no SAFETY comment](#unsafe-blocks-with-no-safety-comment)
- [Unsafe wider than it needs to be](#unsafe-wider-than-it-needs-to-be)
- [A crate with unsafe and no Miri job](#a-crate-with-unsafe-and-no-miri-job)
- [Soundness and FFI](#soundness-and-ffi)
- [Evidence](#evidence)
- [Not a finding](#not-a-finding)

## Unsafe blocks with no SAFETY comment

List every `unsafe` block, `unsafe fn`, `unsafe impl`, and `unsafe extern` block the change adds or edits. For each block, look for a `// SAFETY:` comment on the lines just above it that says why each requirement of the unsafe operation holds there. For each `unsafe fn`, look for a `# Safety` section in its doc comment. A block with none is a finding, `minor` when the block is sound, as the rule alone is broken. Check the soundness yourself: read the operation's documented requirements and show that they hold, or name the input that breaks them, which makes it a soundness finding below.

A SAFETY comment that the code no longer matches, because the change moved a check or widened the block, is the same finding.

## Unsafe wider than it needs to be

Look for an `unsafe` block that holds more than the one operation that needs it, such as a loop or a parse around a single pointer read, and for `#[expect(unsafe_code)]` or `#[allow(unsafe_code)]` on a whole crate, or on a module that holds much more than the unsafe code. A wide block hides which line the SAFETY argument covers, and lets later edits add unsafe operations nobody argued for. Report it as `minor`, naming the one operation that needs `unsafe`. Also report `unsafe` used for none of the three reasons rust-practices allows: a new abstraction, a measured speed-up, or FFI. Safe code that does the same is the fix.

## A crate with unsafe and no Miri job

rust-practices requires every crate that contains `unsafe` to run its tests under Miri in CI. Find each crate the change adds `unsafe` to, and look for a CI step that runs `cargo miri test` over it. When the change brings the crate's first `unsafe` code in, by adding a block or lifting `unsafe_code`, and no Miri job covers the crate at the head, report a `minor` finding at the line that brings it in, citing the rule. For a lint override on a module, use the module declaration the attribute applies to. When the crate already had `unsafe` at the base with no Miri job, omit that pre-existing gap.

## Soundness and FFI

Report these when the change introduces them, with the input that triggers them:

- A safe function that can cause undefined behaviour for some input: an unchecked index, a pointer that can be null or dangling, a slice built from a length the caller controls, `transmute` to stretch a lifetime, or `Send` or `Sync` implemented by hand for a type that is not. Undefined behaviour is `critical` when realistic input reaches it, as its harm is unbounded.
- An `extern "C"` function that can panic, which aborts the process at the boundary.
- A pointer from C used before it is checked for null.
- Edition 2024 attributes missing on a crate at edition 2024: `#[no_mangle]` instead of `#[unsafe(no_mangle)]`, or `extern "C" {}` instead of `unsafe extern "C" {}`. CI's build fails on these, so quote it.
- For a napi-rs crate, the rules in rust-practices' `references/napi-testing.md`: error codes that cross the boundary unmapped, and handles used after they are consumed.

## Evidence

Quote the block and the lines that establish or break its requirements. CI's clippy result on the head commit shows a block with no SAFETY comment when the crate's lints turn on `undocumented_unsafe_blocks`, as rust-practices' lint baseline does: quote the lint, its file and line, and the run. CI's Miri result on the head commit shows undefined behaviour that a test reaches: quote the error and its test. When CI has neither, the finding rests on reading, and the report says so. Read the Miri step too: a test marked `#[cfg_attr(miri, ignore)]` that covers the new block means Miri does not check it.

## Not a finding

- An `unsafe` block with a SAFETY comment whose argument holds.
- `unsafe` code that the change neither adds, edits, nor makes reachable from new callers.
- A wrapper or binding crate's generated `unsafe`, such as from `bindgen`, that the change regenerates without edits.
- A test's own `unsafe` call with a SAFETY comment.
