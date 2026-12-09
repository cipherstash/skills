# Changelog

release-please writes an entry here for each release. The entries for releases before it ran hold only the upgrade notes that used to be in the README.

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
