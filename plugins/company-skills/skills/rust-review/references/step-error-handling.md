# Step: error handling

Area 1, high priority. Read this, and rust-practices' `references/errors.md`, before reviewing the change's error handling. When the change touches a crypto or HTTP boundary, read rust-practices' `references/security-crypto.md` too: its opaque-error rule overrides the context rules below there. The practices reference holds the rules and working examples. This file says what to look for in a change, what evidence shows it, and what is not a finding. The step finds defects by reading the code. The review compiles nothing, so it never runs clippy: it quotes CI's clippy result on the head commit as evidence.

## Contents

- [Panics in library code](#panics-in-library-code)
- [Errors returned without context](#errors-returned-without-context)
- [Ignored results](#ignored-results)
- [Other error-handling defects](#other-error-handling-defects)
- [Evidence](#evidence)
- [Not a finding](#not-a-finding)

## Panics in library code

Library code is any crate another crate depends on: a crate with a `lib.rs`, and the modules it declares. Look in every changed line of library code, outside `#[cfg(test)]` modules and tests, for `unwrap()`, `expect()`, `panic!`, `todo!`, `unimplemented!`, and `unreachable!` on a path input can reach. Look also for indexing (`v[i]`, `&s[a..b]`) and arithmetic that can panic or overflow on a value the caller controls.

Follow the value to where it comes from. When the caller, a file, or the network controls it, name an input that makes it panic, such as a line with no comma or an empty slice. A panic in a library unwinds through the caller, which cannot handle it as an error, and in an `extern "C"` function it aborts the process. With such an input, the finding is `major`; `critical` when the panic is reached by untrusted input in a service, where it takes the process down. With no input that reaches it, such as an `expect()` on an invariant the code just checked, cite the rule and make it `minor`. An `expect()` with a good message is still a panic.

## Errors returned without context

Look for an error that reaches the caller with the information it needs stripped out:

- `map_err(|_| ...)` that drops the source error, so the cause is lost, except at a crypto or HTTP boundary, as [Not a finding](#not-a-finding) says.
- In an application, a `?` on an I/O or parse error with no `.context()` or `.with_context()`, so the message says "No such file or directory" but not which file.
- A library that returns `anyhow::Error`, `Box<dyn Error>`, or a `String` in a public signature, where callers need to tell one failure from another.
- A new variant whose message says only "failed", with the cause in no field.

The consequence is an operator or caller who cannot tell what failed. Name the call and the message the user would see. With no caller that acts on the error, the rule alone makes it `minor`.

## Ignored results

Look for an ignored `Result`, one the change drops: `let _ = <call returning Result>;`, `.ok();` as a statement, `.unwrap_or_default()` on a failure the caller needed to know about, or an `if let Ok(..)` with no `else` on a write, a flush, or a send. Follow what the code does next when the call fails: reports success, leaves a partial file, or loses a message. That consequence makes it `major`. A drop with a comment whose reason holds, such as a best-effort cleanup, is not a finding.

## Other error-handling defects

rust-practices' `references/errors.md` also covers these. Report them when the change introduces them:

- A public error enum that is not `#[non_exhaustive]`, or loses it, when the crate is published: a new variant then breaks callers' matches.
- A secret, key, token, or plaintext placed in an error message or field.
- An error logged and then returned, so one failure is reported twice.
- A builder's `build()` that panics or returns the client's runtime error type.

## Evidence

Quote the line and the code path that shows the consequence. CI's clippy result on the head commit is evidence when the crate's lints turn on `unwrap_used`, `expect_used`, `panic`, `indexing_slicing`, or `let_underscore_must_use`: quote the lint, its file and line, and the run. Rust's own `unused_must_use` warns on a `Result` dropped without `let _ =`, so a clean CI run with warnings as errors shows only that none is dropped that way. When CI has no clippy result, the finding rests on reading, and the report says so. A test that CI ran and that shows the panic is evidence too; quote it from CI's log.

## Not a finding

- `unwrap()` and `expect()` in tests, examples, benchmarks, `build.rs`, or `main` of a binary, where a panic is how the program fails.
- An `expect()` on an invariant the code establishes just above it, with a message that says why it holds, in application code.
- A hand-written error type in place of `thiserror`, when it is typed and keeps its source.
- Error message style: capitalisation, punctuation, or wording. That belongs to the naming and style area.
- Error handling in code the change neither adds nor makes reachable.
- An error made opaque on purpose at a crypto or HTTP boundary, as rust-practices' `references/security-crypto.md` requires: `map_err(|_| Unspecified)`, one variant with no cause for bad padding, a bad MAC, and a wrong key alike, or a generic 401, 403, or 500. Separate causes there would be a padding oracle, so never ask for the cause back. Logging the detail internally is fine.
