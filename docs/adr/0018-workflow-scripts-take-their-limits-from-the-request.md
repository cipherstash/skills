# Workflow scripts take their limits from the request

Status: accepted, 2026-12-03. Workflow audit of #220. Partly superseded 2026-12-14 by [ADR 0029](0029-the-session-coordinates-ticket-builds-and-fix-loops.md): there are no workflow scripts, queues or workflow resumes. The `agents` setting and its default of 4, the rule for continuing an open pull request, and the rule on permission prompts still hold, for the session.

implement-tickets and review-fix-loop are Claude Code workflow scripts. A person starts each one by typing its command, and the skill passes the command's settings to the script in the Workflow tool's `args` object, as JSON values. An audit against the Claude Code workflow documentation on 2 December 2026 raised questions about how these scripts run. This ADR records the answers.

- **How many agents run at once comes from the request.** implement-tickets takes an `agents` setting, typed like its other settings (`agents 12`, beside `rounds 5`), with a default of 4. The skill passes it in `args` as a number. The runtime's own cap still applies on top of it: 16 agents, or 2 fewer than the machine's CPUs when that is lower, set only in the session's environment. The script keeps its own queue because the runtime's cap cannot be set from a prompt.
- **A resume reruns most of a run.** The runtime replays saved results in the order agents started, and implement-tickets' queue starts agents in the order earlier ones finish, so the order can differ on a resume. The steps that build, open pull requests and post reviews first check for their own earlier work, so a rerun mostly finds it instead of repeating it. SKILL.md says this, and that a fresh run with `base <branch>` picks up the open pull requests instead. Fixing the start order is left to #251 and #252, which rewrite this code.
- **No guard for the 1,000-agent limit.** The limit is per run, counting nested fix loops. A ticket whose pull request comes back clean uses about 10 agents, and the worst case is 35 to 40, so a run reaches the limit at about 25 worst-case tickets. A run that hits it fails partway, and the failure is caught and logged like any failed agent.
- **implement-tickets continues an open pull request from this repository, whoever opened it.** A pull request from a fork is never continued. Anyone who could push to the branch already has write access.
- **Permission prompts are left to the person's settings.** A workflow's prompts carry no user authority, so a push or a post can stop at a prompt or be refused. Each skill's SKILL.md names the steps that push and post, and says an unattended run needs them allowed. A refused push is reported with its reason.

## Considered options

- **Drop the script's cap and rely on the runtime's.** Rejected: the cap could then change only in the environment, never from the prompt.
- **Keep the cap fixed at 4.** Rejected: changing it would mean editing the script.
- **Start agents in a fixed order now, or run each ticket's steps inside the runtime's `parallel()`.** Rejected for now: the first makes tickets wait on unrelated earlier tickets, the second fits waiting on a blocker badly, and #251 and #252 rewrite this code anyway.
- **Stop before building when the projected agent count passes 1,000.** Rejected: code for a case that has not happened.
- **Continue only pull requests opened by trusted people.** Rejected: write access already decides who can push to the branch.
- **Ship an allow list in this repository's `.claude/settings.json`.** Rejected: it does not travel with the plugin, and it widens what every session in the repository may do.

## Consequences

implement-tickets and its SKILL.md gain the `agents` setting. The first unattended run in a session may still stop once at a permission prompt. A resume costs agents but repeats little work.
