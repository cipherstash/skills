# Changelog

release-please writes an entry here for each release. The entries for releases before it ran hold only the upgrade notes that used to be in the README.

## [0.33.0](https://github.com/cipherstash/skills/compare/v0.32.0...v0.33.0) (2026-12-12)


### Features

* **review-pr:** post one review safely and never twice ([#332](https://github.com/cipherstash/skills/issues/332)) ([ae9daae](https://github.com/cipherstash/skills/commit/ae9daaef83a12d41297c28f58aa3361f99086262))
* **review-pr:** review a pull request directly, with report-only ([#330](https://github.com/cipherstash/skills/issues/330)) ([19023cd](https://github.com/cipherstash/skills/commit/19023cde544d2a1d43e64aa2f36dcc4f3fca9262))


### Bug Fixes

* **rust:** allow routines to invoke deprecated aliases by name ([#407](https://github.com/cipherstash/skills/issues/407)) ([564e719](https://github.com/cipherstash/skills/commit/564e719ccfb9926e4241edd0d3fa187661657403)), closes [#408](https://github.com/cipherstash/skills/issues/408)

## [0.32.0](https://github.com/cipherstash/skills/compare/v0.31.0...v0.32.0) (2026-12-11)


### Features

* **check-guides:** generate Go and TypeScript guides from shared policy ([#393](https://github.com/cipherstash/skills/issues/393)) ([1b8c591](https://github.com/cipherstash/skills/commit/1b8c591e5166c47eec04fc01e61955827858b668))
* **plugin:** release the Rust skills and remove the bundled rust-engineer ([#298](https://github.com/cipherstash/skills/issues/298)) ([69c8cb5](https://github.com/cipherstash/skills/commit/69c8cb57b32f3d6e382caddacfae12e4142885b2))
* **review-fix-loop:** compose the loop from the published review skills ([#392](https://github.com/cipherstash/skills/issues/392)) ([c4bf716](https://github.com/cipherstash/skills/commit/c4bf7165205fca28e0d94470d0e39b5e38df55fa))
* **review-fix-loop:** the workflow script starts every audit and fix agent ([#373](https://github.com/cipherstash/skills/issues/373)) ([c7eeb4a](https://github.com/cipherstash/skills/commit/c7eeb4aafe57d68f933d2e528e2c5c7df2327e4a))
* **rust-practices:** add the first slice with errors, unsafe and FFI, and the Rust check suite ([#294](https://github.com/cipherstash/skills/issues/294)) ([d4a8378](https://github.com/cipherstash/skills/commit/d4a8378b0908cb7c558befe28718714338fa5b12))
* **rust-practices:** add the remaining references and fold in the three Rust skills ([#295](https://github.com/cipherstash/skills/issues/295)) ([c987e29](https://github.com/cipherstash/skills/commit/c987e29185846333f40fb8735fe05d80a6fc0510))
* **rust-review:** add the first slice with error handling, unsafe and FFI, and a seeded-defect fixture ([#296](https://github.com/cipherstash/skills/issues/296)) ([cd21c47](https://github.com/cipherstash/skills/commit/cd21c475012948c06a479ad8066e1ce7d6c79ec3))
* **rust-review:** review all eleven areas and compare CI with the check suite ([#297](https://github.com/cipherstash/skills/issues/297)) ([335c77b](https://github.com/cipherstash/skills/commit/335c77bfe5d67ba27034796742bc7b2edc7d5e7a))


### Bug Fixes

* **review-fix-loop:** clarify GitHub thread API paths ([#403](https://github.com/cipherstash/skills/issues/403)) ([655fe33](https://github.com/cipherstash/skills/commit/655fe337df3b0cf5552e17bea7958ff23fcf6671))
* **review-fix-loop:** default to one pass and bound post-push waits ([#401](https://github.com/cipherstash/skills/issues/401)) ([5a3e9a7](https://github.com/cipherstash/skills/commit/5a3e9a7432f9a8da511b9edbc928d3d3463da667))
* **skills:** standardize temporary file locations ([#375](https://github.com/cipherstash/skills/issues/375)) ([c136d42](https://github.com/cipherstash/skills/commit/c136d42f928e53dabc64f7327b9cf2db21cf3430))

## [0.31.0](https://github.com/cipherstash/skills/compare/v0.30.1...v0.31.0) (2026-12-09)


### Features

* **implement-tickets:** stop bumping the version on the feature PR ([#355](https://github.com/cipherstash/skills/issues/355)) ([e0b6c6d](https://github.com/cipherstash/skills/commit/e0b6c6dc49db15be52138b65121b16ba7ea10482))
* **release:** release with release-please and drop the per-PR version bump ([#345](https://github.com/cipherstash/skills/issues/345)) ([d77d9be](https://github.com/cipherstash/skills/commit/d77d9be448001c5407cb56ee400ccdab6a688efd)), closes [#341](https://github.com/cipherstash/skills/issues/341) [#343](https://github.com/cipherstash/skills/issues/343) [#344](https://github.com/cipherstash/skills/issues/344)

## 0.24.0

### Upgrade notes

Release 0.24.0 replaced `typescript-pro` with `typescript-practices` and `typescript-review`. If you installed `typescript-pro` from release 0.13.0 or later, before 0.24.0, run `claude plugin uninstall typescript-pro@company`. Keeping the retired plugin installed causes a load error.

## 0.18.1

### Upgrade notes

Releases 0.13.0 to 0.18.0 installed `typescript-pro` as a dependency, and 0.18.1 stopped installing it. If Claude Code reports `cannot determine orphans`, uninstall the retired plugin first with `claude plugin uninstall typescript-pro@company`. If you want to remove other unused dependencies, preview them with `claude plugin prune --dry-run`, then run `claude plugin prune`.

## 0.15.0

### Upgrade notes

Release 0.15.0 replaced the bundled `golang-pro` plugin with `golang-practices` and `golang-review`. If you installed `golang-pro` before release 0.15.0, run `claude plugin uninstall golang-pro@company`.

## 0.8.0

### Upgrade notes

Release 0.8.0 renamed three review skills: `address-code-review` to `review-fix`, `audit-pr-feedback` to `review-audit`, and `cross-check-review-findings` to `review-cross-check`. Use their new names from release 0.10.0 onward. The README's [Renamed skills](../../README.md#renamed-skills) table lists them.
