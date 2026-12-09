# Changelog

release-please writes an entry here for each release. The entries for releases before it ran hold only the upgrade notes that used to be in the README.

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
