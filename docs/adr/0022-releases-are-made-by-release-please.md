# Releases are made by release-please

Status: accepted, 2026-12-09. Supersedes the version bump check in [ADR 0012](0012-content-checks-gate-every-pull-request.md).

Claude Code and Codex cache an installed plugin by the `version` in its manifests, so users get a change only when the version changes. Under ADR 0012, every pull request into `main` that changed `plugins/company-skills/` had to raise the version, so every merge was a release. Two pull requests could not merge with the same version, and a spec's work needed a feature PR whose main job was to carry the bump (#341).

release-please now makes releases. On each push to `main`, `.github/workflows/release.yml` runs it, and it keeps one Release PR open. The Release PR collects the changes merged since the last release, raises the version in the three plugin manifests, and adds the changes to `plugins/company-skills/CHANGELOG.md`. Merging it tags `v<version>` and publishes a GitHub Release. A maintainer merges it whenever they want a release. release-please counts only commits that touch `plugins/company-skills/`. It shows `feat`, `fix`, `docs` and `revert` commits in the changelog, so a text-only change to a skill, or the revert of a released change, is still released. The version stays below 1.0, and a breaking change raises the minor version. The workflow uses a token from the release GitHub App, because a pull request opened with `GITHUB_TOKEN` starts no workflows, so the Release PR would never run the required `validate` check.

We decided three things:

- **Squash merges only, with the pull request title as the commit title.** release-please reads every commit on `main`, so a merge or rebase would bring in each commit of a branch, unchecked. With squash merges, the title is the only commit message that matters. `scripts/check_pr_title.py` runs in the `validate` job and fails a title that does not follow Conventional Commits. The job runs again when a title is edited.
- **Only the Release PR changes the version.** `scripts/check_release_version.py` fails a pull request into `main` that changes the version in any plugin manifest, unless its head branch starts with `release-please--`. This also catches `code-improver`'s Finalize step, which raises the target plugin's version by default. Its vendored copy is not patched. Run it on company-skills with `version_bump: false`. The check trusts the branch name. Anyone who can push a branch can name one `release-please--`, but the pull request still needs a review to merge. `validate.py` still checks that the three manifests hold the same version.
- **Installs stay on `main`.** Both marketplaces install from `main`. A cached install keeps the released version, because the hosts offer an update only when the version changes. But a fresh install between a merge and its release gets content that is not released yet, under the old version. If that gap ever matters, the fix is a `release` branch that the release workflow moves to each tag. Users would add the marketplace with `claude plugin marketplace add cipherstash/skills#release` or `codex plugin marketplace add cipherstash/skills --ref release`. Every existing user would have to remove the marketplace and add it again, which uninstalls its plugins, so we have not done this.

## Considered options

- **Keep the bump on every pull request, and add tags and a changelog from it.** Rejected: release-please works out the version itself, so it would raise the version a second time on top of each pull request's bump. It also keeps the problem of two pull requests that cannot merge with the same version.
- **Check every commit message, not the title.** Rejected: with squash merges only the title reaches `main`, and checking every commit would make authors rewrite history.
- **A `release` branch now.** Rejected for now, for the reasons above.

## Consequences

Pull requests no longer need a version bump, so several can merge without updating each other. A feature PR groups a spec's tickets and carries their Closes lines. It no longer carries a bump.

Every title into `main` must name a type. A merged change reaches users only after a maintainer merges the Release PR. A fresh install from `main` can hold unreleased content under the released version.

The release workflow needs the release GitHub App's client ID as the repository variable `RELEASE_APP_CLIENT_ID` and its private key as the secret `RELEASE_APP_PRIVATE_KEY` (#342).
