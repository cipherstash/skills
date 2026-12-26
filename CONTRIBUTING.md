# Contributing skills

Add skills under `plugins/company-skills/skills/<skill-name>/`. The directory is the single source published to Codex and Claude Code.

A skill for working on this repository itself, such as `building-language-skills`, goes in `.claude/skills/` instead. It is not published, the validator does not check it, and it needs no behavior cases. Of the [content checks](#content-checks), only the link and anchor check covers it. The frontmatter, description, title, and release version checks do not. AGENTS.md points to it, so Codex can follow it too.

A skill that runs several agents coordinates them from the session, in `SKILL.md` and its reference files. The typed command, a request that selects the skill, and the Codex invocation all follow those same instructions. Do not ship a workflow script in a `company-skills` skill: it runs in Claude Code only, and the agents it starts cannot start agents of their own ([ADR 0029](docs/adr/0029-the-session-coordinates-ticket-builds-and-fix-loops.md)). Put each agent's brief in a reference file. Put work with one right answer, such as ordering or checking state, in a tested script under `<skill>/scripts/`. A workflow that only works on this repository may stay unpublished in `.claude/workflows/`.

A coordinating skill is one that starts other agents, such as `implement-tickets`, `review-fix-loop`, `review-audit` and `review-fix`. Each has a diagram in [docs/coordination-map.md](docs/coordination-map.md). A pull request that changes which agents a coordinating skill starts, what each one follows, which run in parallel, or which get their own worktree, updates that skill's diagram in the same pull request. A new coordinating skill adds its diagram.

`implement-tickets` is the worked example. It builds a spec's `ready-for-agent` tickets into stacked draft PRs, then reviews and fixes each PR and writes a run report. Start it with `/company-skills:implement-tickets <spec number>`, or ask in plain language for a plan only. The session reads the installed plugin's cached copy of the skill, so test an edit with `claude --plugin-dir <clone>/plugins/company-skills` (see the README's [Develop locally](README.md#develop-locally)). Its [in-session reference](plugins/company-skills/skills/implement-tickets/references/in-session.md#settings) lists its other settings.

## Skill skeleton

Start each skill from this `plugins/company-skills/skills/<skill-name>/SKILL.md`:

```markdown
---
name: skill-name
description: Describes what the skill does and the requests that should activate it.
---

Write the instructions the agent should follow.
```

## Authoring contract

- Give each run an owning worktree. At its root, write temporary and handoff files under `.scratch/<skill>/<run>/`. A handoff file is a file one agent or skill writes for another to read. For example, `review-fix-loop` keeps its per-run files under `.scratch/review-fix-loop/pr-332/`.
  - Write only inside the skill's own `.scratch/<skill>/` folder. Before the first scratch write, create the folder if needed and put `*` in `.scratch/<skill>/.gitignore` so Git ignores its contents even in repositories that track other files in `.scratch/`.
  - Say which files the run removes and which it keeps for later runs. For example, `review-fix-loop` keeps audit reports that `review-resolve` can reuse.
  - For `implement-tickets`, the coordinator keeps exploration notes and other temporary files in its [run scratch directory](plugins/company-skills/skills/implement-tickets/references/in-session.md#run-scratch). Delegates return their outcomes to the coordinator. Nested `review-pr` and `review-fix-loop` runs use their own skill directories in the worktree where they run. The [progress file](plugins/company-skills/skills/implement-tickets/references/in-session.md#the-progress-file) uses `<git common dir>/implement-tickets/` by default so a run can resume from any worktree. It uses the lowest-numbered adopted ticket’s `.scratch/implement-tickets/` when the request or host rules keep the run's files out of the main checkout and Git can still write there. The coordinator chooses that path once and keeps it through later adoptions. The [run scratch section](plugins/company-skills/skills/implement-tickets/references/in-session.md#run-scratch) covers a run that will adopt no worktree, including when it keeps the file beside the log.
  - When a skill needs to keep a file elsewhere, say where and why in that skill. Examples include logs that must survive worktree removal and files that tools must not discover in the checkout.
- Give each skill one recognizable user goal. Split workflows with different triggers, inputs, or success criteria.
- Name the directory and frontmatter `name` identically. Use 1–64 lowercase ASCII letters, digits, and single hyphens, with no leading or trailing hyphen. Do not use the reserved words `anthropic` or `claude`. Prefer a specific gerund or noun phrase (`processing-pdfs`, `pdf-processing`) over vague names such as `helper` or `utils`.
- Group related skills under a shared domain prefix followed by a verb or topic: `rust-practices`, `vanta-triage`, `review-fix`. Group by what the skills are about, not where they run — the `review-` skills are about a code review's findings, and one of them works without a pull request, so they are not `pr-`. `review-pr` is the one exception that names a pull request: it is the shared skill that reviews one, and it verifies, cross-checks and posts that review's findings ([ADR 0019](docs/adr/0019-review-pr-is-the-shared-pull-request-review-skill.md)). A review skill for one language is about that language, so it takes the language prefix, such as `golang-review` (see [Language skills](#language-skills)). Choose verbs for what the skill actually does: `review-fix` fixes findings, and does not reply to or resolve threads, so it is not "address".
- Write a non-empty `description` of at most 1,024 characters, in the third person and without XML tags, that says what the skill does and when it should activate. Include a boundary when a nearby request should not activate it. The frontmatter is YAML, so write a new description in double quotes and put a backslash before any `"` or `\` inside it. Without quotes, a `: ` in the description is a YAML error and a ` #` starts a comment that cuts the description short. Quote any other frontmatter string value that holds a ` #`, top-level or nested such as `metadata.author`, the same way. The validator fails a value that a ` #` comment cuts short.
- Write imperative steps with explicit inputs, outputs, decision points, and stopping conditions. Preserve explicit user instructions and authorization boundaries.
- Keep `SKILL.md` concise—preferably below 500 lines—and move branch-specific detail into focused files under `references/`. Link each reference directly from `SKILL.md`, keep references one level deep, and state when to read each one. Start any reference longer than 100 lines with a table of contents. Use forward-slash relative paths.
- Add `scripts/` only for deterministic or repeated mechanics. Document inputs, outputs, dependencies, and failure behavior, then execute tests for every changed script.
- Run a shared GitHub script from its one copy, in the `using-github` skill, by sibling path: `<skill dir>/../using-github/scripts/<script>` (ADR 0027). This exception covers those scripts only. Name any other skill instead of reading its files. Write the path as code, not as a Markdown link. Never copy one of these scripts into another skill. Render the Git commands a worker needs into its brief so it can execute them without loading another skill.
- Put generated-output templates and other copied resources in `assets/`.
- Add `agents/openai.yaml` only when the skill needs Codex UI metadata, explicit-only invocation, or declared tool dependencies.
- Never have a skill wait for a person. The next section says what to write instead.

## Skills never wait for a person

Company skills run in unattended runs, started by a schedule, a routine, or a workflow, where nobody can answer a question. [ADR 0013](docs/adr/0013-invoking-a-skill-is-the-request-for-its-outcome.md) sets the rule, and [Skill behaviour](GLOSSARY.md#skill-behaviour) in GLOSSARY.md defines its terms. Write every skill to it:

- Invoking a skill, by a person or an agent, is the request for the outcome its name states. So review-post posts a review. filing-github-issues files an issue. The skill takes its permission from the request.
- Write no approval gate: no step that waits for a person's yes before an action, a choice between options, or an answer about something unexpected. The skill behaves the same whether a person is watching or not, so it never checks for one.
- Where a skill would ask for a setting, take it from the request, or from a default the skill states.
- A required input that is missing is a stop that names it. A stop takes no further action, and reports what the skill found, what it had already done, and what would let it go on. An input that is given but unclear takes the conservative reading, and the report says which reading it took.
- Something unexpected that the skill cannot settle without losing work, such as commits someone else pushed or a dirty worktree, is a stop. Where an action loses nothing, such as putting local commits on top of those commits, the skill takes it and reports it.
- Stop at a draft only when the request explicitly asks for one, such as "draft an issue". A pull request still opens as a draft, and opens ready only when the request explicitly says so.
- Take inputs from the request, from the conversation, or from a handoff file whose path the request names. A skill that reads a handoff file says what shape it reads. Arguments carry only short values: ids, numbers, and paths. Long arguments can make a skill fail to load.

### Where a wanted approval goes

An approval a team wants goes in the request, such as "draft the issue and show me first", or in the host's permission settings. It never goes in a skill's text. A permission rule applies to every skill and every prompt alike, and the host enforces it.

In Claude Code, add `permissions.ask` rules to the project's `.claude/settings.json`, and Claude Code asks before it opens a pull request. A rule matches only the commands it names, so name every route a skill takes. The authoring-pull-requests skill opens a pull request with `gh api --method POST repos/<owner>/<repo>/pulls`, with the target repository's own name. The filing-github-issues skill files an issue with `gh api --method POST repos/<owner>/<repo>/issues`, so to be asked first add `Bash(gh api --method POST repos/*/issues *)`. For a stack, authoring-pull-requests opens its pull requests with `gh api --method POST repos/{owner}/{repo}/pulls` and links their stack with a separate REST call.

The shared GitHub scripts live in the `using-github` skill, and each kind of access has its own pattern to match in Claude Code:

| Pattern | What it can do |
| --- | --- |
| `python3 *using-github/scripts/read.py*` | Reads GitHub only, so it is safe to allow by its exact path |
| `python3 *using-github/scripts/audit_snapshot.py*` | Processes supplied audit records locally and prints investigation IDs (`plan`), verified assignment sources (`assignments`), resolved-thread reply provenance (`resolved-reply-sources`), or trusted answers (`question-answers`) |
| `python3 *using-github/scripts/checkout.py*` | Reads GitHub, creates and deletes local branches, creates or removes local worktrees, and creates and deletes temporary refs under `refs/company-skills/fetch/` |
| `python3 *using-github/scripts/signatures.py*` | Reads local commit signatures |
| `python3 *using-github/scripts/resolve_threads.py*` | Resolves review threads |
| `python3 *using-github/scripts/publish_attestation.py*` | Stages and submits a review-pr attestation, and can delete the pending review it staged if an earlier attestation blocks submission. The separate `find_attestation.py` script only reads |
| `python3 *using-github/scripts/guard_push.py* push-branch *` | Force-pushes one branch |
| `python3 *using-github/scripts/guard_push.py* push-stack *` | Atomically pushes stack branches over their recorded tips |

One skill script also pushes: `review-fix-loop`'s `python3 *review-fix-loop/scripts/publish_round.py* publish *` commits a fix round and fast-forward pushes it to the pull request's head branch. Its `tree` subcommand only reads.

In Claude Code, write one as `Bash(<pattern>)`, under `ask` or `deny`. A skill reaches the scripts through its own directory, as `<skill dir>/../using-github/scripts/`, and can put quotes round the path. A rule with using-github's own path misses that command. These patterns match it, with or without the quotes, wherever the plugin is installed. The first `*` also matches any other text, so never use these patterns under `allow`. There, write the path exactly as the skill runs it, quotes included, such as `Bash(python3 /absolute/path/to/skills/review-audit/../using-github/scripts/read.py *)`, with one rule for each skill.

A Codex rule takes no `*`. It compares each word of the command exactly, after the shell removes the quotes, so give it the path as the skill runs it. For a shared script rule, replace `/absolute/path/to/skills` with the literal directory that holds the installed skills, and keep the `..`. Update the path when the installed location changes.


A route the rules do not name, such as `gh api` with the method or endpoint written another way, still opens a pull request with no question. A `permissions.deny` rule blocks the command instead. In a run with nobody present, nobody can answer an `ask` rule, so use `deny` for an action such a run must never take.

```json
{
  "permissions": {
    "ask": [
      "Bash(gh api --method POST repos/*/pulls *)"
    ]
  }
}
```

In Codex, add `prompt` rules to a `.rules` file, such as `~/.codex/rules/default.rules`, or `.codex/rules/` in a trusted project. Use `decision = "forbidden"` to block the command instead. A `.rules` file covers shell commands only.

Codex compares a rule with a command's arguments one by one, from the first, and [its rules](https://developers.openai.com/codex/rules) take no wildcard inside an argument. In the last rule below, replace `<owner>/<repo>` with a repository's own name, and add one entry for each repository. To be asked before an issue is filed, add the same rule with `repos/<owner>/<repo>/issues`.

Codex checks the commands in a script one by one only when the script is made of plain words. With a redirection, such as a heredoc, or a variable, it treats the whole script as one `bash -lc` call, which no rule below matches. The authoring-pull-requests and filing-github-issues skills therefore write each title and body to a file first, and run each write as one plain command. Use a separate command to set the PR repository or host before a write, and give the write literal arguments so the prefix matches. This comes from each host's documentation. Nobody has run these rules against the skills' commands.

```python
prefix_rule(
    pattern = ["gh", "api", "--method", "POST", ["repos/{owner}/{repo}/pulls", "repos/<owner>/<repo>/pulls"]],
    decision = "prompt",
    justification = "A person approves each pull request before it opens.",
)
```

## Convention skills

Most skills here are workflows: a user asks for a result and the skill runs a procedure. A **convention skill** instead carries coding rules the agent applies while it writes code (for example `rust-practices`). Author one like this:

- Write the `description` in three parts:
  1. what the conventions cover
  2. `Use when …`, naming the files or changes they apply to
  3. the nearest work they do not apply to, such as other languages, binaries, or a sibling convention skill

  Always include the third part. The plugin is installed for the user, not for one project. If the description is too broad, agents load the skill in every project.
- Use the default invocation settings for convention skills. Claude Code lists them in the `/` menu, and Codex lists them in the `$` picker. Both agents can also select them automatically when a request matches the description.
- Keep rules company-wide. Name a repository's own helpers, paths, task runner commands, or ticket numbers only as clearly labelled examples, and leave repository-specific rules in that repository as a small local skill that points here.
- When two convention skills touch the same topic, one owns it and the other links to it by name instead of restating it.
- Name the library versions an API example targets, so a reader on another version knows the advice may not compile.
- Behavior cases still apply. "Should activate" lists change requests the rules govern rather than requests that name the skill, and the incomplete case covers a vague request in a matching codebase.

## Language skills

A programming language gets two skills with the language as the shared prefix: `<lang>-practices` and `<lang>-review`. `<lang>` is the language's lowercase name, never an abbreviation: `golang` for Go, then `python`, `typescript`, or `rust`. Copy the layout of the Go skills, `golang-practices` with `golang-review`, for the next language. The Go skills are the worked example.

To build a new language's skills, follow the [`building-language-skills`](.claude/skills/building-language-skills/SKILL.md) project skill. It takes a language ticket through research, an audit, a grill on the language's own decisions, and tickets to one stack of PRs on its feature PR.

A language that already has convention skills needs a grill decision on what happens to them before you build its skills. Rust's grill decided to fold its three into `rust-practices` ([ADR 0007](docs/adr/0007-fold-the-rust-convention-skills-into-rust-practices.md)).

- Name the review skill `<lang>-review`, not `review-<lang>`. This guide groups skills by what they are about. A language review is about the language. The `review-` prefix stays reserved for skills that work on a review's findings, such as `review-fix` and `review-post`.
- Put all knowledge about the language in the practices skill. The practices skill is a convention skill, so the rules above apply to it.
- Put only the review procedure in the review skill: its steps, the tools it runs, what counts as a finding, and the report format. Where both skills cover a topic, the practices skill states the rule. The review skill names the practices reference to read. The review skill may restate a rule that decides what is a finding, such as a minimum language version. Keep that copy the same as the practices reference.
- In the review skill, invoke the practices skill by name to read its references. Loading it gives its directory, and its reference paths resolve from there. No file the review skill reads during a review may link to or read `../<lang>-practices/`. The exception for [using-github's scripts](#authoring-contract) does not change that. Its tests may read the practices skill, to check that the two skills agree. The validator rejects a Markdown link in `SKILL.md` that leaves the skill directory. The validator does not check other files or plain-text paths, so check those by hand.
- If the practices skill cannot be loaded, the review carries on with its own steps. The report lists each reference it could not read as a limit of the review.
- Keep the practices skill's `SKILL.md` safe to load during a review. Give it a short rule list and a table saying when to read each reference. Leave out any authoring workflow, output template, or persona.
- Every language's skills define a check suite (see [GLOSSARY.md](GLOSSARY.md)): the checks that gate every pull request, run in CI. Define it in one practices reference, with every tool version pinned. Other references and both skills link to it instead of repeating its commands. The Go skills' is `golang-practices`' [checks.md](plugins/company-skills/skills/golang-practices/references/checks.md).
- Keep reference examples as real source that CI builds and tests. Put them in a small module under the practices skill's `examples/`, with tests. Quote each code block in a reference word for word from that source, with a link to the file on the line before it.
- Keep each example to the smallest code that shows one rule the reference states. Where prose can state the rule, write no code. Add no features, error paths, or tests beyond what shows the example works. The language's spec is the issue filed under the language's ticket, such as #56 for Go. It lists the examples each reference needs, and a reviewer flags any example not on that list.
- Aim to keep each reference under 100 lines. The spec names any reference planned to run longer, and why.
- The examples-list and reference-length rules start with the next language. Go's references and spec #56 predate them, so do not copy Go's sizes.
- Run the language's check suite over the examples in CI, in the validate workflow. Add a workflow test under `scripts/tests/` that checks each suite check is in place there and that its pinned version matches the reference.
- Add a script test to the practices skill that checks every quoted block matches its source. It runs none of the suite's checks. golang-practices' test also runs each benchmark once, because benchmarks are not a suite check. CI runs it with the other skill script tests.
- Include a seeded-defect fixture in the review skill, under `tests/fixtures/`. The fixture is a small change, as `base/` and `head/` trees, with at least one planted defect for each area the skill covers. The fixture's `expected-findings.md` lists the findings a correct review must report.
- Add a script test to the review skill that checks the fixture. The test checks that the base is clean, that each defect comes from the change, and that the tools catch what they should. Where no tool shows a defect, add a probe test to a temporary copy of the module. The fixture stays unchanged. The test also checks that each expected location quotes its line. Run the review against the fixture by hand, as [Behavior cases](#behavior-cases) says.
- Report each finding with a severity of `critical`, `major`, or `minor`. Those are the values `review-cross-check`, `review-post`, and `review-fix` take unchanged. In the review skill’s template under `templates/skills/`, render the finding contract and verdict with `{% include "includes/review-findings.md" %}`. Set its five variables before the include: `language`, `evidence_example`, `critical_examples`, `major_examples`, and `fix_limits`, using the language’s name, evidence, examples, and API limits. See `templates/skills/golang-review/SKILL.md` for a worked example. Keep the shared severity meanings unchanged.
- End the review report with a verdict of `APPROVE` or `REQUEST_CHANGES`. The verdict stays in the report: the review skill never submits an approving or blocking review on GitHub.
- Keep the review skill read-only. `review-fix` fixes findings and `review-post` posts them, so the review skill does neither. Write the review steps to run in sequence, so the skill works on hosts without subagents.
- Run the context tools in a temporary worktree. The checkout must run none of the change. The review must remove the worktree on every exit. The review must never remove the records of the user's other worktrees. Copy the steps from `golang-review`'s [target.md](plugins/company-skills/skills/golang-review/references/target.md#the-temporary-worktree).
- A review never runs the change's tests, never builds it, and never runs its package scripts, as [ADR 0017](docs/adr/0017-ci-is-the-record-and-reviews-run-none-of-the-changes-code.md) says. Nothing grants that: not the request, `AGENTS.md`, or `CLAUDE.md`. The review reads the tests as code. CI owns check results and merge gates. Use CI or tool output only as evidence for a finding caused by the change. Do not list skipped context tools. Copy the context tools and their settings from `golang-review`'s [checks.md](plugins/company-skills/skills/golang-review/references/checks.md#what-the-review-never-runs).

### Shared rules for every language

These rules were settled once for every language, in [ADR 0001](docs/adr/0001-one-check-suite-policy-for-every-language.md), [ADR 0003](docs/adr/0003-settle-shared-language-decisions-once.md), [ADR 0006](docs/adr/0006-advisory-checks-report-without-blocking.md), and [ADR 0017](docs/adr/0017-ci-is-the-record-and-reviews-run-none-of-the-changes-code.md), which supersedes ADR 0002. The terms are defined under [Language skills](GLOSSARY.md#language-skills) in GLOSSARY.md. Apply them to each language's skills. Do not decide them again in a language's grill or spec. Go's [checks.md](plugins/company-skills/skills/golang-practices/references/checks.md) predates them and does not yet state every case. Where it is silent, these rules hold.

The check suite:

- A function that parses or decodes untrusted input needs a fuzz target or a property test. The language's `checks.md` names which one, or says why neither fits.
- In pull request CI, fuzz and property tests use fixed inputs. They replay the seed corpus, or run a derandomized profile with a bounded number of examples, as Go's CI runs only its `f.Add` seeds. Random and long runs go on a schedule, never in pull request CI.
- A version is pinned when it is exact, or when a committed lockfile fixes it and CI installs that lockfile frozen or locked. A version range with no frozen install is not pinned. The language runtime floats.
- Coverage is reported, with no threshold. A coverage gate, such as a CRAP score, stays in the repository that wants it.
- semgrep has one pin, shared by every language. Move it for every language in one PR. The ruleset floats. Before you pin semgrep for a new language, check that its `p/<lang>` ruleset exists.
- Each reference states the minimum language version it targets. CI floats the latest stable or LTS release.
- A language's review skill may add review areas beyond Go's ten when a suite tool gives evidence for the area and the review fixture can plant a defect in it. The spec records why.
- Every language's drift test reads the pinned-versions table with one shared parser in `scripts/tests/`. Do not write a parser of your own. #129 adds the parser and moves Go's drift test onto it.

Advisory checks:

- A language may add advisory checks (see [GLOSSARY.md](GLOSSARY.md#language-skills) and [ADR 0006](docs/adr/0006-advisory-checks-report-without-blocking.md)). Its `checks.md` lists each one, with its pinned version and the evidence it gives, in a `## Advisory checks` table of its own, apart from the pinned-versions table. The drift test reads it with the same shared parser, given that heading: `read_pins(checks_md, "Advisory checks")`.
- An advisory check runs in a CI job of its own, which is not a required status check. Its step keeps the tool's exit status: no `continue-on-error`, no `|| true`, and no other way of ignoring it. A failure then shows as that job's failed check run, and the merge is not blocked.
- The language's drift test checks that the advisory job runs on `pull_request`, runs each advisory check at its pinned version, and ignores no exit status (the shared `exit_problems`). It also checks that no advisory check runs in the check suite's job.

When a check is in place:

- A check is in place when it meets the **In place** entry in [GLOSSARY.md](GLOSSARY.md#language-skills): a GitHub Actions step that runs on `pull_request`, blocks when it fails, covers every module except fixtures with planted defects, and pins its version. This one definition holds for every language.
- A path-filtered trigger counts only alongside a changes job that fails closed. The Go and TypeScript check guides take this rule from one shared file, as [Shared check-suite trigger rules](#shared-check-suite-trigger-rules) says.
- A `continue-on-error` step does not count, even when a later step enforces its result.

Reviews:

- CI is the complete, trusted record of a change's builds, checks, and tests. An agent is never that record.
- Review changes to CI gates as code. A check the change removes or weakens is a finding. Existing CI gaps are outside an ordinary code review.
- Cite an advisory check only as evidence for a finding caused by the change. CI owns the result.
- A review may run a tool only to understand the code, such as a type checker or Go's exported-API comparison. Its output is context for a finding, never a pass or a fail. It fetches only its check suite's own tools, at the versions the practices skill pins, into `.<lang>-review-tools/`, with install scripts turned off. It never installs the change's dependencies.
- A review never runs the change's tests, never builds it, and never runs its package scripts. No request, `AGENTS.md`, or `CLAUDE.md` changes that. A context tool runs no code from the repository.
- Each language's skills list their execution surface (see [GLOSSARY.md](GLOSSARY.md#language-skills)): the files and flags that would make a context tool run code from the repository. The review reads tool configuration from the base commit. When the change touches a tool's execution surface, the review does not run that tool. For a stacked pull request, whose base is the head of another unmerged pull request, the change counts from `git merge-base <base> <default branch tip>`.

Scope:

- A language's skills do not roll their check suite out to other repositories.
- A language's skills cover that language's files wherever they are, such as JavaScript in a TypeScript repository or Python scripts in a Rust repository.
- SHA-pinned actions and zizmor are not part of any language's suite. One ticket covers them for every language.

Pull requests:

- A language's PRs change only its own skill directories, its own CI job, and its own drift test, so several languages can build at once. The drift test may use the shared parser; it does not change it. The release ticket PR updates the catalogs, the company-skills dependencies, and the README, as [Taking in upstream material](#taking-in-upstream-material) says. It also updates references to any convention skills it replaces.
- Shared text, such as this file, GLOSSARY.md, and the process skill, changes only through its own ticket. A language that finds a gap in shared text files a ticket for it.

### Taking in upstream material

A language's skills often start from an upstream skill. Take its material in like this:

- Audit it first: read it against the language's review checklist, and build and run its examples where you can. Record each defect you find. The checklist is the areas table in the review skill. For a new language, write that table first. Model it on the ten areas in `golang-review`.
- Copy it under its licence. Put the licence text in the skill's `LICENSE`. Put a `NOTICE` beside it that names the source repository, path, and commit, and lists every change. `plain-language` follows the same pattern.
- Fix every defect the audit found before the copy merges, each with the smallest change that fixes it. Keep upstream material that has no defect as it is. Rewrite or drop confused or dated rules.
- Drop the upstream frontmatter metadata, persona line, and links to skills that do not exist here.
- If the `company` marketplace bundles the upstream skill as its own plugin, the new `<lang>-practices` replaces it. The README lists these under **Bundled language practice skills**. The release ticket PR is the last of the stacked PRs that build the language's skills. It drops the upstream plugin from every catalog that lists it and from `CLAUDE_BUNDLED_PLUGINS` (and `CODEX_BUNDLED_PLUGINS`, if listed there) in `scripts/validate.py`. That PR also tells users how to uninstall the old plugin. The validator rejects a catalog entry, other than company-skills, that those lists do not name, and a listed plugin that a catalog is missing.
- company-skills must not declare `dependencies` in any of its three manifests. Claude Code disables a plugin while any dependency is missing, and the claude.ai organisation sync delivers company-skills without its sibling plugins. The validator rejects the field.
- A skill may use another plugin's skill only as an option. Name it as `<plugin>:<skill>` and, within three lines before or after, write a sentence that names the plugin or skill and says what to do when it cannot be loaded, as `implement-tickets` does for `mattpocock-skills:tdd`. A reference to a company-skills skill, bare ("the `rust-practices` skill") or as `company-skills:<name>`, must name one the plugin ships. The validator checks both in every `.md`, `.js`, `.yaml`, `.yml`, `.py`, `.json`, `.sh` and `.toml` file outside `tests/`. It reads any backticked `<plugin>:<skill>` except forms such as `path:line` and `localhost:6060`, and an unbackticked one only when the plugin is company-skills, a bundled plugin, or ends in `-skills`.

## Behavior cases

Every skill must include `tests/prompts.md` with these sections:

```markdown
# Behavior cases

## Should activate

- A direct request that should select the skill.
- An indirect request expressing the same goal.
- An incomplete request that should stop and name the missing input.

## Should not activate

- A nearby but out-of-scope request.

## Expected behavior

- An observable end-to-end result, including important edge cases and facts the agent must not invent.
- A run with nobody present: the skill reaches its outcome, or stops and reports.
```

Every skill's expected behavior includes a run with nobody present, such as a scheduled routine or a workflow's agent. The case says whether the skill reaches its outcome or stops, and what it reports. No case may expect the skill to wait for a person, as [Skills never wait for a person](#skills-never-wait-for-a-person) says. A case for an incomplete request expects a stop that names the missing input, never a question.

Use the cases for forward testing; they are evaluation inputs, not exact-output snapshots. Nothing in CI runs an agent, so run an agent against the cases by hand.

## Codex compatibility

Keep the shared workflow usable with the host's available tools. If a workflow delegates, describe a sequential fallback for hosts without subagents. `review-pr` is the exception: its reviewers and verifiers must be independent agents, so without delegation it stops before reviewing ([ADR 0019](docs/adr/0019-review-pr-is-the-shared-pull-request-review-skill.md)). Resolve bundled scripts and references from the installed skill directory, since the working directory is usually the user's project.

Skills activate automatically by default: write a description precise enough to trigger implicitly rather than making a skill explicit-only. For deprecated aliases, use a description that selects the alias only when requested by name. Allow Claude Code's Skill tool to load it so existing routine prompts still work. Set `policy.allow_implicit_invocation: false` in the alias's `agents/openai.yaml` for Codex. Skills that only a person may start also set `disable-model-invocation: true` in Claude Code's frontmatter. Other skills may omit `agents/openai.yaml`. See [Codex optional metadata](https://learn.chatgpt.com/docs/build-skills#optional-metadata).

Install and refresh the plugin using the [README's Codex instructions](README.md#codex). In a fresh session, confirm each added skill appears in `/skills` or the `$` picker, then exercise its behavior cases. For explicit-only skills, check both selection and non-activation on an unselected matching request. Record the host/version and observed results; structural validation does not establish runtime behavior.

## Releases

Installed copies are cached by plugin version, so users receive a change only when the version changes. release-please makes releases ([ADR 0022](docs/adr/0022-releases-are-made-by-release-please.md)). It keeps one Release PR open against `main`. The Release PR collects the changes merged since the last release, raises the version in the three manifests, and adds the changes to `plugins/company-skills/CHANGELOG.md`. Merging it makes a release: a `v<version>` tag and a GitHub Release. A maintainer merges the Release PR whenever they want a release, for example after a spec's stack lands.

release-please works out the version and the changelog from the commit titles on `main`. Pull requests merge by squash, with the pull request title as the commit title, so the title must follow [Conventional Commits](https://www.conventionalcommits.org/): `<type>(<scope>): <description>`, with an optional scope and an optional `!` for a breaking change. Use `feat` when a skill gains a behaviour, `fix` when it corrects one, `docs` for text-only changes, and `revert` when a pull request undoes an earlier change. All four appear in the changelog and make a release. GitHub titles a revert pull request `Revert "<original title>"`, which fails the title check, so retitle it `revert: <original description>`. `chore`, `refactor`, `test`, `ci`, `build` and `perf` are allowed too, and make no release. `scripts/check_pr_title.py` checks the title in CI, and runs again when the title is edited. To run it yourself: `TITLE='feat(example): add a case' python3 scripts/check_pr_title.py`.

Never change the version by hand. Only the Release PR changes it. On a pull request into `main`, `scripts/check_release_version.py` fails when any manifest's version differs from `main`'s, unless the head branch starts with `release-please--`, as the Release PR's does. Pull requests into other branches are not checked. To run the check yourself, fetch `main` into `origin/main`, which the check reads first, with `git fetch origin +refs/heads/main:refs/remotes/origin/main`, then run `python3 scripts/check_release_version.py main "$(git branch --show-current)"`. The explicit refspec updates `origin/main` even in a single-branch clone or one with a custom fetch refspec, where `git fetch origin main` would leave it stale. The validator still fails when the three manifests differ: `plugins/company-skills/plugin.json`, `plugins/company-skills/.codex-plugin/plugin.json`, and `plugins/company-skills/.claude-plugin/plugin.json`.

`code-improver` and `skill-improver` raise the target plugin's version by default in their Finalize step. Run them on company-skills with `version_bump: false`.

Keep all three manifests aligned on identity as well. The Codex compatibility manifest must publish `./skills/`. Both marketplace catalogs must point to `./plugins/company-skills` relative to the repository root. Keep Codex marketplace policies and its display name populated. Update the README's skill list when adding or removing a workflow.

## Renaming a skill

A released skill name is part of the public interface: users invoke it by name, and other skills name it as a boundary. To rename one:

1. Move the directory with `git mv` and update the frontmatter `name`, the heading, and every reference to it in other skills, behavior cases, the README, and this file.
2. Leave a deprecated alias at the old name: a model-invocable `SKILL.md` with a name-only trigger in its description starting `Deprecated alias for <new-name>`, and a body that reads `../<new-name>/SKILL.md` and follows it with the same inputs, stating that the target's `<skill dir>`, `scripts/`, and `references/` paths resolve from `../<new-name>/` (the alias directory holds none of them); an `agents/openai.yaml` with `policy.allow_implicit_invocation: false`; and a `tests/prompts.md`. Do not symlink the old directory — the validator rejects a name that differs from its directory, and both copies would trigger.
3. Add the rename to the migration guide's [Renamed skills](docs/migration.md#renamed-skills) table, noting any behaviour that changed with it and the release that will remove the alias. Leave the version to the Release PR, as [Releases](#releases) says.
4. In that later release, delete the alias directories only. Keep the table rows: they are the permanent record that points an old name to its replacement.

A name that never shipped in a release needs no alias.

## Validation

Run the [generated guides](#generated-guides) check and the repository validator before opening a pull request. Use the same PyYAML, Jinja2, and MarkupSafe versions as CI. If pip returns an `externally-managed-environment` error, install them in a virtual environment.

The link tests run the CI link check against a small Git checkout. The tests need Git, Bash 4.4 or later, and the Node tools that `npm ci` installs. If a prerequisite is missing, the test suite skips the link tests locally but fails in CI.

```sh
python3 -m venv .venv && . .venv/bin/activate  # only where pip refuses the system Python
python3 -m pip install pyyaml==6.0.2 jinja2==3.1.6 markupsafe==3.0.4
python3 scripts/build_guides.py --check
python3 scripts/validate.py
npm ci
python3 -m unittest discover -s scripts/tests
```

Then run the [link and anchor check](#content-checks).

CI runs Claude Code's plugin validator on every pull request, so running it locally is optional. CI runs `claude plugin validate . --strict --json` and `claude plugin validate plugins/company-skills --strict --json` from a pinned Claude Code, and fails unless each exits 0 and prints the validator's JSON report with no directory finding. The validator reports a directory finding, such as a missing icon, as a warning that does not fail the command, so CI reads the report to catch it. The validator needs no credentials. To run it locally, keep `--strict` in both commands. If a command prints prose instead of a validation report, treat it as a failure. Claude Code has sometimes read these commands as a prompt and started a session. That session printed its own answer, not the validator's report.

The validator checks this repository's packaging contract, skill metadata, size limits, and the behavior-case structure. It rejects a reference path in `SKILL.md` that leaves the skill directory. Whether a link's target exists is the link and anchor check's decision. Its regression tests cover broken packaging configurations. It is not a complete upstream JSON/YAML schema validator and does not validate every optional `agents/openai.yaml` field. Run each skill's script tests separately when changing those scripts. Exercise representative prompts in both Codex and Claude Code for changes that affect both hosts, and report any host you could not test.

## Generated guides

Some published guides are rendered from templates, so several guides can reuse the same wording. PR authoring, review-fix and review-fix-loop share the local and CI check rules in `templates/includes/checks.md`. Go and TypeScript share check-suite triggers. The language reviews share the finding contract and verdict through `templates/includes/review-findings.md`, with language-specific examples supplied by five template variables. They also share PR lookup and worktree instructions. PR authoring and issue filing share how to prepare GitHub writes. Issue filing, issue linking and PR authoring share the wording rules for GitHub text, including the repository visibility check, in `templates/includes/github-wording.md`. PR authoring and issue linking share the closing-line rules in `templates/includes/github-issue-closure.md`. Shared includes render signature checks, pushes and leases directly into publishing briefs. The scripts live in using-github. Render repository selection with `repo-resolution.md` at the target lookup. Render pinned-head comparisons with `verify-head.md`; supply the expected commit and the action for a mismatch at each call site. Review-audit and review-cross-check share, in `review-verification.md`, the grouping of entries for verification, verifier dispatch and brief filling, the single retry of a missing or unsupported verdict, and the reread of cited head lines before a refutation is kept. Each template sets `extra_fields` for its assignment. The fix loop and fixer render the same assignment and result contract. The seven review skills and vanta-remediate share the using-github prerequisite in `github-prerequisite.md`.

- A template's path under `templates/skills/` mirrors its guide's path under `plugins/company-skills/skills/`. Every Markdown file under `templates/skills/` is a template, and renders to that path.
- Shared text lives in `templates/includes/`. A template pulls it in with `{% include "includes/<name>.md" %}` on a line of its own.
- A template is Jinja2 source, rendered with every undefined name an error. To write a literal `{{`, `{%`, or `{#`, such as a GitHub Actions expression `${{ ... }}`, wrap it in `{% raw %}` and `{% endraw %}`.
- Each rendered guide starts with an HTML comment naming its template and this repository. When the rendered text starts with YAML frontmatter, such as a `SKILL.md`, the comment is the first line after the frontmatter. Edit the template, never the guide.
- Commit the rendered guides with their templates. Codex and Claude Code install the guides from Git as plain Markdown, and run no build. A change to shared text carries every guide it changes.

The build needs the Jinja2 and MarkupSafe versions CI installs, which [Validation](#validation) pins. To render every guide, from the repository root:

```sh
python3 scripts/build_guides.py
```

It renders every template before it writes a guide, so when one fails it writes nothing. A missing include is reported with the template that includes it. To check without writing anything, as CI does before `scripts/validate.py`, run `python3 scripts/build_guides.py --check`. It names each guide that is missing, stale (it differs from what its template renders), or orphaned, and exits 1.

A guide is orphaned when its comment names a template that no longer renders to it, such as after the template is deleted or moved. Both commands report it and leave it in place. Retire it by hand: delete it, or remove the comment to keep it as a hand-written guide.

A file at a template's rendered path that has no such comment is hand-written. Both commands name it, exit 1, and write nothing, so a template never replaces a hand-written guide. Move the template, or delete the guide to generate it.

### Shared check-suite trigger rules

Both guides take their trigger wording from `templates/includes/check-suite-triggers.md`. They include it in their **When a check is in place** list. Their tools, pins, and examples stay in their own templates. [ADR 0001](docs/adr/0001-one-check-suite-policy-for-every-language.md) records the decision.

To change the rule, edit the include, not a template or a guide. Then run `python3 scripts/build_guides.py`, and commit the include with every guide the build changes, in one pull request. Today that is both:

- `plugins/company-skills/skills/golang-practices/references/checks.md`
- `plugins/company-skills/skills/typescript-practices/references/checks.md`

If the policy itself changes, also update the [shared rules](#shared-rules-for-every-language), the [glossary](GLOSSARY.md#language-skills), and any review guidance that states the rule. Record the change in an ADR. A wording change that keeps the same rule only needs the include and its rendered guides.

Check the rendered diff before you open the pull request. It shows what each skill's users receive. `python3 scripts/build_guides.py --check` fails the pull request if a guide is left out.

## Content checks

Content checks are the CI checks over this repository's text and manifests (see [GLOSSARY.md](GLOSSARY.md#repository-checks)). CI runs them on every pull request, and they block on failure. [ADR 0012](docs/adr/0012-content-checks-gate-every-pull-request.md) decides them, and [ADR 0022](docs/adr/0022-releases-are-made-by-release-please.md) adds the title and release version checks. [ADR 0023](docs/adr/0023-check-generated-guides-and-their-links.md) adds freshness and explains how links in templates are checked. Each check below names the tool that runs it.

- **Generated guides**: each [generated guide](#generated-guides) matches what its template renders, and no generated guide is left without its template. `scripts/build_guides.py --check` runs it, before `scripts/validate.py`.
- **Links and anchors**: every relative link, repository-root link, and `#anchor` in every tracked Markdown file resolves, except guide entry points under `templates/skills/` and the shared includes that rendered guides use. The link check reads their rendered guides instead. The remark-validate-links step in `.github/workflows/validate.yml` runs it.
- **Frontmatter**: SKILL.md frontmatter parses as YAML, and uses only the allowed keys. `scripts/validate.py` runs it.
- **Pull request title**: a pull request title follows Conventional Commits, because release-please reads it from the squash-merge commit. `scripts/check_pr_title.py` runs it.
- **Release version**: a pull request into `main` leaves the version in every plugin manifest at `main`'s, unless it is the Release PR, whose branch starts with `release-please--`. `scripts/check_release_version.py` runs it.
- **Agent instructions**: `AGENTS.md` stays at or under 200 lines, and `CLAUDE.md` holds only `@AGENTS.md`. `scripts/validate.py` runs it.
- **Descriptions**: each skill description stays at or under 1,024 characters. The job summary reports the total. `scripts/validate.py` runs it.
- **Claude Code's validator**: `claude plugin validate --strict` passes on the marketplace root and on `plugins/company-skills`. A step in `.github/workflows/validate.yml` runs it.

The link and anchor check runs remark-validate-links at the versions in `package-lock.json`. It makes no network calls, and it skips links inside code. It checks relative links, and links from the repository root such as `/GLOSSARY.md`, which it resolves against the root of the git checkout. `repository:"none/none"` stops it reading the `origin` remote, so it leaves full `https://github.com/cipherstash/skills/...` links alone and runs in a clone with any remote names. To run it as CI does, with Node installed, from the repository root:

```sh
npm ci
git ls-files -z -- '*.md' ':(exclude)templates/includes/review-findings.md' ':(exclude)templates/includes/rust-alias.md' ':(exclude)templates/includes/check-exemptions.md' ':(exclude)templates/includes/review-target-local.md' ':(exclude)templates/includes/run-log.md' ':(exclude)templates/includes/github-prerequisite.md' ':(exclude)templates/skills/' ':(exclude)templates/includes/check-suite-triggers.md' ':(exclude)templates/includes/github-write.md' ':(exclude)templates/includes/github-transport.md' ':(exclude)templates/includes/github-wording.md' ':(exclude)templates/includes/github-issue-closure.md' ':(exclude)templates/includes/checks.md' ':(exclude)templates/includes/git-signatures.md' ':(exclude)templates/includes/git-push.md' ':(exclude)templates/includes/git-lease.md' ':(exclude)templates/includes/review-fix-handoff.md' ':(exclude)templates/includes/repo-resolution.md' ':(exclude)templates/includes/verify-head.md' ':(exclude)templates/includes/review-target-pr-and-branch.md' ':(exclude)templates/includes/review-target-worktree.md' ':(exclude)templates/includes/review-verification.md' | xargs -0 npx --no-install remark --frail --quiet --no-stdout --use remark-frontmatter --use remark-gfm --use 'remark-validate-links=repository:"none/none"'
```

Keep ordinary Markdown and unused includes in the link check. If you add or retire a shared include, update the workflow path list and the command above so only includes used by rendered guides are excluded.

Each problem is one line under the file's name, giving the line and column of the link, then the message. `Cannot find file` means the link's file does not exist. `Cannot find heading for` means no heading in that file makes the anchor. Anchors follow GitHub's rules: lowercase, punctuation dropped, spaces turned into hyphens, and `-1`, `-2` added to repeated headings. The tool calls each problem a `warning`, but `--frail` makes any warning fail the check. Fix the link. Do not rename a heading to suit the tool.

## Reviewing a skill change

A review of a pull request that changes a published skill applies these rules. A person applies them, and so does the Claude review routine that `.github/workflows/claude-review.yml` starts. These rules add to the [Authoring contract](#authoring-contract) and [Behavior cases](#behavior-cases).

- The change adds no approval gate ([ADR 0013](docs/adr/0013-invoking-a-skill-is-the-request-for-its-outcome.md)). Flag each step that waits for a person: for a yes, for a choice, about something unexpected, or for a missing input. [Skills never wait for a person](#skills-never-wait-for-a-person) says what each one becomes instead.
- The skill never checks whether a person is present, and behaves the same either way.
- The skill's `tests/prompts.md` includes a run with nobody present, and no case expects a wait.
- A review skill runs none of the change's code, as [ADR 0017](docs/adr/0017-ci-is-the-record-and-reviews-run-none-of-the-changes-code.md) says. Flag a step that runs the change's tests, builds it, or runs its package scripts, and any rule about who may allow that. Tests and builds are CI's results, quoted for the reviewed head commit.
- Check that the skill names the owning worktree, uses its own ignored scratch folder, and says which files it removes or keeps. Check that the skill explains where and why it keeps any files elsewhere.
- The change leaves the version in the plugin manifests alone. Only the Release PR changes it, as [Releases](#releases) says.
