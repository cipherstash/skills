# CipherStash skills for Codex and Claude Code

The `company-skills` plugin gives your coding agent CipherStash’s instructions for everyday engineering tasks. Use it to write code, review a pull request, file an issue, or edit a document in plain language.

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

## Available skills

You can also describe your task in your own words. Both agents can select a matching skill automatically.

[`using-github`](plugins/company-skills/skills/using-github/SKILL.md) supports the other skills. It has the GitHub rules and scripts they share, so you never need to start it.

### Write and review code

| Task | Skill |
| --- | --- |
| Write Go code using CipherStash conventions | [`golang-practices`](plugins/company-skills/skills/golang-practices/SKILL.md) |
| Review a Go change and get a verdict | [`golang-review`](plugins/company-skills/skills/golang-review/SKILL.md) |
| Write TypeScript or JavaScript in a TypeScript project | [`typescript-practices`](plugins/company-skills/skills/typescript-practices/SKILL.md) |
| Review a TypeScript change and get a verdict | [`typescript-review`](plugins/company-skills/skills/typescript-review/SKILL.md) |
| Write Rust code using CipherStash conventions | [`rust-practices`](plugins/company-skills/skills/rust-practices/SKILL.md) |
| Review a Rust change and get a verdict | [`rust-review`](plugins/company-skills/skills/rust-review/SKILL.md) |
| Design or review an AWS service | [`aws-service-architecture`](plugins/company-skills/skills/aws-service-architecture/SKILL.md) |
| Write, revise, or check prose for your readers | [`plain-language`](plugins/company-skills/skills/plain-language/SKILL.md) |

### Work with GitHub issues and pull requests

| Task | Skill |
| --- | --- |
| File a GitHub issue after checking for duplicates | [`filing-github-issues`](plugins/company-skills/skills/filing-github-issues/SKILL.md) |
| Link issues, branches, and pull requests | [`linking-github-issues`](plugins/company-skills/skills/linking-github-issues/SKILL.md) |
| Create a branch, sign commits, and open a draft pull request | [`authoring-pull-requests`](plugins/company-skills/skills/authoring-pull-requests/SKILL.md) |
| Build or update a stack of pull requests that depend on each other | [`stacking-pull-requests`](plugins/company-skills/skills/stacking-pull-requests/SKILL.md) |
| Review a pull request with independent reviewers and verifiers, in Codex or Claude Code | Type `/company-skills:review-pr 42` in Claude Code or `$review-pr 42` in Codex, adding `report-only` to post nothing, to run [`review-pr`](plugins/company-skills/skills/review-pr/SKILL.md) |
| Check which review comments still apply to the latest commit | [`review-audit`](plugins/company-skills/skills/review-audit/SKILL.md) |
| Compare new findings with feedback already on the pull request | [`review-cross-check`](plugins/company-skills/skills/review-cross-check/SKILL.md) |
| Publish a finished review as comments on the pull request | [`review-post`](plugins/company-skills/skills/review-post/SKILL.md) |
| Fix confirmed findings and run checks in your working tree | [`review-fix`](plugins/company-skills/skills/review-fix/SKILL.md) |
| Close review threads that an audit found addressed | [`review-resolve`](plugins/company-skills/skills/review-resolve/SKILL.md) |
| Work through feedback and failing checks in Codex or Claude Code | Ask “Keep working PR 456’s review feedback until it is clean” to run [`review-fix-loop`](plugins/company-skills/skills/review-fix-loop/SKILL.md) in the current session |

### Track security findings and report results

| Task | Skill |
| --- | --- |
| Keep Linear issues in sync with open Vanta findings | [`vanta-triage`](plugins/company-skills/skills/vanta-triage/SKILL.md) |
| Patch vulnerable dependencies and open pull requests | [`vanta-remediate`](plugins/company-skills/skills/vanta-remediate/SKILL.md) |
| Report what happened during a run and which problems it encountered | [`run-report`](plugins/company-skills/skills/run-report/SKILL.md) |

### Run ticket builds and review workflows

These commands can push commits and update pull requests. Replace the example number with your own.

