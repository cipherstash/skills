<!-- Generated from templates/skills/typescript-practices/references/checks.md in cipherstash/skills by scripts/build_guides.py. Edit the template, then run python3 scripts/build_guides.py. -->

# TypeScript check suite

The TypeScript check suite is the set of checks that gate every pull request in a TypeScript repository. They run in CI, and CI is the gate. Run any of these tools locally when it helps you get a change right, but do not treat a local run as the gate.

This reference targets TypeScript 7.0 and Node 24 at minimum. The [examples package](../examples/package.json) pins TypeScript 7.0 and sets `engines.node` to `>=24`. CI checks it with the latest Node LTS release.

## Pinned versions

Every tool version is pinned. A repository's CI uses these versions.

| Tool | Version | Package |
| --- | --- | --- |
| typescript | `7.0.2` | `typescript` on npm |
| @biomejs/biome | `2.6.9` | `@biomejs/biome` on npm |
| oxlint | `1.95.0` | `oxlint` on npm |
| oxlint-tsgolint | `7.0.2008` | `oxlint-tsgolint` on npm |
| vitest | `5.1.1` | `vitest` on npm |
| @vitest/coverage-v8 | `5.1.1` | `@vitest/coverage-v8` on npm |
| fast-check | `4.11.0` | `fast-check` on npm |
| @fast-check/vitest | `0.5.0` | `@fast-check/vitest` on npm |
| publint | `0.3.25` | `publint` on npm |
| @arethetypeswrong/cli | `0.18.5` | `@arethetypeswrong/cli` on npm |
| osv-scanner | `v2.7.1` | `github.com/google/osv-scanner/v2/cmd/osv-scanner` |
| semgrep | `1.186.0` | `semgrep` on PyPI |

Each npm tool except attw is an exact devDependency, fixed by a committed `pnpm-lock.yaml` and installed with `pnpm install --frozen-lockfile`. A caret or tilde range is not pinned. pnpm itself is pinned in `packageManager`, such as `"packageManager": "pnpm@12.23.0"`. CI runs attw with `pnpm dlx @arethetypeswrong/cli@<version>`, because attw depends on its own exact TypeScript, which would put a second TypeScript in the lockfile. That pins only attw itself: its dependencies are resolved again on every run, and osv-scanner does not scan them. `pip install` resolves semgrep's dependencies the same way. osv-scanner and semgrep are pinned in the workflow. semgrep has one pin, shared by every language's suite.

Three things float by choice. CI uses the latest Node LTS release, through `actions/setup-node` with `node-version: lts/*`. It builds osv-scanner with the latest stable Go, through `actions/setup-go` with `go-version: stable`. semgrep reads the latest `p/typescript` and `p/javascript` rulesets. Any of them can fail a pull request that did not cause the finding. Fix the finding.

The oxlint-tsgolint pin moves with the TypeScript pin, in the same pull request. Its version starts with the TypeScript version it is built on, but a prefix alone is ambiguous (`7.0.2008` also starts with `7.0.20`), so this sentence names the pair: `7.0.2008` is built on TypeScript `7.0.2`. Update both versions in it with the pins.

## The checks

