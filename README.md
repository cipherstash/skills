# Company agent skills

Reusable company workflows published as [open Agent Skills](https://agentskills.io) for Codex and Claude Code. One plugin, `company-skills`, ships every skill from the `company` marketplace in this repository.

## Install

Both products install at user scope by default, so the skills are available in every project.

Both products cache the plugin by version, so updates arrive only when a release bumps the plugin version (see [Releases](CONTRIBUTING.md#releases)).

### Claude Code

```sh
claude plugin marketplace add cipherstash/skills
claude plugin install company-skills@company
```

The `company` marketplace also lists three plugins you can install alongside company-skills. Install the ones you want by name (checked with Claude Code 2.1.332):

```sh
claude plugin install differential-review@company
claude plugin install insecure-defaults@company
claude plugin install python-pro@company
```

- the Trail of Bits `differential-review` and `insecure-defaults` plugins (see [Bundled Trail of Bits plugins](#bundled-trail-of-bits-plugins-and-plugin-dev))
- the `python-pro` language skill (see [Bundled language practice skills](#bundled-language-practice-skills))

company-skills does not declare them as plugin dependencies. Claude Code disables a plugin while any dependency is missing, and a copy of company-skills synced from a claude.ai organisation arrives without its sibling plugins, so 0.12.0 to 0.18.0 failed to load in cloud sessions with `Dependency "differential-review" is not installed`. 0.18.1 removes the dependencies.

Go practice and review come from company-skills' own `golang-practices` and `golang-review` skills. TypeScript practice and review come from its `typescript-practices` and `typescript-review` skills. Rust practice and review come from its `rust-practices` and `rust-review` skills.

Inside a session, `/plugin marketplace add cipherstash/skills` and `/plugin install company-skills@company` do the same. Start a new session, then invoke a skill by its namespaced name, for example `/company-skills:review-fix`.

To update to the latest published skills, refresh the marketplace, update the plugin, then start a new session:

```sh
claude plugin marketplace update company
claude plugin update company-skills@company
```

Updating from a release before 0.15.0 leaves the removed `golang-pro` plugin installed but failing to load. Uninstall it as described in [Bundled language practice skills](#bundled-language-practice-skills). Updating to 0.24.0 from a release that listed `typescript-pro` (0.13.0 or later, before 0.24.0) does the same to an installed `typescript-pro`, so uninstall it as that section describes too. If you installed `rust-engineer`, updating to 0.26.0 from any release before 0.26.0 does the same to it, so uninstall it as that section describes too.

Updating from 0.12.0 to 0.18.0 keeps the plugins those releases installed as dependencies, but Claude Code now treats them as orphans. 0.13.0 to 0.18.0 also installed `typescript-pro` and `rust-engineer`, which are no longer in the catalog, and while either is installed `claude plugin prune` removes nothing. So if you updated from one of those releases, first run `claude plugin uninstall typescript-pro@company` and `claude plugin uninstall rust-engineer@company`, as [Bundled language practice skills](#bundled-language-practice-skills) describes. Then `claude plugin prune` removes the rest. To keep one of them, run its `claude plugin install` line above, which marks it as installed by you. Checked with Claude Code 2.1.332 by updating 0.18.0 to 0.18.1.

Updating company-skills does not update the bundled plugins. When a release moves the pinned commit of a bundled plugin, update that plugin by name as well:

```sh
claude plugin update differential-review@company
claude plugin update insecure-defaults@company
claude plugin update python-pro@company
```

### Codex

```sh
codex plugin marketplace add cipherstash/skills --ref main
codex plugin add company-skills@company
codex plugin add differential-review@company
codex plugin add insecure-defaults@company
codex plugin list --marketplace company
```

Add the two Trail of Bits plugins explicitly (see [Bundled Trail of Bits plugins](#bundled-trail-of-bits-plugins-and-plugin-dev)). The command syntax was checked against `codex-cli 0.169.0`. Start a fresh session and use `/skills` or type `$` to select an installed skill, then supply its inputs. Skills can also match requests automatically.

If your CLI does not provide `plugin add`, restart the desktop app, choose **Company** in the Plugins Directory, and install **Company Skills** there. See [OpenAI’s plugin packaging guide](https://developers.openai.com/plugins/build/plugins) for marketplace configuration.

To update, refresh the marketplace, then reinstall the plugin:

```sh
codex plugin marketplace upgrade company
codex plugin remove company-skills@company
codex plugin add company-skills@company
```

## Bundled Trail of Bits plugins and plugin-dev

The `company` marketplace also lists three plugins from [Trail of Bits' skills repository](https://github.com/trailofbits/skills), so accounts and routines that cannot add the Trail of Bits marketplace still get them:

| Plugin | Provides |
| --- | --- |
| `differential-review` | The `differential-review` skill, the `/differential-review:diff-review` command, and the `adversarial-modeler` agent: a security-focused review of a PR, commit, or diff |
| `insecure-defaults` | The `/insecure-defaults:audit` command and its `audit-pipeline` workflow: an audit for fallback secrets, default credentials, fail-open switches, weak crypto, permissive access, and debug leakage |
| `code-improver` | The `skill-improver`, `code-improver`, and `pr-improver` skills: a review-and-fix loop that runs until a review comes back clean. Claude Code only, because it runs as a workflow |

`skill-improver` reviews with the `plugin-dev:skill-reviewer` agent, so the Claude catalog also lists Anthropic's `plugin-dev` plugin from [claude-plugins-official](https://github.com/anthropics/claude-plugins-official), pinned to one full upstream commit SHA and published under the Apache 2.0 licence.

`differential-review` and `insecure-defaults` are `git-subdir` sources pinned to one full upstream commit SHA. `code-improver` is a copy of the upstream plugin at the same commit, in [`plugins/code-improver`](plugins/code-improver/UPSTREAM.md), without its `tests/` and `evals/` folders: the upstream `tests/fixtures/` holds nested `.claude-plugin/plugin.json` files, and Claude Code refuses to install or update a plugin with those. All three are published by Trail of Bits under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/), not this repository's MIT licence.

- **Claude Code:** install `differential-review` and `insecure-defaults` by name, as shown under [Claude Code](#claude-code). They are not company-skills dependencies (see there for why).
- **Claude Code, `skill-improver`:** `code-improver` and `plugin-dev` are not in the install list above, because `plugin-dev` adds a whole plugin-development toolkit to every session. Install them by name when you want `skill-improver`, and skip `plugin-dev@company` if you already have `plugin-dev` from `claude-plugins-official`. Checked with Claude Code 2.1.330.

  ```sh
  claude plugin install code-improver@company
  claude plugin install plugin-dev@company
  ```

  Then run `/code-improver:skill-improver <skill name or path>`.
- **Codex:** the Codex catalog lists only `differential-review` and `insecure-defaults`. Both install from the same pinned entries; install each with `codex plugin add` as shown under [Codex](#codex). `insecure-defaults` ships a Claude Code command and workflow and no `skills/` directory, so it may expose nothing in Codex. Checked with `codex-cli 0.169.0`. `code-improver` and `plugin-dev` are Claude-catalog-only and were not tested in Codex.

Nothing auto-updates them: a plugin with a pinned `sha` stays on that commit through marketplace refreshes and plugin updates. To move the Trail of Bits pin, open a pull request that:

1. Reviews the upstream changes to `plugins/differential-review`, `plugins/insecure-defaults`, and `plugins/code-improver` since the current SHA, and checks that `skill-improver` still names the `plugin-dev:skill-reviewer` agent.
2. Changes `sha` to the same new full 40-character commit SHA for both Trail of Bits entries in `.claude-plugin/marketplace.json` and `.agents/plugins/marketplace.json`. The validator fails when a pin differs between the two catalogs or a SHA is not a full commit.
3. Moves the `code-improver` copy to the same commit, as its [UPSTREAM.md](plugins/code-improver/UPSTREAM.md) describes. If upstream has moved its test fixtures out of the plugin folder, replace the copy with a `git-subdir` entry instead.
4. Runs `python3 scripts/check_pinned_sources.py`, which CI also runs. It fetches each pinned source and fails when one holds a `plugin.json` below its root, or when the `code-improver` copy differs from upstream.
5. Bumps the plugin version in all three manifests, as described in [Releases](CONTRIBUTING.md#releases).

To move the `plugin-dev` pin, review the upstream changes to `plugins/plugin-dev` in `anthropics/claude-plugins-official` since its SHA, confirm the `skill-reviewer` agent is still there, change its `sha` in `.claude-plugin/marketplace.json`, and bump the version as above.

Installed users get a moved pin only when they update that plugin by name, for example `claude plugin update code-improver@company` and `claude plugin update plugin-dev@company`.

## Bundled language practice skills

The `company` marketplace also lists one language skill from [Jeffallan's claude-skills repository](https://github.com/Jeffallan/claude-skills), as its own plugin:

| Plugin | Provides |
| --- | --- |
| `python-pro` | The `python-pro` skill, with references on async patterns, packaging, the standard library, testing, and the type system |

It is reference material on language practice. Upstream wrote it for writing code, not reviewing it, so its description also matches requests to write Python.

Upstream publishes all 67 of its skills as one plugin. The entry here installs one skill instead: a `git-subdir` source pointing at that skill's directory, `skills/python-pro`, with `"strict": false` and `"skills": ["./"]` so the directory loads as a plugin holding a single skill. It is pinned to the commit of the upstream v0.4.20 release. No upstream files are copied into this repository for it. It is published by Jeffallan under the MIT licence.

- **Claude Code:** install it by name, as shown under [Claude Code](#claude-code). Invoke it by its namespaced name, `/python-pro:python-pro`. Installing by name checked with Claude Code 2.1.332.
- **Codex:** the Codex catalog does not list it, and it has not been tested there.

Nothing auto-updates it. To move the pin, open a pull request that:

1. Reviews the upstream changes to the skill directory since the current SHA.
2. Changes its `sha` in `.claude-plugin/marketplace.json` to the new full 40-character commit SHA.
3. Bumps the plugin version in all three manifests, as described in [Releases](CONTRIBUTING.md#releases).

Installed users receive the new commit only when they update the plugin by name, as shown under [Claude Code](#claude-code).

0.26.0 adds `rust-practices` and `rust-review`, and removes the bundled `rust-engineer` plugin, which they replace. `rust-practices` adapts the parts of its material that passed an audit, fixes the defects the audit found, and folds in the three Rust convention skills listed under [Renamed skills](#renamed-skills). If you installed `rust-engineer`, by name or as a dependency, in any release before 0.26.0, updating leaves it installed. It no longer loads, because the marketplace no longer lists it: `claude plugin list` reports it as failed to load, with `Plugin rust-engineer not found in marketplace company`. Uninstall it by name, so that two Rust skills do not compete on Rust work:

```sh
claude plugin uninstall rust-engineer@company
```

`claude plugin prune` does not remove it, however it was installed:

- If you installed it by name, `claude plugin prune --dry-run` reports `Nothing to prune`.
- If 0.13.0 to 0.18.0 installed it as a dependency of company-skills, `claude plugin prune` removes nothing and reports `cannot determine orphans: rust-engineer@company failed to load`. Uninstall `rust-engineer` before you run `claude plugin prune`. Once it and `typescript-pro` are gone, `claude plugin prune` works again and removes the other plugins those releases installed as dependencies.

`rust-engineer` is removed the same way as `typescript-pro` below, so these steps follow the ones checked for it.

0.24.0 adds `typescript-practices` and `typescript-review`, and removes the bundled `typescript-pro` plugin, which they replace. `typescript-practices` adapts its material and fixes the defects an audit found in it. If you installed `typescript-pro`, updating leaves it installed. It no longer loads, because the marketplace no longer lists it: `claude plugin list` reports it as failed to load, with `Plugin typescript-pro not found in marketplace company`. Uninstall it by name, so that two TypeScript skills do not compete on TypeScript work:

```sh
claude plugin uninstall typescript-pro@company
```

`claude plugin prune` does not remove it, however it was installed:

- If you installed it by name, `claude plugin prune --dry-run` reports `Nothing to prune`.
- If 0.13.0 to 0.18.0 installed it as a dependency of company-skills, `claude plugin prune` removes nothing and reports `cannot determine orphans: typescript-pro@company failed to load`. Once you uninstall `typescript-pro`, `claude plugin prune` works again and removes the other plugins those releases installed as dependencies.

Checked with Claude Code 2.1.332 in two ways. First, by installing `typescript-pro` by name from this repository's catalog, then refreshing the marketplace to the catalog without it. Second, by installing company-skills 0.18.0, updating it to 0.18.1, then refreshing the marketplace to the catalog without `typescript-pro`.

0.15.0 removes the bundled `golang-pro` plugin. company-skills' `golang-practices` and `golang-review` replace it. Updating an install from an earlier release leaves `golang-pro` installed. It no longer loads, because the marketplace no longer lists it: `claude plugin list` reports it as failed to load, with `Plugin golang-pro not found in marketplace company`. While it is installed, `claude plugin prune` removes nothing and reports `cannot determine orphans`. Uninstall it by name:

```sh
claude plugin uninstall golang-pro@company
```

`claude plugin prune` works again once `golang-pro` is gone. It removes any other auto-installed dependency that nothing needs. Add `--dry-run` to list them first. Checked with Claude Code 2.1.329 by updating 0.13.0 to a pre-release build of this release, made before it was renumbered from 0.14.0 to 0.15.0.

## Develop locally

Install from a clone by passing its path instead of `cipherstash/skills`. Use one source for the `company` marketplace at a time; cloning alone does not install the plugin:

```sh
claude plugin marketplace add /path/to/skills
claude plugin install company-skills@company

codex plugin marketplace add /path/to/skills
codex plugin add company-skills@company
```

Both products install a cached copy, so edits in the clone are not live:

- **Claude Code:** run `claude plugin marketplace update company`, then `claude plugin update company-skills@company`, and start a new session. If a change still does not appear, bump the plugin version in all three manifests as described in [Releases](CONTRIBUTING.md#releases). To test edits without reinstalling, start a session with `claude --plugin-dir /path/to/skills/plugins/company-skills`.
- **Codex:** `marketplace upgrade` refreshes Git marketplaces only. For a local clone, run `codex plugin remove company-skills@company`, then `codex plugin add company-skills@company`, and start a new session.

## Structure

```text
.
├── .agents/plugins/marketplace.json       # Codex marketplace
├── .claude-plugin/marketplace.json        # Claude Code marketplace
└── plugins/company-skills/
    ├── plugin.json                         # Portable Agent Plugins manifest
    ├── .codex-plugin/plugin.json           # Codex compatibility metadata
    ├── .claude-plugin/plugin.json          # Claude Code plugin metadata
    └── skills/<skill-name>/SKILL.md        # Shared skill source
```

Each skill is authored once under `plugins/company-skills/skills/`. The portable manifest discovers `skills/`; the Codex compatibility manifest explicitly points to `./skills/`; Claude Code uses the same directory. Marketplace source paths resolve from the repository root, and plugin resource paths resolve from `plugins/company-skills/`.

## Available skills

| Skill | Purpose | Invocation |
| --- | --- | --- |
| `review-audit` | Audit existing PR feedback against the PR head; read-only, so run `review-resolve` to resolve addressed threads and `review-fix` to fix the rest | Explicit or automatic |
| `review-resolve` | Resolve the PR threads a current `review-audit` report found addressed, and reply to refuted ones when asked | Explicit or automatic |
| `review-cross-check` | Verify new findings and report which are new against existing PR feedback; reports only and names `review-post` as the next step, and stops when the PR or the findings are missing, or a named handoff file cannot be read. Takes findings from the conversation, the request, or a handoff file | Explicit or automatic |
| `review-post` | Post review findings to a PR as a comment review, with source-tagged inline comments and a review attestation, without waiting for approval | Explicit or automatic |
| `review-fix` | Verify findings and fix confirmed defects, ending with the fixes in the working tree and the checks passing; run `authoring-pull-requests` to commit and push them | Explicit or automatic |
| `run-report` | Log every problem a run hits and publish a run report as a Claude artifact; every instruction to ask, from any skill, is a stop | Explicit or automatic |
| `vanta-triage` | Reconcile open Vanta vulnerability findings with Linear issues: file, retarget, refresh, realign, reopen, and close | Explicit or automatic |
| `vanta-remediate` | Build the Remediate queue from Todo Vanta Linear issues, patch dependencies, verify every lockfile, and open PRs | Explicit or automatic |
| `golang-practices` | Conventions for writing Go: errors, concurrency, naming, interfaces, generics, testing, project structure, security, performance, dependencies and embedding wazero, with examples that compile and pass the race detector | Automatic while writing Go |
| `golang-review` | Review a Go change against a ten-area checklist, from error handling and concurrency to security, dependencies and breaking changes, ending in a verdict. It quotes CI's results for the tests, coverage and every other check of the Go check suite, and runs none of the change's code. `go vet`, `gofmt`, `go mod tidy -diff` and an exported-API comparison give it context | Explicit or automatic |
| `typescript-practices` | Conventions for writing TypeScript, and the JavaScript files in a TypeScript repository: type safety, errors, async code, testing, security, dependencies, performance, packages and exports, and the TypeScript check suite, with templates for `tsconfig.json`, `biome.json`, and oxlint, and examples that CI type-checks and tests | Automatic while writing TypeScript |
| `typescript-review` | Review a TypeScript change against an eleven-area checklist, from error handling and type safety to security, dependencies and breaking changes, ending in a verdict. It quotes CI's results for the tests and every other check of the TypeScript check suite, never installs the change's dependencies, and runs none of the change's code. `tsc`, Biome, oxlint and a declaration comparison give it context | Explicit or automatic |
| `rust-practices` | Conventions for writing Rust: errors, library and SDK API design, rustdoc, ownership and traits, async code on tokio, unsafe code and FFI, secrets and cryptography, tests, fuzzing, dependencies, performance, and the Rust check suite, with lint and cargo-deny templates, and examples that CI compiles, lints and tests | Automatic while writing Rust |
| `rust-review` | Review a Rust change against an eleven-area checklist, from error handling and unsafe code and FFI to security, dependencies and breaking changes, ending in a verdict. It quotes CI's results for clippy, the tests, coverage, doctests, rustdoc, Miri, the fuzz replay and every other check of the Rust check suite, compiles nothing, and runs none of the change's code. rustfmt, cargo-deny, cargo-shear and semgrep give it context | Explicit or automatic |
| `aws-service-architecture` | Conventions for AWS services: ECS or Lambda, public by default, permission-based feature access, idempotent provisioning | Automatic while designing, building, or reviewing services |
| `filing-github-issues` | File well-structured GitHub issues on CipherStash repos; stops at a draft only when you ask for one, and stops on a matching open or closed issue instead of filing a duplicate | Explicit or automatic |
| `authoring-pull-requests` | Branch, commit, and open draft pull requests with a consistent structure; opens ready only when you ask, and stops, pushing nothing, when signing fails or a range to re-sign holds someone else's commits | Explicit or automatic |
| `stacking-pull-requests` | Build, update, and merge a GitHub stack of pull requests that each need the one below, with GitHub's gh-stack extension, or with GitHub's REST API where the extension cannot run | Explicit or automatic |
| `linking-github-issues` | Make the links GitHub stores between issues, pull requests, and branches (closing pull requests, blocked by, sub-issues, relates to, duplicates, and linked branches) with a `Closes` line, then the GitHub MCP tools or REST, and GraphQL last, and read each one back | Explicit or automatic |
| `plain-language` | Write, rewrite, and review prose in plain language (ISO 24495 and GOV.UK), with a bundled checker; stops when the text is missing, and takes the conservative reader when the reader is unclear | Explicit or automatic |
| `implement-tickets` | Build a spec's `ready-for-agent` tickets into a chain of draft PRs, review and fix each one, and write a run report | Claude Code only: a person types `/company-skills:implement-tickets <spec number>` |

Code review skills (`review-*`) work with the findings of a code review: auditing a PR's existing feedback, resolving the threads it found addressed, cross-checking new findings against it, posting them, and fixing them. None of them performs the review itself. `golang-review` performs one for a Go change, `typescript-review` for a TypeScript change, and `rust-review` for a Rust change, and each reports findings in the severities they take.

Convention skills, such as `rust-practices`, `golang-practices`, `typescript-practices`, and `aws-service-architecture`, carry rules rather than a workflow. Claude Code applies them automatically and hides them from the `/` menu. Codex selects them implicitly.

`review-post` posts when invoked: it shows the target pull request, the reviewed commit, the head, and the full draft, then posts without waiting for approval. To see the draft without posting, ask for a draft, such as "draft the review for PR 42". It always posts a comment review. A request to approve or to request changes still posts the findings as a comment review, and the verdict is left to a person in GitHub. It stops, and posts nothing more, when the head moved since the review, another review appears while it posts, you have a pending review of your own on the pull request, or the pull request, the findings, or the reviewed commit is missing. After a moved head, re-verify the findings with `review-cross-check`. To have Claude Code ask before every review and reply it posts, add a `permissions.ask` rule, as [CONTRIBUTING.md](CONTRIBUTING.md#where-a-wanted-approval-goes) shows, that matches the `gh api` calls it posts with: `"ask": ["Bash(gh api --method POST repos/*/pulls/*/reviews*)", "Bash(gh api --method POST repos/*/pulls/*/comments/*/replies*)"]`. The rules rely on the skill writing `--method POST` straight after `gh api`; on a GitHub Enterprise host it puts `--hostname` after the endpoint, so they still match. It never calls `gh pr review`.

`review-resolve` resolves when invoked: invoking it is the request to resolve the threads a current `review-audit` report found addressed. It resolves them inside its script, `resolve_threads.py`, and posts a reply to a refuted thread only when the request asks. To have Claude Code ask first, add `permissions.ask` rules that match both: `"ask": ["Bash(python3 *resolve_threads.py*)", "Bash(gh api --method POST repos/*/pulls/*/comments/*/replies*)"]`. The first also matches the script's read-only head check, which it runs with no thread ids.

`review-audit` and `review-cross-check` require Python 3, Git, and `gh` authenticated for the target repository; `review-resolve` requires Python 3 and `gh`, and Git when it runs `review-audit` or is given a bare PR number; `review-post` requires `gh` and `python3` or `jq`. `golang-review` requires Git and the Go toolchain to run its context tools, and the GitHub MCP server or `gh` to review a pull request; without them it reviews by reading and reports the checks it could not run. When `golangci-lint` or `govulncheck` is not installed, it fetches it from the Go module proxy at the version `golang-practices` pins. `typescript-review` requires Git, and the GitHub MCP server or `gh` to review a pull request. When a tool of the TypeScript check suite is not installed, it fetches it with `npm`, or osv-scanner with the Go toolchain, at the version `typescript-practices` pins, with install scripts off. It never installs the change's own dependencies, so on a checkout without them it reports type checking and type-aware lint as limits of the review. `rust-review` requires Git, and the GitHub MCP server or `gh` to review a pull request. It runs rustfmt from the stable toolchain that `rustup` installed, and never installs a toolchain. When cargo-deny or cargo-shear is not installed at the version `rust-practices` pins, it fetches that version's prebuilt, checksum-verified release binary, and never runs `cargo install`. It runs semgrep only when it is installed at the pinned version. Without a tool it reports that check as a limit of the review. These are local CLI dependencies; the plugin does not bundle an MCP server.

`golang-review` never runs a change's tests and never builds it, as [ADR 0017](docs/adr/0017-ci-is-the-record-and-reviews-run-none-of-the-changes-code.md) says. CI is the record: the review quotes CI's result for the tests and coverage on the reviewed head commit, or says CI has none. A request such as "review PR 12 and run its tests" gets CI's result and a note that reviews run none of the change's code. When a change touches the files or flags that would make one of its context tools run code from the repository, such as cgo or a golangci-lint config, the review does not run that tool and says why.

`rust-review` compiles nothing, as [ADR 0008](docs/adr/0008-rust-reviews-compile-nothing.md) says, because every Rust compile runs build scripts and proc macros. It quotes CI's result on the reviewed head commit for clippy, the tests, coverage, doctests, rustdoc, Miri and the fuzz replay, and a request to run the tests gets CI's result and a note. When a change touches `rust-toolchain.toml`, `rust-toolchain`, `.cargo/config.toml` or `.cargo/config`, it does not run the context tools that read that file, and says why.

`stacking-pull-requests` requires Git and `gh` authenticated for the target repository. It uses GitHub's gh-stack extension where the extension is installed, or installs, and GitHub's GraphQL API works. Its `SKILL.md` names the gh-stack version it was checked with. When the extension is missing, it installs it with `gh extension install github/gh-stack` without asking, because asking for a stack is asking for the extension. Where GraphQL is refused, such as in a Claude Code cloud session, or the install fails, it builds and extends the stack with GitHub's REST API instead, and does not merge it. It never waits for an answer. Where going on would lose work, it stops and reports what would let it go on.

`linking-github-issues` requires `gh` authenticated for the target repository, and uses the GitHub MCP server's `issue_read`, `issue_write`, and `sub_issue_write` when they are available. Where GraphQL is refused, as in Claude Code cloud sessions, it makes every link except these: relates to, a linked branch, a duplicate without the MCP server, and a closing link for a pull request into a long-lived branch or needed before its retarget. For those it names the issue's sidebar. It runs these `gh` commands:

- `gh api repos/<owner>/<repo>` and `gh api repos/<owner>/<repo>/pulls/<number>`, to compare a pull request's base with the default branch and to add a `Closes #N` line;
- `gh api repos/<owner>/<repo>/issues/<number>/…`, to read an issue's REST id and to add, remove, and read blocked-by links and sub-issues;
- `gh api -X GET search/issues`, to read back a pull request's closing link;
- `gh api repos/<owner>/<repo>/branches/<name>`, to check whether a branch exists before a linked branch is created, and after a link to one is deleted;
- `gh api graphql`, only for a link that has no other route, and to list GitHub's mutations.

It never waits for an answer. It stops and names what is missing when a request names no kind of link, or gives a bare issue number with no current repository. Without a branch name, it derives one from the issue's number and title, and reports it.

The Vanta skills also need the Linear connector, read-only Vanta API credentials (`vanta-api.all:read`) with network access to `api.vanta.com` for `vanta-triage`, either as an environment network secret of type OAuth 2.0 client credentials for `api.vanta.com` or as `VANTA_CLIENT_ID` and `VANTA_CLIENT_SECRET`, and each target ecosystem's toolchain (`cargo`, `pnpm`/`npm`/`yarn`/`bun`, `go`, `poetry`/`uv`) for `vanta-remediate`. `vanta-remediate` also needs the GitHub MCP server for pull requests and `git` push access to the target repos; it does not use the `gh` CLI. Neither asks a question, and both behave the same whether a person is present or not, so they suit Claude Code routines. A `vanta-triage` filter that names no known repo or image runs as an unfiltered dry run, and a `vanta-remediate` request that names a package is reported as skipped only when no matching open Remediate issue exists and the repo or the fix version is missing; each report says what it could not resolve.

`plain-language` is ported from [auxesis/plain-language-skill](https://github.com/auxesis/plain-language-skill) under the Apache License 2.0; its `LICENSE` and `NOTICE` files carry the licence, the Open Government Licence credit for the GOV.UK material, and the changes made here. The port ships the skill and its checker, `scripts/check.py`, which needs Python 3.9 or later and no packages. It does not ship the upstream plugin's hooks, which add the rules to every session and send back chat replies that break them; install that plugin separately if you want them.

`implement-tickets` runs a Claude Code workflow script that ships inside the skill, so the command is found in any repository. Only a person can start it, because typing the command is their opt-in to a run of up to four agents at once. It never merges a PR or marks one ready. Codex cannot run workflows, so in Codex it says so and stops. With no spec and no tickets, it stops and says it needs the spec issue number. The review or audit agent writes its findings to a handoff file. The fix agent runs `review-fix` with that path, then commits and pushes the fixes with `authoring-pull-requests`. It needs Git and GitHub access for its agents. It uses two more things where they are there:

- The `mattpocock-skills` plugin, whose `tdd` and `code-review` skills its agents call. company-skills does not install it. Without it, the agents follow its steps themselves: red, green, refactor to build, and a review of the diff against the ticket. Each records a deviation.
- The Claude review routine in [`.github/workflows/claude-review.yml`](.github/workflows/claude-review.yml), which a review request for `cipherstash-agent` starts. The script's `routine` argument defaults to whether the repository has that file. Without it, the run requests no routine review and waits for none, a Haiku step waits for CI only, and each fix round audits the independent review, the PR's threads and CI.

`run-report` publishes through Claude's Artifact tool; on a host without it, the report goes in the run's final message. List it first in a routine's prompt so it logs problems from the start of the run, for example:

```text
/company-skills:run-report Code review
/code-review medium
/company-skills:review-cross-check
/company-skills:review-post
```

## Renamed skills

The code review skills were renamed in 0.8.0 and their deprecated aliases were removed in 0.10.0. The three Rust convention skills were folded into `rust-practices` in 0.26.0 ([ADR 0007](docs/adr/0007-fold-the-rust-convention-skills-into-rust-practices.md)). Each old name is a deprecated alias that applies `rust-practices` unchanged, and the release after it removes the aliases. This table is kept permanently so an old name always points to its replacement.

| Old name | New name | Notes |
| --- | --- | --- |
| `address-code-review` | `review-fix` | |
| `audit-pr-feedback` | `review-audit` | |
| `cross-check-review-findings` | `review-cross-check` | Ends at a report; run `review-post` to publish the findings |
| `rust-sdk-dx` | `rust-practices` | Starts from its API design and documentation references; invoke by name only |
| `rust-security` | `rust-practices` | Starts from its secrets, cryptography and serialization references; invoke by name only |
| `rust-testing` | `rust-practices` | Starts from its testing references; invoke by name only |

## Contribute

Follow [CONTRIBUTING.md](CONTRIBUTING.md) to add or change a skill: naming, progressive disclosure, required behavior cases, releases, and the validation commands to run. Pull requests run `python3 scripts/validate.py`, the link and anchor check, `python3 -m unittest discover -s scripts/tests`, each skill's `tests/` suite, and `claude plugin validate --strict` on the marketplace and the plugin in GitHub Actions.

The `golang-practices` script tests check that every Go block in the skill's references is quoted from a file in its examples module. They also run each benchmark in that module once. A separate job runs the Go check suite, listed in [`references/checks.md`](plugins/company-skills/skills/golang-practices/references/checks.md), over the module.

The `golang-review` script tests check the skill's seeded-defect fixture, a sample change with at least one planted defect in each of the ten checklist areas. They check that every expected finding quotes the line it names, and that the base vets and passes with the race detector. They also reproduce each planted defect that a tool or a short probe can show, such as the race and a panic on empty input. Without Go, the Go checks in both skills' script tests are skipped locally with a message, and they fail in CI.

The `typescript-practices` script tests check that every TypeScript or JavaScript block in the skill's references is quoted from a file in its examples package. They need no Node. A separate job runs the TypeScript check suite, listed in [`references/checks.md`](plugins/company-skills/skills/typescript-practices/references/checks.md), over the package.

The `rust-practices` script tests check that every Rust block in the skill's references is quoted from a file in its examples workspace, and that the README, the catalogs and the other skills reflect this release. They need no cargo or rustup. A separate job, `rust-check-suite`, runs the Rust check suite, listed in [`references/checks.md`](plugins/company-skills/skills/rust-practices/references/checks.md), over the workspace. It installs the stable toolchain, the dated nightly that Miri and the fuzz replay use, and the minimum Rust version, with `rustup`.

The `rust-review` script tests check the skill's seeded-defect fixture, a sample change with one planted defect in each of the eleven checklist areas and a planted `build.rs` that writes a marker file if it ever runs. They check that every expected finding quotes the line it names, that the base is clean, that each planted defect comes from the change, and that no fixture answer appears in the skill's text. Their tool checks need cargo, clippy and rustfmt from `rustup`'s stable toolchain, and cargo-deny and cargo-shear. They run in the `rust-check-suite` job, which also installs `nightly-2026-12-01` and sets `RUST_REVIEW_FIXTURE_TOOLS=1`. Without that variable they are skipped locally, and with it they fail in CI when a tool is missing.

The `typescript-review` script tests check the skill's seeded-defect fixture, a sample change with one planted defect in each of the eleven checklist areas. They check that every expected finding quotes the line it names, that the base is clean, and that each planted defect comes from the change. They also check that no fixture answer appears in the skill's text. Their tool checks need Node and the pnpm version the examples package pins: without them they are skipped locally with a message, and they fail in CI.

See the official [Codex skills documentation](https://developers.openai.com/codex/skills/) and [Claude Code plugin marketplace documentation](https://code.claude.com/docs/en/plugin-marketplaces) for current publishing and installation options.

## License

The repository is licensed under the MIT License; see [LICENSE](LICENSE).

`plugins/code-improver` is a copy of Trail of Bits' `code-improver` plugin, licensed under CC BY-SA 4.0; see its [LICENSE](plugins/code-improver/LICENSE) and [UPSTREAM.md](plugins/code-improver/UPSTREAM.md).

`plugins/company-skills/skills/plain-language` is licensed under the Apache License 2.0, and some of its content is public sector information under the Open Government Licence v3.0. See its [LICENSE](plugins/company-skills/skills/plain-language/LICENSE) and [NOTICE](plugins/company-skills/skills/plain-language/NOTICE). `plugins/company-skills/skills/golang-practices` adapts MIT-licensed material from [Jeffallan/claude-skills](https://github.com/Jeffallan/claude-skills); see its [LICENSE](plugins/company-skills/skills/golang-practices/LICENSE) and [NOTICE](plugins/company-skills/skills/golang-practices/NOTICE). `plugins/company-skills/skills/typescript-practices` does the same; see its [LICENSE](plugins/company-skills/skills/typescript-practices/LICENSE) and [NOTICE](plugins/company-skills/skills/typescript-practices/NOTICE). `plugins/company-skills/skills/rust-practices` adapts MIT-licensed material from the same repository and from [Microsoft's Pragmatic Rust Guidelines](https://github.com/microsoft/rust-guidelines); see its [LICENSE](plugins/company-skills/skills/rust-practices/LICENSE) and [NOTICE](plugins/company-skills/skills/rust-practices/NOTICE). The plugin manifests declare the combined SPDX expression `MIT AND Apache-2.0 AND OGL-UK-3.0`.
