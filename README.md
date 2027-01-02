# CipherStash skills for Codex and Claude Code

Use `company-skills` to turn GitHub tickets into stacked draft pull requests, review an existing PR, or fix review findings and failing CI. You decide when to mark PRs ready and merge them.

[Install](#install-and-try-a-skill) · [Core commands](#core-commands) · [Workflow](#from-decision-to-merge) · [All skills](#available-skills) · [Update](#update-the-plugin)

## Core commands

Use issue or PR numbers in the current repository, or paste GitHub URLs. Separate multiple targets with spaces.

| Task | Codex | Claude Code |
| --- | --- | --- |
| [Build a stack](plugins/company-skills/skills/implement-tickets/SKILL.md) from one or more issues | `$implement-tickets 56 57` | `/company-skills:implement-tickets 56 57` |
| [Review one PR](plugins/company-skills/skills/review-pr/SKILL.md) without posting | `$review-pr 42 report-only` | `/company-skills:review-pr 42 report-only` |
| [Fix feedback and CI](plugins/company-skills/skills/review-fix-loop/SKILL.md) on one or more PRs | `$review-fix-loop 456 457` | `/company-skills:review-fix-loop 456 457` |

**Ticket builds and fix loops push signed commits and update GitHub.** A review posts one comment review by default. Keep `report-only` to avoid posting. To preview a build, ask “Plan the tickets for spec 56 without building them.”

### Parameters

Append options after the numbers or URLs. For example, `$implement-tickets 56 agents 2 rounds 3` limits the run to two concurrent agents and up to three fix rounds per PR.

| Option | Applies to | What it controls |
| --- | --- | --- |
| `agents <n>` | All three | Maximum concurrent delegates, including nested delegates. Defaults to 4, subject to host limits. |
| `rounds <n>` | Build and fix | Maximum fix rounds per PR. Defaults to 1. |
| `report-only` | Review | Return the report without writing to GitHub. |
| `only <reviewer,...>` | Review | Narrow the selected reviewers to a list such as `only correctness,go`. Other names are `spec`, `typescript`, `python`, `rust`, `security` and `generic-<language>` (for example, `generic-sql`). |
| `base <sha> head <sha>` | Review | Pin both commits with full 40-character SHAs. By default the review reads the head from the PR and the base from its target branch. |

## From decision to merge

An **architecture decision record (ADR)** explains a design choice and why it matters. A **spec** is a GitHub issue describing the outcome. Link relevant ADRs from the spec, split the work into **tickets** as sub-issues, and record which tickets block others.

Give `implement-tickets` the spec number to build only its open `ready-for-agent` children. **Naming an open ticket with no children approves it directly**, regardless of its label.

```mermaid
flowchart TD
  S["Spec and approved tickets"] --> B["Build one draft PR per ticket"]
  B --> R["review-pr · independent review"]
  R --> F["review-fix-loop · audit feedback and CI"]
  F -->|Fix needed and rounds left| P["Check, sign and push fixes"]
  P --> F
  F -->|Report results| T["Assemble the stack and check changed commits"]
  T --> H["You mark PRs ready, review and merge"]
```

### Agents and worktrees

Your session coordinates the work. Independent tickets can build in parallel. A dependent build can start when its blocker has an open PR. Each build gets a separate Git worktree, so agents can edit different branches without switching your checkout. To reuse a prepared worktree, ask “Build ticket 12 in /work/ticket-12.” For a single ticket, Orca can also link the issue to the current worktree at launch. Repeat the request to resume against the current GitHub state.

If Git can’t write its metadata, the run saves a read-only plan and retries the fetch with host approval when available. If access is still blocked, restore it and repeat the request with the reported progress file path.

`review-pr` gives independent reviewers the same commits in detached worktrees. They check correctness, the spec, relevant languages and security-sensitive changes. Separate agents challenge their findings before the coordinator checks existing feedback. Without subagents, builds can run serially, but the independent review stops and the run reports the gap. See the [agent diagrams](docs/coordination-map.md) for each step.

### Feedback and automated review

`review-fix-loop` audits the current head and resolves eligible threads. A fresh agent fixes confirmed problems introduced by the PR and failing CI. A separate agent publishes the fixes. The loop acts on comments from people with write access and automated reviewers identified by the repository’s review workflows at the base commit. It reports other feedback for a person to assess. To resume an interrupted allowance for PR 456, use `$review-fix-loop 456 resume <run-id>` in Codex or `/company-skills:review-fix-loop 456 resume <run-id>` in Claude Code, with the ID of the interrupted run or of a later resume of it.

**GitHub automation is separate from the review during a build.** This repository’s [Claude review workflow](.github/workflows/claude-review.yml) reviews PRs from the developers team when opened or reopened as ready, or when marked ready. Push reviews are off here. A team member can request a review even on a draft by selecting `cipherstash-agent` in **Reviewers** or starting a comment with `@cipherstash-agent review`. The fix loop never requests a review.

<details>
<summary>How to read a fix loop result</summary>

The loop checks the last pushed commit even at the round limit. A fix counts as verified when its CI passes. CI and a review triggered by the loop's push share a deadline 15 minutes after the push. A review triggered by another event, such as marking the pull request ready, gets up to 30 minutes from that event. A starting-head review whose findings still apply after a push uses the earlier of its original deadline and the first post-push deadline. Without a cancellable timer the session checks once and reports pending work.

Each PR gets one summary comment marked `complete` or `partial`. Check **Refuted, with evidence** for disputed findings left open. If a fixed finding returns, the loop retries it once if a round remains. A `merge conflict` or `CI missing` stops work on that PR. Rerunning audits the current head and updates the same comment.

</details>

### Stacked pull requests

Each PR targets the branch below it. For example, if ticket 58 depends on 57 and 57 depends on 56, the arrows show each PR’s base.

```mermaid
flowchart RL
  C["PR 58 · top"] --> B["PR 57"] --> A["PR 56 · bottom"] --> M["Default branch"]
```

Only the bottom PR carries closing lines for verified tickets. The build checks commits changed by stacking. The fix loop handles requested stack members bottom up and can work on unrelated PRs in parallel.

**Mark PRs ready from the bottom up.** Once the full stack is verified, reviewed and green, merge from the top PR. Merging the bottom alone can close tickets prematurely. If an existing stack targets a feature branch, review and merge its feature PR afterwards.

## Install and try a skill

Choose your agent below. Run the install commands in your terminal, then start a new session in the project you want to work on. Both agents install the plugin for your user account, so you can use it across projects.

### Codex

```sh
codex plugin marketplace add cipherstash/skills --ref main
codex plugin add company-skills@company
```

In chat, type `$` to pick a skill, or open `/skills` to browse. For example, paste this prompt into a project with a README:

```text
$company-skills:plain-language Rewrite the opening paragraph of README.md for a new contributor.
```

If your CLI lacks `plugin add`, restart the desktop app, open the Plugins Directory, choose **Company**, and install **Company Skills**.

### Claude Code

```sh
claude plugin marketplace add cipherstash/skills
claude plugin install company-skills@company
```

In chat, type the skill’s slash command followed by your request:

```text
/company-skills:plain-language Rewrite the opening paragraph of README.md for a new contributor.
```

### Requirements for GitHub workflows

Use Git 2.38 or later for stack rebases, Python 3.9 or later and authenticated `gh` 2.48 or later. Publishing needs a signing key and push access. The fix loop needs to read collaborator permissions. See [tool requirements](docs/skill-requirements.md) for language tools, downloads and Vanta credentials.

`implement-tickets` runs in both hosts. With `mattpocock-skills` installed, builders use its `tdd` skill and reviewers use its `code-review` skill. Without it, builders follow its steps themselves and the review is partial because it lacks the ticket check.

## Available skills

Alongside the [core commands](#core-commands), you can ask for a single task in your own words. Use `$company-skills:<name>` in Codex or `/company-skills:<name>` in Claude Code to choose a skill explicitly.

### Write and review code

| Language | Write code | Review a PR, branch, commit range or diff |
| --- | --- | --- |
| Go | [`golang-practices`](plugins/company-skills/skills/golang-practices/SKILL.md) | [`golang-review`](plugins/company-skills/skills/golang-review/SKILL.md) |
| Rust | [`rust-practices`](plugins/company-skills/skills/rust-practices/SKILL.md) | [`rust-review`](plugins/company-skills/skills/rust-review/SKILL.md) |
| TypeScript and JavaScript | [`typescript-practices`](plugins/company-skills/skills/typescript-practices/SKILL.md) | [`typescript-review`](plugins/company-skills/skills/typescript-review/SKILL.md) |

For changes in languages without a published specialist, use [`generic-review`](plugins/company-skills/skills/generic-review/SKILL.md). Pass a PR, branch, commit, range or patch. Add languages or review areas to narrow the scope.

- Codex with Company Skills installed → `$company-skills:generic-review Review the current branch's Python error handling`
- Claude Code with Company Skills installed → `/company-skills:generic-review Review the current branch's Python error handling`

Language reviewers read the change and use CI for test results. See [ADR 0017](docs/adr/0017-ci-is-the-record-and-reviews-run-none-of-the-changes-code.md).

### Issues, publishing, design and writing

| Skill | When to use it |
| --- | --- |
| `filing-github-issues` | [File an issue after checking for duplicates](plugins/company-skills/skills/filing-github-issues/SKILL.md). Ask for a draft to preview it. |
| `linking-github-issues` | [Use authenticated `gh` to set and verify issue dependencies, sub-issues and their order.](plugins/company-skills/skills/linking-github-issues/SKILL.md) |
| `authoring-pull-requests` | [Publish signed commits, open a draft PR or sync a stack](plugins/company-skills/skills/authoring-pull-requests/SKILL.md). It opens ready only when asked and stops if signing fails or re-signing would include someone else’s commits. |
| `aws-service-architecture` | [Design or review an AWS service.](plugins/company-skills/skills/aws-service-architecture/SKILL.md) |
| `plain-language` | [Edit prose for a specific audience](plugins/company-skills/skills/plain-language/SKILL.md). The skill stops without text and assumes a conservative reader when the audience is unclear. |

### Security findings

Both skills use Linear. Add `dry run` to preview the changes.

- [`vanta-triage`](plugins/company-skills/skills/vanta-triage/SKILL.md) syncs Vanta findings with Linear. Filter by severity or repository.
- [`vanta-remediate`](plugins/company-skills/skills/vanta-remediate/SKILL.md) patches dependencies and opens PRs. Pass one or more Linear issue IDs to select work.

### Internal skills

The core commands call these steps for you. You can also invoke a step directly when you only need part of a workflow.

| Skill | What it does |
| --- | --- |
| `review-correctness` | [Trace observable regressions](plugins/company-skills/skills/review-correctness/SKILL.md) with `$company-skills:review-correctness /absolute/worktree <base>...<head>` (Codex) or `/company-skills:review-correctness /absolute/worktree <base>...<head>` (Claude Code). Supply full commit IDs. Optionally append `Areas: boundaries, compatibility`. |
| `review-audit` | [Read-only check of existing feedback against the current PR head.](plugins/company-skills/skills/review-audit/SKILL.md) |
| `review-cross-check` | [Compare new findings with existing feedback](plugins/company-skills/skills/review-cross-check/SKILL.md). It stops if the PR or findings are missing. Use `review-post` to publish. |
| `review-post` | [Post a comment review](plugins/company-skills/skills/review-post/SKILL.md). Ask for a draft to preview it. |
| `review-resolve` | [Close threads that a current audit found addressed.](plugins/company-skills/skills/review-resolve/SKILL.md) |
| `review-fix` | [Apply and check fixes locally](plugins/company-skills/skills/review-fix/SKILL.md). Use `authoring-pull-requests` to commit and push. |
| `review-security` | [Review security](plugins/company-skills/skills/review-security/SKILL.md) with `$review-security` in Codex or `/company-skills:review-security` in Claude Code. Supply the worktree and full base and head SHAs. |
| `run-report` | [Summarise results and open problems in a private artifact or local Markdown report.](plugins/company-skills/skills/run-report/SKILL.md) |

[`using-github`](plugins/company-skills/skills/using-github/SKILL.md) supports the other skills. It has the GitHub rules and scripts they share, so you never need to start it.

<details>
<summary>Tools and Claude Code permissions</summary>

`review-post` posts when invoked unless you request a draft. It leaves approval to a person. To have Claude Code ask before posting or resolving, add these [permission rules](CONTRIBUTING.md#where-a-wanted-approval-goes) to `permissions.ask`.

```json
[
  "Bash(gh api --method POST repos/*/pulls/*/reviews*)",
  "Bash(gh api --method POST repos/*/pulls/*/comments/*/replies*)",
  "Bash(python3 *resolve_threads.py*)"
]
```

The rules rely on `--method POST` straight after `gh api`. The last rule also matches the script’s read-only head check.

`review-audit` and `review-cross-check` require Git, Python and authenticated `gh`.

| Reviewer | Optional tools |
| --- | --- |
| `generic-review` | Reads changes and available evidence without running language tools. |
| `golang-review` | Uses Go tools for context and runs none of the change's code. |
| `rust-review` | Can use rustfmt, cargo-deny, cargo-shear and semgrep. |
| `typescript-review` | Can fetch pinned tools with npm and the Go toolchain. |

</details>

For a direct review, replace the sample absolute worktree path and full base and head commit IDs with yours. Check out the head in that worktree. The optional `Areas` list narrows correctness coverage.

Codex

```text
$company-skills:review-correctness /tmp/review/worktree 0123456789abcdef0123456789abcdef01234567...89abcdef0123456789abcdef0123456789abcdef Areas: boundaries, compatibility
$company-skills:review-security /tmp/review/worktree 0123456789abcdef0123456789abcdef01234567...89abcdef0123456789abcdef0123456789abcdef
```

Claude Code

```text
/company-skills:review-correctness /tmp/review/worktree 0123456789abcdef0123456789abcdef01234567...89abcdef0123456789abcdef0123456789abcdef Areas: boundaries, compatibility
/company-skills:review-security /tmp/review/worktree 0123456789abcdef0123456789abcdef01234567...89abcdef0123456789abcdef0123456789abcdef
```

## Update the plugin

Run the commands for your agent, then start a new session. Both agents cache each release. The [changelog](plugins/company-skills/CHANGELOG.md) lists what changed in each release, and any upgrade steps.

### Update Codex skills

```sh
codex plugin marketplace upgrade company
codex plugin remove company-skills@company
codex plugin add company-skills@company
```

### Update Claude Code skills

```sh
claude plugin marketplace update company
claude plugin update company-skills@company
```

See the [migration guide](docs/migration.md) for retired plugins and renamed skills.

## Optional marketplace plugins

Install and update each extra plugin by name. For example, use `claude plugin install differential-review@company` in Claude Code or `codex plugin add differential-review@company` in Codex.

| Plugin | Use | Available in |
| --- | --- | --- |
| `differential-review` | Review a code change for security issues | Both agents |
| `insecure-defaults` | Audit code for unsafe default settings | Claude Code. Codex lists it but may expose no commands |
| `code-improver` | Review and fix skills, code, or pull requests in rounds | Claude Code |
| `plugin-dev` | Supply the reviewer that `code-improver` uses for skills | Claude Code |

### Bundled language practice skills

Claude Code also offers `python-pro` for Python coding guidance. Install it with `claude plugin install python-pro@company`, then run `/python-pro:python-pro` with your request.

## Develop locally

To try edits directly from a clone in Claude Code, run:

```sh
claude --plugin-dir ./plugins/company-skills
```

In Codex, use the clone as your marketplace source. Run these commands from the repository root:

```sh
codex plugin marketplace add .
codex plugin add company-skills@company
```

Use one source for the `company` marketplace at a time. After editing a local skill, remove and add the plugin again in Codex, then start a new session.

## Contribute

See the [contributor guide](CONTRIBUTING.md) to add a skill, test a change, or publish a release.

The Rust practice script tests match the references to their source examples and need no Rust toolchain. CI runs the [Rust check suite](plugins/company-skills/skills/rust-practices/references/checks.md) over those examples in the `rust-check-suite` job. That job also checks the review skill’s seeded-defect fixture. The fixture’s tool tests use cargo, clippy, and rustfmt from rustup, plus cargo-deny and cargo-shear. They skip locally unless you set `RUST_REVIEW_FIXTURE_TOOLS=1`. With it set, a missing tool fails the tests.

## License

The repository is licensed under the MIT License. See [LICENSE](LICENSE).

`plugins/code-improver` is a copy of Trail of Bits' `code-improver` plugin, licensed under CC BY-SA 4.0. See its [LICENSE](plugins/code-improver/LICENSE) and [UPSTREAM.md](plugins/code-improver/UPSTREAM.md).

`plugins/company-skills/skills/plain-language` is licensed under the Apache License 2.0, and some of its content is public sector information under the Open Government Licence v3.0. See its [LICENSE](plugins/company-skills/skills/plain-language/LICENSE) and [NOTICE](plugins/company-skills/skills/plain-language/NOTICE).

`plugins/company-skills/skills/golang-practices` adapts MIT-licensed material from [Jeffallan/claude-skills](https://github.com/Jeffallan/claude-skills). See its [LICENSE](plugins/company-skills/skills/golang-practices/LICENSE) and [NOTICE](plugins/company-skills/skills/golang-practices/NOTICE). `plugins/company-skills/skills/typescript-practices` does the same. See its [LICENSE](plugins/company-skills/skills/typescript-practices/LICENSE) and [NOTICE](plugins/company-skills/skills/typescript-practices/NOTICE).

`rust-practices` adapts MIT-licensed material from [Jeffallan/claude-skills](https://github.com/Jeffallan/claude-skills) and [Microsoft’s Pragmatic Rust Guidelines](https://github.com/microsoft/rust-guidelines). See its [LICENSE](plugins/company-skills/skills/rust-practices/LICENSE) and [NOTICE](plugins/company-skills/skills/rust-practices/NOTICE).

The plugin manifests declare the combined SPDX expression `MIT AND Apache-2.0 AND OGL-UK-3.0`.