- **Type check**: `tsc --noEmit -p <tsconfig> --checkers 4`, once for every `tsconfig` in the repository. TypeScript 7 can order some results by checker, so the `--checkers` count is fixed. Start from the template [assets/tsconfig.json](../assets/tsconfig.json). It sets the required compiler settings: `strict`, `noUncheckedIndexedAccess`, `exactOptionalPropertyTypes`, and `verbatimModuleSyntax`, plus `isolatedDeclarations` for a published package. A repository's own `tsconfig` may add settings, but must not turn these off.
- **Format and general lint**: `biome ci --error-on-warnings`. Start from the template [assets/biome.json](../assets/biome.json).
- **Type-aware lint**: `oxlint --type-aware --deny-warnings`, with oxlint-tsgolint installed. Start from the template [assets/oxlintrc.json](../assets/oxlintrc.json), and save the copy as `.oxlintrc.json` at the package or repository root. oxlint finds that name by itself, but not `oxlintrc.json`, so a copy under the template's name runs none of the type-aware rules unless `-c` names it. The template turns on the rules for un-awaited promises, unsafe `any` values, and throwing a non-`Error` value. A repository's own configuration may turn on more rules, but must keep these.
- **Tests and coverage**: `vitest run --coverage --coverage.provider=v8`. There is no coverage threshold.
- **Vulnerabilities**: `osv-scanner scan source -r .`, over every lockfile. It fails on any known vulnerability.
- **SAST**: `semgrep scan --config p/typescript --config p/javascript --error --metrics=off`, plus `--config .semgrep` when the repository has its own rules in `.semgrep/` at its root. Keep test files in the scan: a root `.semgrepignore` replaces semgrep's default list, which skips test directories.
- **Package shape**: publint (`publint --strict`) and attw (`attw --pack .`) for every package that does not set `"private": true`. Build the package first. A package that publishes ESM only, as new packages do, runs attw with `--profile esm-only`.
- **Untrusted input**: a function that parses or decodes untrusted input must have a fast-check property test, written with `@fast-check/vitest`. Untrusted input is bytes from outside the process, such as a request body, a file, or a message. In pull request CI, every property test runs with a fixed seed and a set number of runs: it imports `fc` and `test` from a module that first calls `fc.configureGlobal({ seed: 42, numRuns: 100 })`, as [testing.md](testing.md) shows. Random seeds and longer runs go in a scheduled job, never in pull request CI. CI cannot tell that a property test is missing, so code review enforces this rule.

## The execution surface

typescript-review may run `tsc`, Biome, oxlint, osv-scanner, and semgrep to understand a change. It never runs the change's tests, never builds it, and never runs its package scripts: CI does those. The execution surface is the files that would make one of those tools run code from the repository:

- oxlint JavaScript plugins named in oxlint's configuration (`jsPlugins`, at the top level or in `overrides`), and the files they import. oxlint runs them while it lints.
- oxlint's configuration when it is a TypeScript file, `oxlint.config.ts` or `oxlint.config.mts`, since oxlint runs that file to read it.

When a change adds, edits, renames, or deletes one of these files, a review does not run oxlint. A review also does not run oxlint when the configuration it would use names `jsPlugins` or is a TypeScript file, since that is code from the repository too.

Nothing else is on the surface:

- `tsc` runs no code from the repository, whether it checks types or emits declaration files. The `plugins` in a `tsconfig` are language service plugins, which an editor loads and `tsc` does not.
- Biome's plugins are GritQL patterns, which Biome matches against the code without running any of it.
- osv-scanner reads lockfiles, and semgrep reads source and its rules.
- The test runner's configuration and setup files (the Vitest and Vite files CI loads), build configuration such as `tsup.config.*`, and `package.json` scripts such as `prepare` and `prepack` are not on the surface. They run only when the tests run or the package is built or packed, which CI does and a review never does.

## When a check is in place

A check is in place when it is a GitHub Actions step that:

- runs on `pull_request`. A path-filtered trigger counts only alongside a changes job that fails closed;
- blocks: it has no `continue-on-error`, even when a later step enforces its result, no `|| true`, and no other way of ignoring the tool's exit status, such as a shell set without `-e` (`shell: bash {0}`), or a pipe such as `osv-scanner scan source -r . | tee out.txt` under the default shell, which sets no `pipefail`;
- covers every package, except test fixtures that contain planted defects. A `pnpm -r` or Turborepo run that skips a package without the script does not cover it;
- pins its version. `@latest`, `npx <tool>` with no version, and a range with no frozen install do not count. A step pinned at another exact version is still in place.

## Exemptions

A repository may leave a check out only through an exemption architecture decision record (ADR). The ADR is a file in `docs/adr/` on the repository's default branch, added through an issue and a reviewed pull request. It:

- names each check it exempts, and each package it covers;
- gives the reason;
- links the issue it came from and the pull request that adds it. The ADR counts once that pull request is merged.

An ADR leaves out only the checks and packages it names. A pull request cannot exempt itself by adding one.
