# Step: dependency management

Area 9, medium priority. Read this, and rust-practices' `references/dependencies.md`, before reviewing the dependencies the change adds, removes, or updates. The practices reference holds the rules for adding and updating a dependency, and for cargo-deny and cargo-shear. This file says what to look for, what evidence shows it, and what is not a finding. The step finds defects by reading the code, `Cargo.toml`, and `Cargo.lock`, with cargo-deny and cargo-shear from step 5 for context. The review compiles nothing, and installs none of the change's dependencies: CI's results for cargo-deny and cargo-shear on the head commit are the gate.

## Contents

- [What to read](#what-to-read)
- [What to report](#what-to-report)
- [Evidence and tools](#evidence-and-tools)
- [Severity](#severity)
- [Not a finding](#not-a-finding)

## What to read

List each change to `[dependencies]`, `[dev-dependencies]`, `[build-dependencies]`, `[workspace.dependencies]`, and `[patch]` in every `Cargo.toml`, and each crate whose version or source changes in `Cargo.lock`, with `git diff <trusted>..<head> -- '*Cargo.toml' '*Cargo.lock'`. Read them as text: reading runs nothing.

## What to report

- **Known advisories**: a crate in `Cargo.lock` at the head with a RustSec advisory, from cargo-deny's advisories check when the network is allowed, or CI's result. Report it when the change adds the crate or moves it to the affected version. Name the advisory ID and the fixed version. A crate the change does not touch that has an advisory is CI's to fail, and the report quotes CI's result.
- **Banned licences or sources**: a new crate whose licence is not on the trusted `deny.toml`'s `allow` list, a git or registry source the trusted `deny.toml` does not list, a wildcard version, or a banned crate. cargo-deny's licences, bans and sources checks show these offline, with the trusted `deny.toml`.
- **Unused dependencies**: a dependency the change adds that no code uses, from cargo-shear's output or CI's result. rust-practices says to remove it, or to list it under `[package.metadata.cargo-shear] ignored` with a comment when it is used only through a macro or a build script.
- **A broad update**: a `Cargo.lock` change that moves many crates at once in a change that is about something else, from a bare `cargo update`. rust-practices says to update one dependency at a time, on purpose.
- **A heavy or duplicate crate** for a small job the standard library or a crate already in the tree does, or a second version of a crate the workspace already has, which cargo-deny reports as a warning.
- **A raised `rust-version`** in a patch release, which breaks users on an older compiler: report it under breaking changes too, once.

## Evidence and tools

- cargo-deny's licences, bans and sources checks, run offline with the trusted `deny.toml` in step 5: quote each error with its crate.
- cargo-deny's advisories check, only when the network is allowed: quote the advisory ID.
- cargo-shear, run offline in step 5: quote the crate it reports and the manifest that declares it.
- CI's results on the head commit for the advisories, licences, bans and sources check and the unused dependencies check, as `checks.md` describes. When a context tool did not run, CI's result is the evidence, and the tool not run is a limit.

A change that adds `ignore` entries to `deny.toml`, relaxes its bans, licences or sources, or lists a crate under cargo-shear's `ignored` with no reason, weakens a check: step 6 reports it as a `major` finding under testing and coverage.

## Severity

- `critical`: an advisory with a known exploit in a crate on a path that handles untrusted input.
- `major`: a new advisory, a banned licence, or an unknown source.
- `minor`: an unused dependency, a broad update, a duplicate version, or a heavy crate for a small job.

## Not a finding

- An advisory, licence, or source problem in a crate the change neither adds nor updates. CI reports it.
- A dependency cargo-shear reports that the change already lists under `ignored` with a reason that holds.
- A version requirement written as `1` or `1.2` rather than `1.2.3`: Cargo reads both as a caret requirement.
