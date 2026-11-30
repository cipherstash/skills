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

The `company` marketplace also lists four plugins you can install alongside company-skills. Install the ones you want by name (checked with Claude Code 2.1.332):

```sh
claude plugin install differential-review@company
claude plugin install insecure-defaults@company
claude plugin install python-pro@company
claude plugin install rust-engineer@company
```

- the Trail of Bits `differential-review` and `insecure-defaults` plugins (see [Bundled Trail of Bits plugins](#bundled-trail-of-bits-plugins-and-plugin-dev))
- the `python-pro` and `rust-engineer` language skills (see [Bundled language practice skills](#bundled-language-practice-skills))

company-skills does not declare them as plugin dependencies. Claude Code disables a plugin while any dependency is missing, and a copy of company-skills synced from a claude.ai organisation arrives without its sibling plugins, so 0.12.0 to 0.18.0 failed to load in cloud sessions with `Dependency "differential-review" is not installed`. 0.18.1 removes the dependencies.

Go practice and review come from company-skills' own `golang-practices` and `golang-review` skills. TypeScript practice and review come from its `typescript-practices` and `typescript-review` skills.

Inside a session, `/plugin marketplace add cipherstash/skills` and `/plugin install company-skills@company` do the same. Start a new session, then invoke a skill by its namespaced name, for example `/company-skills:review-fix`.

To update to the latest published skills, refresh the marketplace, update the plugin, then start a new session:

```sh
claude plugin marketplace update company
claude plugin update company-skills@company
```

Updating from a release before 0.15.0 leaves the removed `golang-pro` plugin installed but failing to load. Uninstall it as described in [Bundled language practice skills](#bundled-language-practice-skills). Updating from a release that listed `typescript-pro` does the same to an installed `typescript-pro`, so uninstall it as that section describes too.

Updating from 0.12.0 to 0.18.0 keeps the five plugins those releases installed as dependencies, but Claude Code now treats them as orphans. One of the five, `typescript-pro`, is no longer in the catalog, and while it is installed `claude plugin prune` removes nothing. So first run `claude plugin uninstall typescript-pro@company`, as [Bundled language practice skills](#bundled-language-practice-skills) describes. Then `claude plugin prune` removes the other four. To keep one of those four, run its `claude plugin install` line above, which marks it as installed by you. Checked with Claude Code 2.1.332 by updating 0.18.0 to 0.18.1.

Updating company-skills does not update the bundled plugins. When a release moves the pinned commit of a bundled plugin, update that plugin by name as well:

```sh
claude plugin update differential-review@company
claude plugin update insecure-defaults@company
claude plugin update python-pro@company
claude plugin update rust-engineer@company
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

The Trail of Bits entries are `git-subdir` sources pinned to one full upstream commit SHA. No upstream files are copied into this repository. They are published by Trail of Bits under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/), not this repository's MIT licence.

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
2. Changes `sha` to the same new full 40-character commit SHA for all three Trail of Bits entries in `.claude-plugin/marketplace.json`, and for the two in `.agents/plugins/marketplace.json`. The validator fails when a pin differs between the two catalogs or a SHA is not a full commit. It does not check `code-improver`, which only the Claude catalog lists, so move that one by hand.
3. Bumps the plugin version in all three manifests, as described in [Releases](CONTRIBUTING.md#releases).

To move the `plugin-dev` pin, review the upstream changes to `plugins/plugin-dev` in `anthropics/claude-plugins-official` since its SHA, confirm the `skill-reviewer` agent is still there, change its `sha` in `.claude-plugin/marketplace.json`, and bump the version as above.

Installed users get a moved pin only when they update that plugin by name, for example `claude plugin update code-improver@company` and `claude plugin update plugin-dev@company`.

## Bundled language practice skills

The `company` marketplace also lists two language skills from [Jeffallan's claude-skills repository](https://github.com/Jeffallan/claude-skills), each as its own plugin:

| Plugin | Provides |
| --- | --- |
| `python-pro` | The `python-pro` skill, with references on async patterns, packaging, the standard library, testing, and the type system |
| `rust-engineer` | The `rust-engineer` skill, with references on async, error handling, ownership, testing, and traits |

They are reference material on language practice. Upstream wrote them for writing code, not reviewing it, so their descriptions also match requests to write Python or Rust.

Upstream publishes all 67 of its skills as one plugin. Each entry here installs one skill instead: a `git-subdir` source pointing at that skill's directory, `skills/<name>`, with `"strict": false` and `"skills": ["./"]` so the directory loads as a plugin holding a single skill. Both are pinned to the commit of the upstream v0.4.20 release. No upstream files are copied into this repository. They are published by Jeffallan under the MIT licence.

- **Claude Code:** install each by name, as shown under [Claude Code](#claude-code). Invoke one by its namespaced name, for example `/python-pro:python-pro`. Installing by name checked with Claude Code 2.1.332.
- **Codex:** the Codex catalog does not list them, and they have not been tested there.

Nothing auto-updates them. To move the pin, open a pull request that:

1. Reviews the upstream changes to the two skill directories since the current SHA.
2. Changes `sha` for both entries in `.claude-plugin/marketplace.json` to the same new full 40-character commit SHA.
3. Bumps the plugin version in all three manifests, as described in [Releases](CONTRIBUTING.md#releases).

Installed users receive the new commit only when they update each of the two plugins by name, as shown under [Claude Code](#claude-code).

The release that adds `typescript-practices` and `typescript-review` removes the bundled `typescript-pro` plugin, which they replace. `typescript-practices` adapts its material and fixes the defects an audit found in it. If you installed `typescript-pro`, updating leaves it installed. It no longer loads, because the marketplace no longer lists it: `claude plugin list` reports it as failed to load, with `Plugin typescript-pro not found in marketplace company`. Uninstall it by name, so that two TypeScript skills do not compete on TypeScript work:

```sh
claude plugin uninstall typescript-pro@company
```

`claude plugin prune` does not remove it, however it was installed:

- If you installed it by name, `claude plugin prune --dry-run` reports `Nothing to prune`.
- If 0.12.0 to 0.18.0 installed it as a dependency of company-skills, `claude plugin prune` removes nothing and reports `cannot determine orphans: typescript-pro@company failed to load`. Once you uninstall `typescript-pro`, `claude plugin prune` works again and removes the other plugins those releases installed as dependencies.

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
| `review-audit` | Audit existing PR feedback against the PR head | Explicit or automatic |
| `review-cross-check` | Verify new findings and report which are new against existing PR feedback; reports only, so run `review-post` to publish them | Explicit or automatic |
| `review-post` | Post review findings to a PR with source-tagged inline comments and a review attestation | Explicit or automatic |
| `review-fix` | Verify findings and fix confirmed defects | Explicit or automatic |
| `run-report` | Log every problem an unattended run hits and publish a run report as a Claude artifact | Explicit or automatic |
| `vanta-triage` | Reconcile open Vanta vulnerability findings with Linear issues: file, retarget, refresh, realign, reopen, and close | Explicit or automatic |
| `vanta-remediate` | Build the Remediate queue from Todo Vanta Linear issues, patch dependencies, verify every lockfile, and open PRs | Explicit or automatic |
| `rust-sdk-dx` | Conventions for public Rust APIs in libraries and SDKs | Automatic while writing Rust library code |
| `rust-security` | Rules for Rust code that handles secrets, cryptography, and authentication | Automatic while writing Rust that touches secrets |
| `rust-testing` | Conventions for Rust tests: nextest, scenario modules, fake data, mocktail, paused time | Automatic while writing Rust tests |
| `golang-practices` | Conventions for writing Go: errors, concurrency, naming, interfaces, generics, testing, project structure, security, performance, dependencies and embedding wazero, with examples that compile and pass the race detector | Automatic while writing Go |
| `golang-review` | Review a Go change against a ten-area checklist, from error handling and concurrency to security, dependencies and breaking changes, with `go vet`, race-enabled tests with coverage, `gofmt`, `go mod tidy -diff` and an exported-API comparison as evidence, ending in a verdict | Explicit or automatic |
| `typescript-practices` | Conventions for writing TypeScript, and the JavaScript files in a TypeScript repository: type safety, errors, async code, testing, security, dependencies, performance, packages and exports, and the TypeScript check suite, with templates for `tsconfig.json`, `biome.json`, and oxlint, and examples that CI type-checks and tests | Automatic while writing TypeScript |
| `typescript-review` | Review a TypeScript change against an eleven-area checklist, from error handling and type safety to security, dependencies and breaking changes, with `tsc`, Biome, oxlint, publint, attw and a declaration comparison as evidence, ending in a verdict. Never installs the change's dependencies, and runs none of its code without a yes | Explicit or automatic |
| `aws-service-architecture` | Conventions for AWS services: ECS or Lambda, public by default, permission-based feature access, idempotent provisioning | Automatic while designing, building, or reviewing services |
| `filing-github-issues` | Draft and file well-structured GitHub issues on CipherStash repos | Explicit or automatic |
| `authoring-pull-requests` | Branch, commit, and open draft pull requests with a consistent structure | Explicit or automatic |
| `stacking-pull-requests` | Build, update, and merge a GitHub stack of pull requests that each need the one below, with GitHub's gh-stack extension | Explicit or automatic |
| `linking-github-issues` | Make the links GitHub stores between issues, pull requests, and branches (relates to, blocked by, sub-issues, closing pull requests, duplicates, and linked branches), and read each one back | Explicit or automatic |
| `plain-language` | Write, rewrite, and review prose in plain language (ISO 24495 and GOV.UK), with a bundled checker | Explicit or automatic |
| `implement-tickets` | Build a spec's `ready-for-agent` tickets into a chain of draft PRs, review and fix each one, and write a run report | Claude Code only: a person types `/company-skills:implement-tickets <spec number>` |

Code review skills (`review-*`) work with the findings of a code review: auditing a PR's existing feedback, cross-checking new findings against it, posting them, and fixing them. None of them performs the review itself. `golang-review` performs one for a Go change, and `typescript-review` for a TypeScript change, and each reports findings in the severities they take.

Convention skills, such as the Rust skills (`rust-*`), `golang-practices`, `typescript-practices`, and `aws-service-architecture`, carry rules rather than a workflow. Claude Code applies them automatically and hides them from the `/` menu. Codex selects them implicitly.

`review-audit` and `review-cross-check` require Python 3, Git, and `gh` authenticated for the target repository; `review-post` requires `gh` and `python3` or `jq`. `golang-review` requires Git and the Go toolchain to run its checks, and the GitHub MCP server or `gh` to review a pull request; without them it reviews by reading and reports the checks it could not run. When `golangci-lint` or `govulncheck` is not installed, it fetches it from the Go module proxy at the version `golang-practices` pins. `typescript-review` requires Git, and the GitHub MCP server or `gh` to review a pull request. When a tool of the TypeScript check suite is not installed, it fetches it with `npm`, or osv-scanner with the Go toolchain, at the version `typescript-practices` pins, with install scripts off. It never installs the change's own dependencies, so on a checkout without them it reports type checking and type-aware lint as limits of the review. These are local CLI dependencies; the plugin does not bundle an MCP server.

`stacking-pull-requests` requires Git, `gh` authenticated for the target repository, and GitHub's gh-stack extension. Its `SKILL.md` names the gh-stack version it was checked with. It installs the extension with `gh extension install github/gh-stack`. It asks first, unless you already asked for a stack.

`linking-github-issues` requires `gh` authenticated for the target repository. It runs these `gh` commands:

- `gh api graphql`, to look up node ids, to make each link and read it back, and to list GitHub's mutations;
- `gh repo view` and `gh pr view`, to compare a pull request's base with the default branch;
- `gh api repos/<owner>/<repo>/issues/<number>`, to read an issue's REST id, and `gh api repos/<owner>/<repo>/issues/<number>/sub_issues`, to add a sub-issue through REST.

The Vanta skills also need the Linear connector, read-only Vanta API credentials (`vanta-api.all:read`) with network access to `api.vanta.com` for `vanta-triage`, either as an environment network secret of type OAuth 2.0 client credentials for `api.vanta.com` or as `VANTA_CLIENT_ID` and `VANTA_CLIENT_SECRET`, and each target ecosystem's toolchain (`cargo`, `pnpm`/`npm`/`yarn`/`bun`, `go`, `poetry`/`uv`) for `vanta-remediate`. `vanta-remediate` also needs the GitHub MCP server for pull requests and `git` push access to the target repos; it does not use the `gh` CLI. Both run unattended, so they suit Claude Code routines.

`plain-language` is ported from [auxesis/plain-language-skill](https://github.com/auxesis/plain-language-skill) under the Apache License 2.0; its `LICENSE` and `NOTICE` files carry the licence, the Open Government Licence credit for the GOV.UK material, and the changes made here. The port ships the skill and its checker, `scripts/check.py`, which needs Python 3.9 or later and no packages. It does not ship the upstream plugin's hooks, which add the rules to every session and send back chat replies that break them; install that plugin separately if you want them.

`implement-tickets` runs a Claude Code workflow script that ships inside the skill, so the command is found in any repository. Only a person can start it, because typing the command is their opt-in to a run of up to four agents at once. It never merges a PR or marks one ready. Codex cannot run workflows, so in Codex it says so and stops. It needs Git and GitHub access for its agents. It uses two more things where they are there:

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

The code review skills were renamed in 0.8.0 and their deprecated aliases were removed in 0.10.0. This table is kept permanently so an old name always points to its replacement.

| Old name | New name | Notes |
| --- | --- | --- |
| `address-code-review` | `review-fix` | |
| `audit-pr-feedback` | `review-audit` | |
| `cross-check-review-findings` | `review-cross-check` | Ends at a report; run `review-post` to publish the findings |

## Contribute

Follow [CONTRIBUTING.md](CONTRIBUTING.md) to add or change a skill: naming, progressive disclosure, required behavior cases, releases, and the validation commands to run. Pull requests run `python3 scripts/validate.py`, `python3 -m unittest discover -s scripts/tests`, and each skill's `tests/` suite in GitHub Actions; the `claude plugin validate --strict` checks run locally only.

The `golang-practices` script tests check that every Go block in the skill's references is quoted from a file in its examples module. They also run each benchmark in that module once. A separate job runs the Go check suite, listed in [`references/checks.md`](plugins/company-skills/skills/golang-practices/references/checks.md), over the module.

The `golang-review` script tests check the skill's seeded-defect fixture, a sample change with at least one planted defect in each of the ten checklist areas. They check that every expected finding quotes the line it names, and that the base vets and passes with the race detector. They also reproduce each planted defect that a tool or a short probe can show, such as the race and a panic on empty input. Without Go, the Go checks in both skills' script tests are skipped locally with a message, and they fail in CI.

The `typescript-practices` script tests check that every TypeScript or JavaScript block in the skill's references is quoted from a file in its examples package. They need no Node. A separate job runs the TypeScript check suite, listed in [`references/checks.md`](plugins/company-skills/skills/typescript-practices/references/checks.md), over the package.

The `typescript-review` script tests check the skill's seeded-defect fixture, a sample change with one planted defect in each of the eleven checklist areas. They check that every expected finding quotes the line it names, that the base is clean, and that each planted defect comes from the change. They also check that no fixture answer appears in the skill's text.

See the official [Codex skills documentation](https://developers.openai.com/codex/skills/) and [Claude Code plugin marketplace documentation](https://code.claude.com/docs/en/plugin-marketplaces) for current publishing and installation options.

## License

The repository is licensed under the MIT License; see [LICENSE](LICENSE).

`plugins/company-skills/skills/plain-language` is licensed under the Apache License 2.0, and some of its content is public sector information under the Open Government Licence v3.0. See its [LICENSE](plugins/company-skills/skills/plain-language/LICENSE) and [NOTICE](plugins/company-skills/skills/plain-language/NOTICE). `plugins/company-skills/skills/golang-practices` adapts MIT-licensed material from [Jeffallan/claude-skills](https://github.com/Jeffallan/claude-skills); see its [LICENSE](plugins/company-skills/skills/golang-practices/LICENSE) and [NOTICE](plugins/company-skills/skills/golang-practices/NOTICE). `plugins/company-skills/skills/typescript-practices` does the same; see its [LICENSE](plugins/company-skills/skills/typescript-practices/LICENSE) and [NOTICE](plugins/company-skills/skills/typescript-practices/NOTICE). The plugin manifests declare the combined SPDX expression `MIT AND Apache-2.0 AND OGL-UK-3.0`.
