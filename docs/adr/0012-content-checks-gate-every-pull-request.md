# Content checks gate every pull request

Status: accepted, 2026-11-30

Until now, CI checked this repository's text only through `scripts/validate.py`. That covered manifests, skill names and descriptions, the SKILL.md length, behaviour cases, and links inside SKILL.md to files that exist. Nothing checked links elsewhere, or any `#anchor`. Frontmatter was parsed by hand, so a folded `description: >-` passed as a 2-character description. Nothing made a skill change raise the version, though with a pinned `version` users stay on their cached copy until the string changes. Another repository's agent-documentation checks showed what was missing. We decided which **content checks** (see GLOSSARY) this repository runs. ADR 0002 already makes CI the gate, and ADR 0001 already requires pinned tools and no baseline. Both hold here.

- **Links and anchors.** A pinned lychee, run with `--offline --include-fragments`, checks every relative link and anchor in every tracked Markdown file, `.claude/skills/` included. If lychee gets an anchor wrong compared with GitHub, and no setting fixes it, a tested Python checker in `scripts/` replaces it, and this ADR is amended in the same pull request. The exemption in AGENTS.md covers only the authoring rules and `validate.py`. `validate.py` stops checking that a link target exists, and keeps failing a link that escapes its skill directory, because files outside the plugin are not copied to users.
- **Frontmatter.** `validate.py` parses SKILL.md frontmatter with PyYAML. A parse error, a duplicate key, or a `name` or `description` that is not a string fails. A published skill may use only the portable keys (`name`, `description`, `license`, `compatibility`, `metadata`, `allowed-tools`) and the Claude Code keys we use (`argument-hint`, `user-invocable`, `disable-model-invocation`). Adding a key to that list is a reviewed change.
- **Version bump.** A pull request into `main` that changes anything under `plugins/company-skills/` must raise every manifest's version above `main`'s. There is no opt-out. Pull requests into other branches, such as a language's integration branch, are not checked.
- **Agent instructions.** `AGENTS.md` stays at or under 200 lines, the size Claude Code's guidance gives for an instruction file. A `CLAUDE.md` holds only the line `@AGENTS.md`, so every Claude Code version reads the same guidance, and a check keeps it that way.
- **Descriptions.** Each description stays at or under 1,024 characters. The CI job summary reports the total for all skills, with no threshold, as ADR 0001 does for coverage.
- **Claude Code's validator.** A pinned Claude Code runs `claude plugin validate --strict` on the marketplace root and on `plugins/company-skills`. Run from the marketplace root alone, it does not open the plugin's skill files.

Two checks are left for later issues. One checks that the scripts a skill names exist; it first needs a rule for what counts as naming one. The other runs behaviour evals with `claude plugin eval`. That calls a model, so it needs credentials and a cost cap, and its results vary. It would run on a schedule, not as a pull request gate.

## Considered options

- **Our own link checker.** Rejected: the parser we already have and the one in the other repository both misread valid Markdown, such as root-relative links, percent-encoded paths and frontmatter.
- **A label that skips the version bump.** Rejected: anyone who can label a pull request could bypass a gate, and ADR 0002 makes CI the gate.
- **Only portable frontmatter keys.** Rejected: we would lose argument hints and skills hidden from the menu or the model, such as `implement-tickets`. company-skills reaches cloud sessions through the organisation sync, and its skills with these keys load there.
- **A byte limit for AGENTS.md, or a limit on all descriptions together.** Rejected: neither number has a source. The skill listing's budget is set by the host, and other plugins share it.
- **A CLAUDE.md symlink.** Rejected: it breaks on Windows checkouts, and Claude's Edit and Write tools refuse to write through one.

## Consequences

Every change to the plugin raises the version, even one that touches only tests, because tests ship with the plugin. Two open pull requests that claim the same version cannot both merge: the second fails once the first lands, and has to bump again. When a new check's first run finds problems in a skill, the fixes go in the same pull request as the check, as ADR 0001 requires. That pull request takes the next version that no open pull request has claimed. CI installs two more pinned tools, lychee and Claude Code, and each pin needs moving from time to time. A skill that uses a Claude Code key cannot be uploaded to claude.ai as a standalone skill without removing that key first.
