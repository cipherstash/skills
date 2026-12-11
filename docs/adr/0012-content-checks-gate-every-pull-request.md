# Content checks gate every pull request

Status: accepted, 2026-11-30. Superseded in part by [ADR 0022](0022-releases-are-made-by-release-please.md), 2026-12-09: the version bump check is replaced by a check that only the Release PR changes the version. Amended 2026-12-10 by [ADR 0023](0023-check-generated-guides-and-their-links.md): CI checks guide freshness, and template links are checked after rendering.

Until now, CI checked this repository's text only through `scripts/validate.py`. That covered manifests, skill names and descriptions, the SKILL.md length, behavior cases, and links inside SKILL.md to files that exist. Outside SKILL.md, only CONTRIBUTING.md's own links and anchors were checked, by a script test. No other link or anchor was checked. Frontmatter was parsed by hand, so a folded `description: >-` passed as a 2-character description. Nothing made a skill change raise the version, though with a pinned `version` users stay on their cached copy until the string changes. Another repository's agent-documentation checks showed what was missing. We decided which **content checks** (see GLOSSARY) this repository runs. ADR 0002 already makes CI the gate, and ADR 0001 already defines when a version is pinned. Both hold here.

- **No baseline.** A content check passes on the pull request that adds it. Whatever its first run finds is fixed in that pull request, and never recorded as accepted debt.
- **Links and anchors.** remark-validate-links checks every relative link and anchor in every tracked Markdown file, `.claude/skills/` included. It runs through remark-cli with remark-frontmatter and remark-gfm, so frontmatter is not read as Markdown and anchors follow GitHub's heading slugs. It runs with `--frail`, because without it a broken link only warns and the job still passes. An npm lockfile pins all four packages. The link and anchor check replaces the link-resolution test in `scripts/tests/test_contributing_links.py`, so only one checker decides whether an anchor exists. That file keeps its tests of what CONTRIBUTING.md says. The exemption in AGENTS.md covers only the authoring rules and `validate.py`. `validate.py` stops checking that a link target exists, and keeps failing a link that escapes its skill directory, because a skill's paths resolve from its own directory and other skills are invoked by name.
- **Frontmatter.** `validate.py` parses SKILL.md frontmatter with PyYAML. A parse error, a duplicate key, or a `name` or `description` that is not a string fails. A published skill may use only the portable keys (`name`, `description`, `license`, `compatibility`, `metadata`, `allowed-tools`) and the Claude Code keys we use (`argument-hint`, `user-invocable`, `disable-model-invocation`). Adding a key to that list is a reviewed change.
- **Version bump.** A pull request into `main` that changes anything under `plugins/company-skills/` must raise every manifest's version above `main`'s. There is no opt-out. Pull requests into other branches, such as a language's integration branch, are not checked. The `main` ruleset makes the `validate` job a required status check and requires a branch to be up to date before it merges, so the check always compares against the latest `main`.
- **Agent instructions.** `AGENTS.md` stays at or under 200 lines, the size Claude Code's guidance gives for an instruction file. A `CLAUDE.md` holds only the line `@AGENTS.md`, so every Claude Code version reads the same guidance, and a check keeps it that way.
- **Descriptions.** Each description stays at or under 1,024 characters. The CI job summary reports the total for all skills, with no threshold, as ADR 0001 does for coverage.
- **Claude Code's validator.** A pinned Claude Code runs `claude plugin validate --strict` on the marketplace root and on `plugins/company-skills`. Run from the marketplace root alone, it does not open the plugin's skill files.

Two checks are left for later issues. One checks that the scripts a skill names exist; it first needs a rule for what counts as naming one. The other runs behaviour evals with `claude plugin eval`. That calls a model, so it needs credentials and a cost cap, and its results vary. It would run on a schedule, not as a pull request gate.

## Considered options

- **lychee, run offline with fragment checks.** Rejected: in our tests it read YAML frontmatter as Markdown, so a link in a skill's `description` failed and an anchor that exists only in frontmatter passed. It also skips `.claude/` without `--hidden`, and fails every root-relative link without `--root-dir`.
- **Our own link checker.** Rejected: a 122-line checker matched GitHub's results in our tests, but it approximates CommonMark with regular expressions, so we would maintain a Markdown parser and its fixtures.
- **A label that skips the version bump.** Rejected: anyone who can label a pull request could bypass a gate, and ADR 0002 makes CI the gate.
- **A merge queue, or a manual step, instead of the up-to-date rule.** Rejected: a merge queue needs a `merge_group` trigger and more workflow changes, and a manual step depends on every author remembering it.
- **Only portable frontmatter keys.** Rejected: we would lose argument hints and skills hidden from the menu or the model, such as `implement-tickets`. company-skills reaches cloud sessions through the organisation sync, and its skills with these keys load there.
- **A byte limit for AGENTS.md, or a limit on all descriptions together.** Rejected: neither number has a source. The skill listing's budget is set by the host, and other plugins share it.
- **A CLAUDE.md symlink.** Rejected: it breaks on Windows checkouts, and Claude's Edit and Write tools refuse to write through one.

## Consequences

The plugin includes its tests, so even a change to those tests requires a version bump. Two pull requests cannot merge with the same version. Pull request checks do not run again when another change merges into `main`. The up-to-date rule requires the remaining pull request to merge in `main`. If that pull request still uses the same version, the check fails until the author bumps it again.

Every pull request into `main` must update its branch if another pull request merges first, even if neither changes the plugin.

Under the no-baseline rule, the pull request that adds a check must fix any problem the check finds on its first run. That pull request takes the next version that no open pull request has claimed.

CI installs Node and two more pinned tools, remark-validate-links with its plugins and Claude Code, and each pin needs moving from time to time. The link and anchor check does not check raw HTML links, such as `<a href>`. The repository has none today. A skill that uses a Claude Code key cannot be uploaded to claude.ai as a standalone skill without removing that key first.
