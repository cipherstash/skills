# Repository guidance

Every rule for working in this repository lives in it, in files such as this one, [CONTRIBUTING.md](CONTRIBUTING.md), [GLOSSARY.md](GLOSSARY.md), the ADRs in `docs/adr/`, `docs/agents/`, and the skills in `plugins/company-skills/skills/` and `.claude/skills/`. A new rule goes through an issue and a pull request. Agent memory holds no rules.

Every published skill lives once, in `plugins/company-skills/skills/`; Codex and Claude Code both publish from that directory. Skills for working on this repository live in `.claude/skills/` and are not published.

When adding, changing, renaming, or releasing a published skill, follow [CONTRIBUTING.md](CONTRIBUTING.md). The change is done when it meets every authoring rule and behavior case, the README's installation and invocation instructions are current for both hosts, and `python3 scripts/validate.py` (it needs PyYAML; CONTRIBUTING.md's Validation section shows how to install it) and the link and anchor check in CONTRIBUTING.md's [Content checks](CONTRIBUTING.md#content-checks) pass. Skills in `.claude/skills/` are exempt from the authoring rules and from `scripts/validate.py`. Of the content checks in CONTRIBUTING.md, only the link and anchor check covers them, so their links and anchors are checked too. A review of a pull request that changes a published skill, including the Claude review routine's, applies [Reviewing a skill change](CONTRIBUTING.md#reviewing-a-skill-change). A language's ticket PRs, stacked on its feature PR, leave the README to its release ticket PR, as CONTRIBUTING.md's pull request rules say.

To build a language's skills (`<lang>-practices`, `<lang>-review`, and its check suite), read and follow `.claude/skills/building-language-skills/SKILL.md`.

Ask Claude Code or Codex to implement the approved tickets for a spec to run the phases in the session. In Claude Code, to build a spec's approved tickets into a stack of reviewed draft PRs, a person types `/company-skills:implement-tickets <spec number>`. The published `implement-tickets` skill starts the workflow script that ships inside it, and its Fix phase runs the `review-fix-loop` script from the same plugin, so company-skills 0.24.0 or later must be installed. The installed copy is cached, so to try an edit to the script, start the session with `claude --plugin-dir <clone>/plugins/company-skills`. Without the Workflow tool, as in Codex, the skill runs the same phases from the session (`references/in-session.md`).

[docs/coordination-map.md](docs/coordination-map.md) shows which agents each coordinating skill (`implement-tickets`, `review-fix-loop`, `review-audit`, `review-fix`) starts, in a workflow and in a session. A change to the agents a coordinating skill starts updates its diagram in the same pull request, as CONTRIBUTING.md says.

## Agent skills

### Issue tracker

Issues are tracked in GitHub Issues on `cipherstash/skills`. See `docs/agents/issue-tracker.md`.

### Triage labels

The five default triage labels: `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one `GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.
