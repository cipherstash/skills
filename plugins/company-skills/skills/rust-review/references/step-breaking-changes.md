# Step: breaking changes

Area 11, low priority. Read this, and rust-practices' `references/api-design.md` and `references/dependencies.md` (its section on breaking changes in your own crates), before comparing the public API of the base and the head. This file says how to find the API changes, what counts as breaking, and when a version bump is needed. The step finds them by reading the code: the `pub` items in the diff. The review compiles nothing, so it never runs cargo-semver-checks, which builds rustdoc JSON and so compiles the change. It quotes CI's cargo-semver-checks result on the head commit, for a published crate, as evidence.

## Contents

- [What is public](#what-is-public)
- [Compare the public API](#compare-the-public-api)
- [What breaks callers](#what-breaks-callers)
- [Version bump](#version-bump)
- [Report](#report)
- [Evidence](#evidence)
- [Not a finding](#not-a-finding)

## What is public

The public API of a library crate is every item reachable from its root by another crate: `pub` items in public modules, items re-exported with `pub use`, their public fields and variants, trait methods, the crate's Cargo features, and its `rust-version`. `pub(crate)`, `pub(super)`, items in private modules that are not re-exported, tests, and binaries are not public.

## Compare the public API

Read the `pub` items in the diff: `git diff <base>..<head>` over each changed library crate's `.rs` files and `Cargo.toml`, and `git show <base>:<path>` for the full base file when a hunk does not show the whole item. List each public item that is removed, renamed, or changed in signature, fields, variants, or bounds, and each feature removed from `[features]`. A module removed or made private removes every item in it. A root commit has no base commit, as `target.md` says: list every public item at the head as added.

## What breaks callers

- A public item removed or renamed, or moved without a `pub use` at the old path.
- A function's signature changed: a parameter added, removed, or retyped, or a return type changed.
- A field or variant added to a public struct or enum that is not `#[non_exhaustive]`, or a public field removed or retyped. A struct with all public fields that callers build with a literal breaks when any field is added.
- `#[non_exhaustive]` added to a public type, which breaks callers' exhaustive matches and literals.
- A method added to a public trait that is not sealed, with no default, which breaks every implementation outside the crate.
- A derive or trait implementation removed, such as `Clone`, `Send`, or `Sync`, including one lost because a new field is not `Send`.
- A Cargo feature removed, or a default feature dropped.
- `rust-version` raised, which breaks users on an older compiler: rust-practices says to raise it in a minor release, never a patch release.

Additions are not breaking: a new function, a new method on a type, or a new variant on a `#[non_exhaustive]` enum.

## Version bump

Read `version` from the crate’s `Cargo.toml` at the base and head. Follow `version.workspace = true` and `publish.workspace = true` to `[workspace.package]` at each commit. A crate with `publish = false` or `publish = []` is unpublished. An MSRV-only change needs at least a minor release. For a breaking API change, use the first non-zero version component:

- At `1.0.0` or later, a breaking change needs a new major version.
- At `0.y.z`, a breaking change needs `y` raised, such as `0.3.0` to `0.4.0`.
- At `0.0.z`, every release may break.

When the head's version does not make the bump the change needs, note it beside the change: `version bump needed: <base version> to <version>`. A version raised later, at release, is fine when the repository's release process does so: say so in the note.

## Report

List every removed, renamed, or changed public item under `API changes` in the report, with the version note. Locate a breaking-change finding at the deleted line at the base or the changed line at the head:

- `major` for a published crate without the required bump, or when a crate in the same workspace stops compiling against it, quoting CI's build or test failure.
- `minor` for an unpublished crate without the required bump.

## Evidence

Quote the deleted or changed line at the base and the head. For a published crate, CI's cargo-semver-checks result on the head commit, the semver checks and publish dry run check, is evidence: quote each lint it reports, with the run. When CI has no result, the list rests on reading, and the report says so.

## Not a finding

- A change to a private item, `pub(crate)` item, test, or binary.
- An added item, or a new variant on a `#[non_exhaustive]` enum.
- A breaking change that the head already makes the required version bump for, unless CI shows a workspace consumer broke.
