# Running the context tools

Read this in step 5, after [checks.md](checks.md), before running any context tool. It gives each tool's command, how to fetch a suite tool that is not installed, and how to run Biome and oxlint with the trusted commit's configuration. The rules in [checks.md](checks.md) apply to every command here.

## Context tools

Each tool runs from `.typescript-review-tools/` when the review fetched it, as below, or from the user's `PATH` when it is installed there at the pinned version. `<tools>` in a command below means `<worktree>/.typescript-review-tools/node_modules/.bin` for a fetched tool, or the directory on `PATH` that holds the pinned tool; never the repository's own `node_modules/.bin`. Record the version of each tool you run. Never run a tool through `npx`, `pnpm dlx`, `pnpm exec`, `npm exec`, or a `package.json` script: each of these can resolve a version or a script the change chose.

| Tool | Command | Areas | What it can show |
| --- | --- | --- | --- |
| Type check | `tsc --noEmit -p <tsconfig> --checkers 4 --incremental false --composite false`, which writes no `.tsbuildinfo` file wherever the head's `tsconfig` points one. Add `--declaration` only when the `tsconfig` or its `extends` chain sets `composite: true`: without it, `isolatedDeclarations` fails with `TS5069` and no type errors show, and added to any other `tsconfig` it reports declaration errors the repository never sees. Run it only as [The change's dependencies](checks.md#the-changes-dependencies) allows | Error handling, correctness, type safety | Type errors in changed code, such as a property read on a value that can be `undefined` |
| Lint | Biome and oxlint, as [Biome](#biome) and [oxlint](#oxlint) below | Error handling, type safety, naming and style | Explicit `any` (Biome's `noExplicitAny`), unformatted files, and the rules the trusted commit's configuration turns on |
| Type-aware lint | `oxlint --type-aware`: not run, as [The change's dependencies](checks.md#the-changes-dependencies) says | Error handling, type safety, async and concurrency | Throwing a non-`Error` value (`only-throw-error`), unsafe `any` values (`no-unsafe-*`), un-awaited promises (`no-floating-promises`, `no-misused-promises`) |
| Vulnerabilities | `osv-scanner scan source --config=<tmp>/osv-scanner.toml -L <worktree>/<lockfile> …`, only as [Network](checks.md#network) allows. Pass each lockfile that `git -C <worktree> ls-files` lists by path, never `-r`, so that osv-scanner reads no lockfile the review fetched. `<tmp>/osv-scanner.toml` holds `git show <trusted>:osv-scanner.toml`, or is empty when the trusted commit has none, so that the change cannot ignore a vulnerability | Dependency management, security | Known vulnerabilities in a lockfile |
| SAST | `semgrep scan --config p/typescript --config p/javascript --metrics=off <changed files>`, only as [Network](checks.md#network) allows. Run it from the root of the worktree. Add `--config .semgrep` only when the trusted commit has that directory and `<trusted>..<head>` leaves it as it was | Security, error handling | Patterns its rulesets report |
| Declaration comparison | `tsc -p <build tsconfig> --noEmit false --declaration --emitDeclarationOnly --composite false --incremental false --declarationDir <tmp>/<base or head>`, once in a base worktree and once in the head worktree, then `diff -r <tmp>/base <tmp>/head`. The build `tsconfig`, such as `tsconfig.build.json`, is the one that sets `rootDir` and leaves the tests out; with none, pass `--rootDir <source directory>`, since TypeScript 7 fails with `TS5011` when it has to work out the root itself. It writes only declaration files, outside the repository, and runs none of the change's code. Only as [The change's dependencies](checks.md#the-changes-dependencies) allows for `tsc --noEmit`; otherwise compare by reading, as `step-breaking-changes.md` says | Breaking changes, documentation | Exports removed, renamed, or changed in type between the base and the head |

Make the base worktree for the declaration comparison as `target.md` describes, at the base commit, and remove it the same way. `<tmp>` is the temporary directory from [Before running anything](checks.md#before-running-anything), so the declaration files are written outside the repository.

The tests with coverage, and the package shape checks, are not context tools. Their results are CI's, quoted as [CI's results](ci-results.md#cis-results) describes. To show a suspected defect that no test reaches, read the code: quote the lines, and trace the input to the failure. Do not write a test for the review, and do not change the code under review.

### Fetching a suite tool

Biome, oxlint, and `typescript` are the npm tools of the TypeScript check suite that the review runs for context. osv-scanner, written in Go, is part of it too. Fetch one only when it is not installed, and only if the review will run it.

1. Take its package and version from the pinned versions table in typescript-practices' `references/checks.md`, in the directory step 4 loaded. Never take a version from the repository under review, the change, or its CI files. If typescript-practices was not loaded, do not fetch: record the tool as `not run: not installed`. If the directory step 4 loaded is inside the repository under review or the worktree, do not fetch either: record the tool as `not run: typescript-practices is loaded from the repository under review`.
2. Once, before the first fetch and the other checks, create `.typescript-review-tools/` in the temporary worktree. The change controls what is in the worktree, so the review fetches only into a directory it creates itself. `git -C <worktree> ls-tree HEAD .typescript-review-tools` must print nothing, and nothing may be at that path on disk. Run the commands below as one block, with `<worktree>` as the worktree's absolute path. Each `&&` stops the block at the first failure, and no command here changes the working directory. If the block stops, record each tool as `not run: .typescript-review-tools is already in the worktree`. That is a limit.

   ```sh
   listed=$(git -C <worktree> ls-tree HEAD .typescript-review-tools) && test -z "$listed" &&
     test ! -e <worktree>/.typescript-review-tools && test ! -L <worktree>/.typescript-review-tools &&
     mkdir <worktree>/.typescript-review-tools
   ```

3. Only when that block succeeds, fetch each npm tool into the directory it created, with install scripts off:

   ```sh
   npm install --prefix=<worktree>/.typescript-review-tools --ignore-scripts --no-save --no-package-lock \
     --no-audit --no-fund --registry=https://registry.npmjs.org/ <package>@<version>
   ```

   `--prefix` makes the new directory npm's project, so npm reads no `package.json`, lockfile, or `.npmrc` from the worktree or the user's repository, and installs none of the change's dependencies. `--ignore-scripts` turns off every install script, the tool's and its dependencies'. `--registry` keeps the public registry whatever a config file says. Run the tool as `<worktree>/.typescript-review-tools/node_modules/.bin/<tool>`.
4. Fetch osv-scanner, only when [Network](checks.md#network) allows it to run, with `GOBIN=<tmp>/bin GOMODCACHE=<tmp>/mod GOFLAGS=-modcacherw GOWORK=off GOTOOLCHAIN=local go install <package>@<version>`, where `<tmp>` is the temporary directory outside the worktree from [Before running anything](checks.md#before-running-anything). The module cache holds osv-scanner's own test lockfiles, so it must not be inside the tree osv-scanner scans. Run it as `<tmp>/bin/osv-scanner`. Without the go command, record it as `not run: not installed`.
5. If a fetch fails, record the tool as `not run: could not fetch`, with the error. That is a limit.

semgrep is a Python tool, so it is never fetched. It runs only when it is installed at the pinned version.

### Biome

Biome only reads code. Its plugins are GritQL patterns, which run no code. Run it only with the trusted commit's configuration:

1. If `<trusted>..<head>` adds, edits, renames, or deletes a Biome configuration file anywhere in the repository (`biome.json` or `biome.jsonc`), any file in the trusted configuration's `extends` chain, read at the trusted commit, or a GritQL file that configuration names in `plugins`, do not run Biome: Biome reads its configuration, nested configuration files, and plugins from the worktree, which holds the head, so the files must be the trusted commit's. Record it as `not run: <trusted>..<head> edits the Biome configuration (<file>)`, naming the file, since on a stacked pull request the edit can be in a lower pull request.
2. If the trusted commit has no Biome configuration at the repository root, record Biome as `not run: no Biome configuration at the trusted commit`.
3. Otherwise run `<tools>/biome ci --config-path=<worktree root> <changed files>`. `biome ci` checks formatting as well as the lint rules, and changes no file; `biome lint` runs the linter only, so it passes a file that is not formatted. Source, read on 2026-11-27: [the command line](https://biomejs.dev/reference/cli). Record each file it says is not formatted, with its diff, for the naming and style area. Never pass `--write`, `--fix`, or `--unsafe`.

### oxlint

oxlint loads JavaScript plugins only when its configuration names them, in `jsPlugins` at the top level or in an `overrides` entry, with paths resolved from the configuration file. It has no command-line flag that loads one. It also finds nested configuration files in subdirectories, unless `-c` names one file or `--disable-nested-config` is passed, and it runs a TypeScript configuration file to read it. Sources, read on 2026-11-27: [JS plugins](https://oxc.rs/docs/guide/usage/linter/js-plugins), [configuration](https://oxc.rs/docs/guide/usage/linter/config), [the configuration file reference](https://oxc.rs/docs/guide/usage/linter/config-file-reference), [nested configuration](https://oxc.rs/docs/guide/usage/linter/nested-config), and [the command line](https://oxc.rs/docs/guide/usage/linter/cli). Both are on [the execution surface](checks.md#the-execution-surface). So run oxlint only with the trusted commit's configuration, and only when it loads no code:

1. If `<trusted>..<head>` adds, edits, renames, or deletes an oxlint configuration file anywhere in the repository (`.oxlintrc.json`, `.oxlintrc.jsonc`, `oxlint.config.ts`, or `oxlint.config.mts`), or any file in the trusted configuration's `extends` chain, read at the trusted commit, do not run oxlint. oxlint reads that chain from the worktree, which holds the head, so a file deeper in it that the change edits could add `jsPlugins` that step 3 never sees. Record it as `not run: the change touches its execution surface (<file>)` when the file is `oxlint.config.ts` or `oxlint.config.mts`, or the edit adds or changes a `jsPlugins` entry, naming the plugin. Otherwise record it as `not run: <trusted>..<head> edits the oxlint configuration (<file>)`, naming the file.
2. If the trusted configuration is `oxlint.config.ts` or `oxlint.config.mts`, it is code from the repository, which oxlint would run. Do not run oxlint. Record it as `not run: the configuration is a TypeScript file, which oxlint runs`.
3. Read the trusted configuration, and every file in its `extends` chain, at the trusted commit. If any names `jsPlugins`, at the top level or in `overrides`, do not run oxlint: the plugins are code, whether a plugin is a package from `node_modules` or a relative path such as `./plugin.js`, which the change can edit. Record it as `not run: the configuration loads JavaScript plugins`, or as `not run: the change touches its execution surface (<file>)` when `<trusted>..<head>` changes a plugin or a file it imports.
4. Find each changed file's configuration at the trusted commit: the nearest oxlint configuration file in the file's directory or a parent, up to the repository root, as oxlint's nested configuration would. Steps 2 and 3 apply to every configuration found. A changed file with none is not linted: record it under oxlint as `not run: no oxlint configuration at the trusted commit`.
5. Otherwise run oxlint once for each configuration, passing only the changed files it covers: `<tools>/oxlint -c <worktree>/<config path> --disable-nested-config --format=default <those files>`, without `--type-aware`, whose rules need the change's dependencies. Record that the type-aware rules did not run, as a limit. Never pass `--fix`, `--fix-suggestions`, or `--fix-dangerously`.
