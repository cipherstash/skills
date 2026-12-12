# Step: documentation

Area 10, low priority. Read this, and rust-practices' `references/documentation.md`, before reviewing the change's doc comments and doc examples. The practices reference holds the rules for rustdoc. This file says what to look for, what evidence shows it, and what is not a finding. The step finds defects by reading the code. The review compiles nothing, so it never runs `cargo doc` or the doctests: it quotes CI's doctest and rustdoc results on the head commit as evidence.

## Contents

- [Undocumented public items](#undocumented-public-items)
- [Doc comments that are wrong or incomplete](#doc-comments-that-are-wrong-or-incomplete)
- [Doc examples that fail](#doc-examples-that-fail)
- [Evidence](#evidence)
- [Severity](#severity)
- [Not a finding](#not-a-finding)

## Undocumented public items

A public item is one another crate can reach: a `pub` function, type, trait, module, constant, static, field, or variant in a library crate, reachable from the crate root. For each one the change adds, look for a `///` doc comment above it, or a `//!` comment at the top of a new module. An undocumented public item is a finding: name the item. A `pub` item in a private module that the crate does not re-export is not public.

## Doc comments that are wrong or incomplete

- A function that returns `Result` with no `# Errors` section, or one that does not name an error the function returns.
- A function that can panic with no `# Panics` section.
- An `unsafe fn` with no `# Safety` section: report it under unsafe and FFI.
- A doc comment the change makes untrue, such as a parameter it renames or a behaviour it changes without updating the comment.
- A link to docs.rs where an intra-doc link would do, or an intra-doc link to an item that no longer exists, which fails rustdoc with warnings as errors.

## Doc examples that fail

Every code block in a doc comment is a doctest. nextest does not run doctests, so the Rust check suite runs them as a check of their own. Report a doc example that fails from CI's doctest result on the head commit: quote the failing doctest, its file and line, and the error. Report a broken intra-doc link or another rustdoc warning from CI's rustdoc result on the head commit, the docs check, which builds the docs with warnings as errors. By reading, also report an example marked `ignore`, which never runs, or an example that uses a name it never defines, as rust-practices' `references/documentation.md` says. When CI has no doctest or rustdoc result for the head commit, a failing example rests on reading, and the report says so.

## Evidence

Quote the item's line and the lines above it. For a failing example, quote CI's doctest or rustdoc log on the head commit, with the run. CI's clippy result on the head commit shows an undocumented item when the crate turns on `missing_docs` or clippy's `missing_errors_doc` and `missing_panics_doc`: quote the lint, its file and line, and the run.

## Severity

- `major`: a doc comment that tells callers something untrue that leads them into a defect, such as an error it says is never returned.
- `minor`: everything else in this area: an undocumented public item, a missing section, or a failing doc example.

## Not a finding

- A private item, a test, or a binary crate's internals with no doc comment.
- Wording, grammar, or tone in a doc comment that is accurate.
- A missing `# Examples` section on an item that is not one of the crate's main types or functions.
