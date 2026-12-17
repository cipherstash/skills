# Company Skills migration guide

[Update the plugin](../README.md#update-the-plugin) to use the current commands.

## Updating an older Claude Code installation

If you still have a retired plugin installed, including if it was installed as a dependency, uninstall it to stop Claude Code reporting a load error:

- `typescript-pro`: run `claude plugin uninstall typescript-pro@company`. Company Skills now provides `typescript-practices` and `typescript-review`.
- `rust-engineer`: run `claude plugin uninstall rust-engineer@company`. Company Skills now provides `rust-practices` and `rust-review`.
- `golang-pro`: run `claude plugin uninstall golang-pro@company`. Company Skills now provides `golang-practices` and `golang-review`.

If Claude Code reports `cannot determine orphans`, uninstall the retired plugin first. If you want to remove other unused dependencies, preview them with `claude plugin prune --dry-run`, then run `claude plugin prune`.

The [changelog](../plugins/company-skills/CHANGELOG.md) says which releases each step applies to.

## Renamed skills

Release 0.8.0 renamed three review skills. Use their new names from release 0.10.0 onward.

Use `rust-practices` in place of the three retired Rust convention skills. Their old names remain available for one release. The first Company Skills release after the one that introduces `rust-practices` removes all three aliases.

In Claude routine prompts, request `company-skills:rust-practices` by its full name. This selects the installed company skill even when the target repository has a skill with the same name.

| Old name | New name | Notes |
| --- | --- | --- |
| `stacking-pull-requests` | `authoring-pull-requests` | Use the new name for stack requests. The first release after the combined skill ships removes the alias |
| `address-code-review` | `review-fix` | Same task |
| `audit-pr-feedback` | `review-audit` | Same task |
| `cross-check-review-findings` | `review-cross-check` | Produces a report. Run `review-post` to publish the findings |
| `rust-sdk-dx` | `rust-practices` | Use its API design and documentation references |
| `rust-security` | `rust-practices` | Use its secrets, cryptography, and serialization references |
| `rust-testing` | `rust-practices` | Use its testing references |