| Task | Example command |
| --- | --- |
| Build a spec’s approved tickets into stacked draft pull requests, then review and fix them | Claude Code: `/company-skills:implement-tickets 123` · Codex: `$implement-tickets 123` |
| Run the same review and fix rounds as a multi-agent workflow | Claude Code: `/company-skills:review-fix-loop 456` |

<details>
<summary>Workflow requirements, permissions, and stopping conditions</summary>

| Skill | Behavior | How it starts |
| --- | --- | --- |
| `review-pr` | Review one PR at its pinned base and head with independent reviewers in agents of their own (correctness at medium effort, standards and the linked spec, each language the change touches, and security for mapped security paths), a separate verifier per reviewer, then `review-cross-check`; accounts for every finding and ends with a run report. Posts one comment review by default; `report-only` posts nothing. `only <reviewer,...>` keeps the named reviewers and `agents <n>` caps the agents running at once (4). The result says whether the review is complete or partial and which checklist areas it covered. Needs a host that can start subagents, Git, Python 3, and `gh`; stops before reviewing without delegation | Type `/company-skills:review-pr <PR>` in Claude Code or `$review-pr <PR>` in Codex, or ask to review a PR |
| `review-audit` | Read-only check of existing feedback against the latest commit | Explicit or automatic |
| `review-resolve` | Close threads an audit found addressed | Explicit or automatic |
| `review-cross-check` | Verify new findings and report which are new against existing PR feedback; reports only and names `review-post` as the next step, and stops when the PR or the findings are missing, or a named handoff file cannot be read. Takes findings from the conversation, the request, or a handoff file | Explicit or automatic |
| `review-fix` | Verify findings and fix confirmed defects, ending with the fixes in the working tree and the checks passing; run `authoring-pull-requests` to commit and push them | Explicit or automatic |
| `golang-review` | Review a Go change against a ten-area checklist, from error handling and concurrency to security, dependencies and breaking changes, ending in a verdict. It runs none of the change's code. `go vet`, `gofmt`, `go mod tidy -diff` and an exported-API comparison give it context | Explicit or automatic |
| `filing-github-issues` | File well-structured GitHub issues on CipherStash repos; stops at a draft only when you ask for one, and stops on a matching open or closed issue instead of filing a duplicate | Explicit or automatic |
| `authoring-pull-requests` | Branch, commit, and open draft pull requests with a consistent structure; opens ready only when you ask, and stops, pushing nothing, when signing fails or a range to re-sign holds someone else's commits | Explicit or automatic |
| `plain-language` | Write, rewrite, and review prose in plain language (ISO 24495 and GOV.UK), with a bundled checker; stops when the text is missing, and takes the conservative reader when the reader is unclear | Explicit or automatic |
| `implement-tickets` | Build a spec's `ready-for-agent` tickets into one GitHub stack of draft PRs on a feature PR, review each one, work its feedback through with `review-fix-loop`, and write a run report | Ask to implement the approved tickets for a spec, or use the Claude Code or Codex command above |
| `review-fix-loop` | Work one PR's review feedback through in rounds. From the first audit, resolve eligible threads before fixing confirmed findings within `severity` and `scope` (every severity about the change by default) and failing CI. Push and check CI and any due review. The workflow checks once. The session can wait until its deadline. Both publish a run report and one PR comment, which the session updates and marks `complete` or `partial` | Type `/company-skills:review-fix-loop <PR number>` in Claude Code for the workflow, or ask to keep working a PR's feedback until it is clean, in Claude Code or Codex, and the session runs the rounds |

