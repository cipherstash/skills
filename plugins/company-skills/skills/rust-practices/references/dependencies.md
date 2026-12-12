# Dependencies

How to add, update and check a Rust workspace's dependencies. This reference targets edition 2024 with a minimum of Rust 1.89. It has no code examples: the cargo-deny template is [assets/deny.toml](../assets/deny.toml), and [checks.md](checks.md) has the commands CI runs.

## Adding a dependency

- Add a dependency only when it does real work that the standard library and the workspace's existing dependencies do not. Each one is code you ship and must keep up to date.
- Check it first: that it is maintained, how widely it is used, its licence, how many crates it pulls in, and whether it has RustSec advisories.
- Declare a version that several crates share once, under `[workspace.dependencies]`, and use `dep.workspace = true` in each crate.
- Give each requirement a version, never `*`. cargo-deny's `wildcards = "deny"` rejects a wildcard.
- Turn off default features you do not need, with `default-features = false`, so fewer crates are built.
- Put a dependency that only some users need behind a feature, as [api-design.md](api-design.md) says.
- Commit `Cargo.lock` for every workspace, libraries included, and build with `--locked` in CI so the build uses exactly what was reviewed.
- Take crates from crates.io only. A git dependency or another registry must be listed under `[sources]` in `deny.toml` first.

## Updating

Update one dependency at a time, on purpose: `cargo update --package <crate>`, or `cargo update --package <crate> --precise <version>` for an exact version. Read its changelog, then build and test. Never run a bare `cargo update` in a pull request that is about something else: it moves every crate in `Cargo.lock` at once, and a reviewer cannot see which change broke what.

A version bump that crosses a major version, or a `0.x` minor version, can break the API. Do it in a pull request of its own.

## cargo-deny

Start each workspace's `deny.toml` from [assets/deny.toml](../assets/deny.toml). The suite runs all four of its checks:

- **advisories**: a RustSec advisory against any crate in `Cargo.lock` fails the check, and so does a yanked version. Fix it by updating the crate.
- **licenses**: every dependency's licence must be on the `allow` list. Add a licence only after checking that it suits how the crate ships. Allow a licence for one crate alone with an `exceptions` entry, as the template does for libfuzzer-sys.
- **bans**: wildcards are denied, and two versions of one crate are reported as a warning.
- **sources**: crates.io only, unless the source is listed.

The rule for an advisory that has no fixed version waits on [#110](https://github.com/cipherstash/skills/issues/110), which is still open. This reference sets no rule for it, and the template has no `ignore` entries.

## cargo-shear

cargo-shear reports a dependency that a crate declares but does not use. Remove it. A dependency used only through a macro or a build script may need to be kept: list it under `[package.metadata.cargo-shear] ignored`, with a comment saying why.

## Breaking changes in your own crates

A published crate follows semantic versioning. [checks.md](checks.md) runs cargo-semver-checks on each published crate, which reports a breaking change in a minor or patch release. Raising a crate's `rust-version` can break users on an older compiler: raise it in a minor release, never a patch release, and say so in the changelog.
