# Step: correctness and edge cases

Area 2, high priority. Read this, and rust-practices' `references/errors.md` and `references/ownership-and-traits.md`, before checking that the changed code does what it says. The practices references hold the rules and working examples. This file says what to look for in a change, what evidence shows it, and what is not a finding. The step finds defects by reading the code. The review compiles nothing, so it never runs the tests or clippy: it quotes CI's results on the head commit as evidence.

## Contents

- [Documented behaviour](#documented-behaviour)
- [Edge cases](#edge-cases)
- [Other correctness defects](#other-correctness-defects)
- [Evidence](#evidence)
- [Severity](#severity)
- [Not a finding](#not-a-finding)

## Documented behaviour

For each function the change adds or alters, read what it promises: its doc comment, its name, its `# Errors` and `# Panics` sections, and the tests that call it. Then read the body and check that it keeps the promise for every input its signature allows, empty input included, not only the ones the tests use. A function whose body does something else for some input is a finding: name the input, what the documented behaviour says, and what the code does instead.

Follow callers that the change alters too. A function whose behaviour stayed the same but whose callers now pass it a value it was not written for, such as an empty slice or a negative offset, is a finding at the call.

## Edge cases

Try each of these against every changed function that takes input:

- **Empty input**: an empty string, slice, iterator, or map. Look for `[0]`, `.first().unwrap()`, a division by a length, and a loop that assumes one pass.
- **Overflow**: arithmetic on integers the caller controls. Release builds wrap on overflow with no panic, and debug builds panic. Look for `+`, `-`, `*`, and `as` casts that narrow or change sign, where `checked_add`, `saturating_sub`, or `try_from` was needed. A sum over input of any length can overflow.
- **Slicing a string**: `&s[..n]`, `&s[a..b]`, and `split_at(n)` panic when `s` is shorter than `n` bytes, or when byte `n` falls inside a character that takes several bytes, such as `é`. A byte offset from a count, a constant, or input reaches both. rust-practices' `references/ownership-and-traits.md` says to cut at a character with `char_indices`, or to use `get(..n)` or `split_at_checked`. Name a short input and a multi-byte input that reach the panic.
- **Slices and indexes**: `v[i]` and `&v[a..b]` with an index from input, and `windows`, `chunks`, or `step_by` with a size that can be zero.
- **Boundaries**: an off-by-one in a range (`..` against `..=`), a comparison that should include its end, and the first and last element of a loop.

## Other correctness defects

- A `match` that a `_` arm makes silently wrong when a variant is added, where the variants needed handling one by one.
- A `PartialEq`, `Hash`, or `Ord` implementation that disagrees with another, such as two values equal but hashing apart.
- A `Drop` that does work which can fail or block, with nowhere to report it.
- A value moved or cloned so that a later update goes to the copy and not the original.
- A `build.rs` that writes outside `OUT_DIR`, or reads files it does not list with `cargo::rerun-if-changed`.
- A feature that compiles only with another feature on, when CI's features check has no result.

A panic in library code also belongs to error handling. Report it once, under the area whose rule it breaks most directly: an `unwrap()` under error handling, a slice or index that panics under correctness.

## Evidence

Quote the lines read and the input that triggers the defect, with the path it takes through the code. CI's test result on the head commit is evidence when a test there reaches the defect: quote the failing test and its message. CI's clippy result is evidence when a lint such as `indexing_slicing`, `string_slice`, or `arithmetic_side_effects` is on for the crate. CI's features check shows a feature combination that fails to build. When CI has no result, the finding rests on reading, and the report says so.

## Severity

- `critical`: realistic input from outside the program reaches wrong data that is stored or sent, or a panic in a service's request path.
- `major`: a panic or a wrong result for input the caller controls, such as a short string or an empty list.
- `minor`: an edge case that only a caller breaking a documented precondition reaches.

## Not a finding

- An input the function's type cannot hold, such as a negative `u32`.
- A panic on input that a check just above rules out, such as slicing after testing the length in bytes and `is_char_boundary`.
- Overflow on a value with a bound the code establishes, such as a count of items held in memory added to a `u64`.
- A different algorithm that gives the same results.
- Behaviour in code the change neither adds nor makes reachable.