`review-post` posts when invoked: it shows the target pull request, the reviewed commit, the head, and the full draft, then posts without waiting for approval. To see the draft without posting, ask for a draft, such as "draft the review for PR 42". It always posts a comment review. A request to approve or to request changes still posts the findings as a comment review, and the verdict is left to a person in GitHub. It stops, and posts nothing more, when the head moved since the review, another review appears while it posts, you have a pending review of your own on the pull request, or the pull request, the findings, or the reviewed commit is missing. After a moved head, re-verify the findings with `review-cross-check`. To have Claude Code ask before every review and reply it posts, add a `permissions.ask` rule, as [CONTRIBUTING.md](CONTRIBUTING.md#where-a-wanted-approval-goes) shows, that matches the `gh api` calls it posts with: `"ask": ["Bash(gh api --method POST repos/*/pulls/*/reviews*)", "Bash(gh api --method POST repos/*/pulls/*/comments/*/replies*)"]`. The rules rely on the skill writing `--method POST` straight after `gh api`; on a GitHub Enterprise host it puts `--hostname` after the endpoint, so they still match. It never calls `gh pr review`.

`review-resolve` resolves when invoked: invoking it is the request to resolve the threads a current `review-audit` report found addressed. It resolves them inside its script, `resolve_threads.py`, and posts a reply to a refuted thread only when the request asks. To have Claude Code ask first, add `permissions.ask` rules that match both: `"ask": ["Bash(python3 *resolve_threads.py*)", "Bash(gh api --method POST repos/*/pulls/*/comments/*/replies*)"]`. The first also matches the script's read-only head check, which it runs with no thread ids.

`authoring-pull-requests` and `filing-github-issues` require `gh` authenticated for the target repository, and `authoring-pull-requests` also requires Git with push access and a signing key. They reach GitHub only with `gh api`, and do not use the GitHub MCP server. Without `gh`, or where GitHub refuses the login, they stop and say so. `authoring-pull-requests` cannot mark an open draft ready. When you ask for that, it says that the pull request is still a draft, and you mark it ready on the pull request page.

`review-audit` and `review-cross-check` require Python 3, Git, and `gh` (2.48 or later) authenticated for the target repository; `review-resolve` requires Python 3 and `gh` (2.48 or later), and Git when it runs `review-audit` or is given a bare PR number. All three read a bare PR number from the repository at `origin`; pass the full URL for another repository. `review-post` requires `gh` and `python3` or `jq`. `golang-review` requires Git and the Go toolchain to run its context tools, and the GitHub MCP server or `gh` to review a pull request; without them it reviews by reading. When `golangci-lint` or `govulncheck` is not installed, it fetches it from the Go module proxy at the version `golang-practices` pins. `typescript-review` requires Git, and the GitHub MCP server or `gh` to review a pull request. When a tool of the TypeScript check suite is not installed, it fetches it with `npm`, or osv-scanner with the Go toolchain, at the version `typescript-practices` pins, with install scripts off. It never installs the change's own dependencies, so without them it reviews by reading. These are local CLI dependencies; the plugin does not bundle an MCP server.

`golang-review` never runs a change's tests and never builds it, as [ADR 0017](docs/adr/0017-ci-is-the-record-and-reviews-run-none-of-the-changes-code.md) says. CI owns check results. The review reports findings about the change, not CI status or skipped tools. A request to run tests is directed to CI. When a change touches the files or flags that would make one of its context tools run code from the repository, such as cgo or a golangci-lint config, the review skips that tool and continues by reading.

`rust-review` also runs none of the change’s code. It uses CI results from the reviewed commit as evidence for findings. It needs Git for local reviews and the GitHub connector or `gh` for pull requests. Its optional context tools are rustfmt from the stable Rust toolchain, cargo-deny, cargo-shear, and semgrep. It uses cargo-deny’s RustSec advisory database and semgrep’s `p/rust` ruleset only when the request allows network access. It reviews by reading when it cannot use those tools.

`stacking-pull-requests` requires Git and `gh` authenticated for the target repository. It uses GitHub's gh-stack extension where the extension is installed, or installs, and GitHub's GraphQL API works. Its `SKILL.md` names the gh-stack version it was checked with. When the extension is missing, it installs it with `gh extension install github/gh-stack` without asking, because asking for a stack is asking for the extension. Where GraphQL is refused, such as in a Claude Code cloud session, or the install fails, it builds and extends the stack with GitHub's REST API instead, and does not merge it. It never waits for an answer. Where going on would lose work, it stops and reports what would let it go on.

`linking-github-issues` requires `gh` authenticated for the target repository, and uses the GitHub MCP server's `issue_read`, `issue_write`, and `sub_issue_write` when they are available. Where GraphQL is refused, as in Claude Code cloud sessions, it makes every link except these: relates to, a linked branch, a duplicate without the MCP server, and a closing link for a pull request into a long-lived branch or needed before its retarget. For those it names the issue's sidebar. It runs these `gh` commands:

- `gh api repos/<owner>/<repo>` and `gh api repos/<owner>/<repo>/pulls/<number>`, to compare a pull request's base with the default branch and to add a `Closes #N` line;
- `gh api repos/<owner>/<repo>/issues/<number>/…`, to read an issue's REST id and to add, remove, and read blocked-by links and sub-issues;
- `gh api -X GET search/issues`, to read back a pull request's closing link;
- `gh api repos/<owner>/<repo>/branches/<name>`, to check whether a branch exists before a linked branch is created, and after a link to one is deleted;
- `gh api graphql`, only for a link that has no other route, and to list GitHub's mutations.

It never waits for an answer. It stops and names what is missing when a request names no kind of link, or gives a bare issue number with no current repository. Without a branch name, it derives one from the issue's number and title, and reports it.

The Vanta skills also need the Linear connector, read-only Vanta API credentials (`vanta-api.all:read`) with network access to `api.vanta.com` for `vanta-triage`, either as an environment network secret of type OAuth 2.0 client credentials for `api.vanta.com` or as `VANTA_CLIENT_ID` and `VANTA_CLIENT_SECRET`, and each target ecosystem's toolchain (`cargo`, `pnpm`/`npm`/`yarn`/`bun`, `go`, `poetry`/`uv`) for `vanta-remediate`. `vanta-remediate` also needs `git` push access to the target repos and an authenticated `gh` CLI (2.48 or later) for pull requests; it does not use the GitHub MCP server. Neither asks a question, and both behave the same whether a person is present or not, so they suit Claude Code routines. A `vanta-triage` filter that names no known repo or image runs as an unfiltered dry run, and a `vanta-remediate` request that names a package is reported as skipped only when no matching open Remediate issue exists and the repo or the fix version is missing; each report says what it could not resolve.

`plain-language` is ported from [auxesis/plain-language-skill](https://github.com/auxesis/plain-language-skill) under the Apache License 2.0; its `LICENSE` and `NOTICE` files carry the licence, the Open Government Licence credit for the GOV.UK material, and the changes made here. The port ships the skill and its checker, `scripts/check.py`, which needs Python 3.9 or later and no packages. It does not ship the upstream plugin's hooks, which add the rules to every session and send back chat replies that break them; install that plugin separately if you want them.

`implement-tickets` runs a Claude Code workflow script when Claude Code dispatches the slash command and the Workflow tool is available. The skill stages its own script and the installed `review-fix-loop` script in a temporary directory in the current project. Each PR's Fix phase starts the staged fix loop as a nested workflow. In chat or a scheduled task, ask “Implement the approved tickets for spec 56” to run the phases in the session. The default is four agents at once. `agents <n>` sets that number, within the runtime's own cap. Each nested fix loop's agents count toward it: the run holds up to four of its slots for a fix loop's whole run, as many as are free when the loop starts, and the loop runs no more agents at once than that. It never merges a PR or marks one ready. Without the Workflow tool, as in Codex (`$implement-tickets`) or a cloud scheduled task without it, the session runs the same phases itself and builds the same stack: builds run as subagents where the host has them, and one at a time in the session where it does not, each PR's review is a `review-pr` run that counts toward `agents`, and each PR's Fix phase is `review-fix-loop`'s in-session rounds. A host that cannot start subagents posts no review, and the report says those PRs were not reviewed. The session keeps a progress file under the clone's git directory, so typing the command again resumes an interrupted run, with GitHub deciding what exists. With no spec and no tickets, it stops and says it needs the spec issue number. `rounds <n>` sets the fix loop's fix-pass cap, 1 by default. Before the fix loop starts, the run posts its independent review to the PR, so the fix loop audits those findings with the rest; they count as trusted feedback only when the account the run posts as is trusted. Its PRs open as drafts, so their fixes are checked by CI only until a person marks them ready. The run report includes each fix loop's open findings, decisions and deviations. For a spec with more than one ticket, it first opens a draft feature PR into `main` from a feature branch, and the ticket PRs build on it; `feature-branch off` puts every `Closes` line on the bottom ticket PR instead. A spec with one ticket gets one PR into `main`. Tickets build in parallel, then the Stack phase puts them in one line, blockers first, and creates one GitHub stack over REST; the run report gives the order to mark PRs Ready, bottom up, and says to press Merge on the top PR once every PR is reviewed and green. Before each fix loop, both paths read CI once and continue to the audit. It needs Git and GitHub access for its agents, and what `review-fix-loop` needs. It also uses the `mattpocock-skills` plugin where it is installed, whose `tdd` and `code-review` skills its agents call. company-skills does not install it. Without it, the build agents follow its steps themselves: red, green, refactor. So does the workflow's review agent: a review of the diff against the ticket. Each records a deviation. In the session, no reviewer checks a PR against its ticket without the plugin, so each review is partial and the report says so.

`review-fix-loop` also runs a Claude Code workflow script that ships inside the skill. Type `/company-skills:review-fix-loop <PR number>` to start it. The model may also choose the skill for a request such as "keep working PR 118's review feedback until it is clean". Choosing a skill is not an opt-in to a multi-agent run, so the session then runs the rounds itself, without the workflow. Codex cannot run workflows, so in Codex the session always runs the rounds. Both routes take the same settings. Add `rounds <n>` to change the round cap (1), or `waits <n>` to limit CI-only waits in the session (default 3). All post-push waits share one 15-minute deadline. Add `reviewer <login>` to name the automated reviewer's account (`cipherstash-agent`). Its reviews count only when a review workflow at the PR's base commit names it, or when it has write access. Add `severity <critical|major|minor>` to set the lowest severity a round fixes (`minor` by default), and `scope <change|all>` to fix pre-existing findings in code the PR does not change as well (`change`). `severity minor scope all` fixes everything. Add `agents <n>` to change how many agents the run has active at once (4). Every agent counts, including those the skills the session runs start for it, and the runtime's own cap still applies.

Both routes act only on trusted feedback: failing CI, and comments from people with write access or from the repository's automated reviewers. The automated reviewers are the accounts that the review workflows at the PR's base commit post reviews as. Write access means admin or write, as GitHub's collaborator permission API reports it. That API counts the maintain role as write. Anyone else's feedback, including other GitHub App accounts, is listed in the report. A repository needs no setting for this. A finding counts as fixed only once CI on its commit has passed; until then the report calls its fix pushed, not fixed. Findings below the severity setting, and pre-existing findings unless the scope is `all`, go to the report only. Neither route requests a review, force-pushes, rebases, approves or merges, and both leave the PR's draft state as it was. Both need Git, `gh` authenticated for the repository and able to read its collaborators' permissions, and push access to the PR's branch.

When the session runs the rounds, in Claude Code or Codex, each round runs `review-audit` on the PR's current head, which gives every finding a stable id, its source links, trust and scope. It then passes a trust- and CI-filtered report to `review-resolve`, including on the first audit. A stale or incomplete filtered report resolves nothing until the loop has re-audited and reapplied its filters. A failed check about other code does not hold a thread back, and a thread someone replied on after the audit read it stays open. Next a separate fix agent runs `review-fix` once, with an assignment file in a run-specific directory under `.scratch/review-fix-loop/` in a worktree detached at the audited head, which the run keeps out of every commit, and one integration agent runs `authoring-pull-requests` to check the combined tree and push new signed commits to the PR's branch. When someone pushed meanwhile, the agent leaves out a fix already on the branch and sends a finding whose code changed back to the audit. It reports the commit it pushed, or the local branch that keeps what it could not push. A refutation is checked by an agent that did not make it: a refuted thread whose sources are all trusted gets one reply with a fixed verdict and verified file and line citations and stays open, and a disputed or weak refutation goes to a person. The round cap counts `review-fix` runs, and the last pushed head is always audited, even at the cap. If no new commit was pushed and a checked fixer refutation is still pending, a final audit checks it before the run ends. A fixed finding that comes back open is not a stop: the session retries it once if a round remains, then records a decision for a person, and goes on with the other findings. The session diagnoses CI on each head: it stops with `merge conflict` when the PR conflicts with its base, reruns a check once when its runner failed, reports a failure the PR did not cause apart, and stops with `CI missing` when a workflow should have run and nothing did. CI and an expected review share a 15-minute deadline after a push. The session waits only with a host-owned cancellable timer and otherwise reports pending work after checking once. It expects a review only when the repository's review workflow runs on the event that made the head, such as a push, and works on the feedback already there meanwhile. It stops when nothing that keeps it going is open, when a round pushes nothing and sends nothing back to the audit, or at the cap, and at a merge conflict whatever is open. It ends with a `run-report` and one summary comment on the PR, which a later run updates in place rather than posting another. The report and the comment give the feedback, CI and review outcomes apart, a **Refuted, with evidence** section, the result of each write to GitHub, and whether the run is `complete` or `partial`. A write with no clear answer is read back before it is sent again. A run started again after an earlier one stopped, even after a push, audits the current head, carries the earlier runs' attempts and decisions forward from the summary comment, and says which history it could not recover. A commenter whose permission cannot be read leaves their findings open and the run `partial`.

The Claude Code workflow does not yet do what spec #383 added to the session; the skill's "What the workflow does not do yet" section lists the differences. Its script starts every agent of the audit and the fix step itself, including one verify agent and one fix agent per group of findings, each fix-step agent in its own worktree. It resolves eligible threads from the first audit, treats a commenter whose permission cannot be read as untrusted, and stops when a fixed finding comes back open. After a push it reads CI once and checks for an attestation only when a trusted reviewer handles pushes to that ready PR. It reports the pushed commit and any pending checks or review. It does not read whether the PR can merge or rerun a check. After each audit, `review-resolve` replies once on each thread the audit refuted when every comment behind it is trusted, with a fixed verdict and verified citations, and the thread stays open. A fixer's refutation whose evidence does not hold up, or that a later audit lists as unresolved, goes to a person with both sides' evidence, and no fixer gets it again in that run, unless the check gave no result for the refutation. It stops when nothing that keeps it going is open, when a round pushes nothing, when a finding a round fixed comes back open, or at the cap, and ends with a `run-report` and a new comment on the PR each run, which lists open items, includes a **Refuted, with evidence** section and links the report. On both routes the public comment gives structured fields such as the finding id, outcome and source comment links. The session can include verified citations in its summary. The workflow points readers to the run report for evidence. Feedback with any untrusted source appears by id, link and author only. The run report keeps the full claims, questions, evidence and error messages.

`run-report` publishes through Claude's Artifact tool; on a host without it, the report goes in the run's final message. List it first in a routine's prompt so it logs problems from the start of the run, for example:

```text
/company-skills:run-report Code review
/code-review medium
/company-skills:review-cross-check
/company-skills:review-post
```

</details>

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

<details>
<summary>Updating an older Claude Code installation</summary>

If you still have a retired plugin installed, including if it was installed as a dependency, uninstall it to stop Claude Code reporting a load error:

- `typescript-pro`: run `claude plugin uninstall typescript-pro@company`. Company Skills now provides `typescript-practices` and `typescript-review`.
- `rust-engineer`: run `claude plugin uninstall rust-engineer@company`. Company Skills now provides `rust-practices` and `rust-review`.
- `golang-pro`: run `claude plugin uninstall golang-pro@company`. Company Skills now provides `golang-practices` and `golang-review`.

If Claude Code reports `cannot determine orphans`, uninstall the retired plugin first. If you want to remove other unused dependencies, preview them with `claude plugin prune --dry-run`, then run `claude plugin prune`.

The [changelog](plugins/company-skills/CHANGELOG.md) says which releases each step applies to.

</details>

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

## Renamed skills

Release 0.8.0 renamed three review skills. Use their new names from release 0.10.0 onward.

Use `rust-practices` in place of the three retired Rust convention skills. Their old names remain available for one release. The first Company Skills release after the one that introduces `rust-practices` removes all three aliases.

In Claude routine prompts, request `company-skills:rust-practices` by its full name. This selects the installed company skill even when the target repository has a skill with the same name.

| Old name | New name | Notes |
| --- | --- | --- |
| `address-code-review` | `review-fix` | Same task |
| `audit-pr-feedback` | `review-audit` | Same task |
| `cross-check-review-findings` | `review-cross-check` | Produces a report. Run `review-post` to publish the findings |
| `rust-sdk-dx` | `rust-practices` | Use its API design and documentation references |
| `rust-security` | `rust-practices` | Use its secrets, cryptography, and serialization references |
| `rust-testing` | `rust-practices` | Use its testing references |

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
