# Invoking a skill is the request for its outcome

Status: accepted, 2026-11-30

Company skills run in unattended runs, started by a schedule, a routine or a workflow, where nobody can answer a question. An audit of main at `4cf5b8d` found 40 places in 11 skills where a skill waited for a person: for approval before an action, for a choice, about something unexpected, or for a missing input. run-report turns each unanswerable question into a stop that fails the run, so those runs never reach their outcome.

So invoking a skill, by a person or an agent, is the request for the outcome its name states. No company skill holds an approval gate.

- A skill's outcome is never ambiguous: review-post posts a review, filing-github-issues files an issue. A skill stops at a draft only when the request explicitly asks for one. A pull request still opens as a draft. Ready is an override: the request says so explicitly, such as "open it ready".
- An approval a team really wants goes in the request, or in the host's permission settings, such as Claude Code's `permissions.ask` and `permissions.deny`. It never goes in a skill's text.
- A required input that is missing is a stop that names it. An input that is given but unclear takes the conservative reading, and the report says which reading it took.
- Something unexpected that the skill cannot settle without losing work, such as commits someone else pushed or a dirty worktree, is a stop. Where an action loses nothing, the skill takes it and reports it.
- An input counts as given when it is in the request, in the conversation from an earlier skill, or in a handoff file the request names. A workflow whose steps run in separate agents passes a handoff file's path. Arguments carry only short values, because long arguments can make a skill fail to load.

## Considered options

- **Keep the gates, and let the prompt pre-grant them.** Rejected: every workflow prompt must know every gate in every skill it loads. implement-tickets does this by hand today.
- **Keep the gates for people, and skip them when a skill detects an unattended run.** Rejected: detection is a guess, and a skill that behaves differently when watched is hard to test.
- **Ask about missing inputs when a person is present.** Rejected: it needs the same detection. In a chat, a stop that names the missing input reads like a question anyway.
- **Always take the most conservative action on something unexpected, and carry on.** Rejected: for foreign commits or a dirty worktree, no action is both safe and useful.
- **Default to a draft for anything others see, unless the request says to publish.** Rejected: a workflow would have to remember to say "post", which is an approval gate in disguise.
- **Pass inputs between skills only through handoff files.** Rejected: chaining skills in one chat would need an extra step. **Only through the conversation or pasted prompts.** Rejected: long pasted findings caused the truncation that PR #179 fixes.

## Consequences

No skill checks whether a person is present. The Vanta skills always take the path they take today in an unattended run, and report a filter or request they could not resolve. run-report treats every instruction to ask, from any skill, as a stop, whoever is present; once company skills hold no gates, that catches only third-party skills.

Each skill's outcome is the one its name states, so review-audit only reads and reports, and a separate review-resolve skill resolves the threads an audit found addressed. review-post posts comment reviews only: a request to approve or request changes still posts a comment review, and the report leaves the verdict to a person in GitHub.

Each skill's behaviour cases include a run with nobody present, and no case expects a wait. A person who wants a draft first says so in the request, or sets a permission rule.
