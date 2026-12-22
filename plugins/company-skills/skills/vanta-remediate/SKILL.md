---
name: vanta-remediate
description: "Patches dependency vulnerabilities tracked by Vanta Linear issues: bumps every vulnerable lockfile entry, verifies the fix, opens a GitHub PR, and moves the issue to In Review; also assesses container OS-package issues on request. Use when asked to fix or open PRs for Vanta or Dependabot vulnerability findings, work a CIP Remediate issue, or run the scheduled Vanta remediation. Does not query Vanta or file issues (vanta-triage), review PRs, fix AWS configuration findings, or perform feature upgrades."
argument-hint: "[CIP-XXXX ...] [dry run]"
---

<!-- Generated from templates/skills/vanta-remediate/SKILL.md in cipherstash/skills by scripts/build_guides.py. Edit the template, then run python3 scripts/build_guides.py. -->

# vanta-remediate

Load the using-github skill for its GitHub rules before working with a pull request or GitHub issue.

Turn Todo Vanta issues in Linear into verified pull requests. A patch counts only when [scripts/deps.py](scripts/deps.py) shows that no lockfile in the repository still resolves a vulnerable version. The package manager exiting 0 is not enough: a transitive pin or a second lockfile routinely survives a bump.

The run never asks a question, and behaves the same whether a person is present or not. When a decision belongs to a human, it leaves the evidence on the Linear issue and moves on. A request that names a package but neither an issue nor enough to find one (no matching open `[Vanta] Remediate` issue, and the repo or the fix version missing) is reported as **skipped**, and no work starts on it. The report names the package, says the search for a matching open `[Vanta] Remediate` issue found none, names what is missing (the repo, the fix version, or both), says no work started, and says that an issue id, or the missing repo or fix version, would let it go on.

## Start of run

- In a working tree, create a fresh private run directory under `.scratch/vanta-remediate/` at its root and put `*` in the run directory’s `.gitignore`. Outside a working tree, use `mktemp -d`. Use this directory as `<scratch>` for run data and create `<scratch>/todo/` empty when building the queue. Never reuse a directory from an earlier run. Keep `<scratch>` for inspection if the run leaves a worktree or reports a cleanup failure. Otherwise remove it after reporting.
- For temporary clones and worktrees, create a separate private directory `<checkout-tmp>` outside the working tree so local tools cannot discover their source files. Remove it after worktree cleanup. If a worktree there is kept or cleanup fails, keep `<checkout-tmp>` and report its path.
- Make a run id, `<run id>` below (`python3 -c 'import uuid; print(uuid.uuid4())'`), and pass it as `--run-id` to every `--create` and `--cleanup` call.

## Inputs

- **Issues**: one or more `CIP-XXXX` ids. A request that names a repo, package, and fix version directly is worked the same way. First look for a matching open `[Vanta] Remediate` issue and use it if found. Otherwise skip every Linear step, and name the branch `fix/vanta-<package slug>`, never a bare `fix/<package>` a human may already use. With no issue there is no advisory block: the one fix check is `--ecosystem <eco> --package <pkg> --target <version> …`, there is no residual check, and the report says the advisories were not checked.
  - With neither, build the **Remediate queue** from every page of Todo issues:
    1. Call `list_issues` with `state: "Todo"`, `project` from the config, `limit: 250` (the largest page), and `fields: ["id", "title", "status", "statusType", "priority", "dueDate"]`. Follow `cursor` until `hasNextPage` is false.
    2. **Never pass `query`.** The connector's text search for `[Vanta] Remediate` returned unrelated issues and missed real Remediate issues, so runs reported "no Todo issues" for days.
    3. Save each response to its own file, `<scratch>/todo/page-<n>.json`, as returned, numbering pages consecutively from 1 in fetch order. A result too large to show inline is already saved by the host; copy that file unchanged to its numbered file in `<scratch>/todo/`. Before building the queue, confirm that this directory holds one file for every fetched page and only this listing's pages.
    4. Run `python3 <skill dir>/scripts/remediate_queue.py --pages <scratch>/todo/* > <scratch>/queue.json`, adding `--include-assessments` on a request to "include assessments". The script requires consecutive `page-<n>.json` filenames starting at 1, with only the highest numbered page reporting `hasNextPage: false`; argument order does not matter. An exit 2 names the file and why: redo the fetch and save it as returned, keeping the original fetch order rather than renumbering an incomplete set. A second rejection stops the run with the error.
    5. Take issues in `queue` order until 5 end in **PR opened**, **existing PR linked**, or **already fixed**, or 15 have been examined. Skipped and blocked issues don't count toward the 5, so a few stuck issues cannot starve the queue. Assess issues, when included, share the same order and slots.
    6. Carry the queue summary into the Report below, including excluded issue ids. An empty queue with `unrecognised` ids still needs human correction; only an empty queue with no such ids has nothing to remediate.
- **Mode**: apply by default. A dry run patches and verifies in a worktree but does not push, open PRs, or write to Linear. It keeps the worktree for inspection only when it holds a diff, and, for a clone under `$VANTA_REPOS_BASE`, later runs on that issue are blocked until a human removes it. A kept worktree of a temporary clone stays in `<checkout-tmp>` and blocks nothing.
- **Configuration**: the Linear team and project, and the image-to-repo map, are in vanta-triage's config, `<skill dir>/../vanta-triage/references/config.json`. If that file is missing, stop the run and report it. Read the values from the file; at the time of writing they are team **Product Engineering** and project **AppSec (ongoing)**, and the GitHub org is fixed at **cipherstash** (it is not in the config). Repos are looked up locally under `$VANTA_REPOS_BASE` (default `~/src`) before cloning.

Needs `git` with push access to the target repos, Python 3, an authenticated `gh`, the target ecosystem's toolchain (`cargo`, `pnpm`/`npm`/`yarn`/`bun`, `go`, `poetry`/`uv`), and the Linear connector's tools. Stop the run and report a missing Linear connector, or a `gh` that is missing, unauthenticated or refused. Even a dry run needs PR history to choose the worktree safely. An issue whose ecosystem toolchain is missing is **blocked**, with the missing tool named.

## Scripts

Resolve each script from this skill's directory, except read.py, which is in using-github's. All are Python 3.9+, standard library only (workspace.py also calls `git`, and read.py calls `gh`), and each docstring is the full contract. Save every JSON output under `<scratch>`.

- **[scripts/remediate_queue.py](scripts/remediate_queue.py)** `--pages <file> … [--include-assessments]` reads the saved Todo pages and prints `{queue, issues_read, pages_read, selected, aws_configuration, unrecognised}`. It selects only titles with the full Remediate shape (plus Assess titles with the flag), leaves out AWS configuration issues (`[Vanta] Remediate "{test name}"`), and orders by priority, then due date. It exits 0, even for an empty queue, and 2 on input that isn't connector output as returned.
- **[scripts/checks.py](scripts/checks.py)** `--issue <file>` reads a saved `get_issue` result and prints the exact deps.py checks for it. It prints `{status, reasons, repo, ecosystem, package, targets, advisories, fix_checks, residual_check, unfixed_advisories, …}`. It exits 0 for `ok`, 1 for `skip` (`reasons` says why), and 2 on bad usage or an unreadable file.
  - It reads only the fenced `json` advisory block in triage's generated section, never the Markdown table. It trusts the block only when the block's recomputed digest matches the section's `Advisory set:` line and its key matches the `Vanta key:` line. Anything else is a skip that says "needs a triage refresh".
  - It keeps every advisory in a check. A fixed advisory with no range, or a title whose targets differ from the block's, adds a `--target`-only fix check beside the range check. A differing title also adds a `--target`-only check on the block's targets, so a hand-edited title can never lower the fix version. An advisory with no fix always goes into the residual check, with a range matching every version when Vanta gave none, and its id into `unfixed_advisories`.

- **[scripts/deps.py](scripts/deps.py)** `<dir> --ecosystem <eco> --package <pkg> --target <v> … --affected "<range>" …` prints the resolved versions as JSON. Exit 0: every lockfile was read in full and nothing resolved is vulnerable, including when the package is absent. Exit 1: a resolved version is vulnerable (`vulnerable` lists each lockfile and version). Exit 2: bad usage, or a lockfile or entry that could not be read, including the scanned package locked without a resolved version; `unsupported` names it.
- **[scripts/gate.py](scripts/gate.py)** is the evidence gate. It reads deps.py's JSON and exit codes (or, for a container claim, a determinations file checked against checks.py's output), and decides whether they support a claim on the ref they came from. It prints `{pass, outcome, reasons, notes, must_name_unfixed}` and exits 0 on a pass, 1 on a failure, and 2 on bad usage. A missing or unreadable input fails the gate; it never passes. It fails on any `unsupported` entry, because the run cannot check such a file itself, and no person overrides the gate. **No issue moves to Done or In Review, and no PR is linked or opened, without a passing gate result for that claim.** The one exception is `--claim container`: its `pr-todo` and `draft-todo` outcomes fail the gate yet open and link a PR while the issue stays in Todo, as [references/containers.md](references/containers.md) defines. When `must_name_unfixed` is non-empty, the PR body and the Linear comment name each advisory in it.
- **`<skill dir>/../using-github/scripts/read.py prs`**, the using-github skill's script, prints a repo's PRs as a JSON list, read to the last page. `--mentions` keeps the ones that may already fix the package. `--state all --head` lists every PR from one branch, for workspace.py. It exits 0 only when every page was read. **Any other exit stops the run**: report its error, and write nothing to GitHub or Linear.
- **[scripts/workspace.py](scripts/workspace.py)** decides where a worktree may start, and creates or removes only worktrees this run owns. Inspection never changes anything. It prints `{action, base, pr, reasons, evidence}` and exits 0 for `create` or `resume`, 1 for `blocked`, and 2 on bad usage or a git failure.
  - `--create` makes the worktree and writes an ownership marker, `vanta-remediate-owner`, holding this run's id, into that worktree's git directory. The marker sits outside the working tree, so it never shows in a diff.
  - `--cleanup` removes a worktree only when its marker holds this run's id, and deletes the local branch only when it is not on origin and holds nothing beyond the default branch. It refuses anything else and deletes nothing.
  - Ownership is therefore checked, never assumed: a leftover worktree from a dry run, an interrupted run, or a human always blocks.

## Per issue

Process issues one at a time. Each issue ends in exactly one outcome: **PR opened**, **existing PR linked**, **already fixed**, **blocked**, or **skipped**. Record it with the evidence. A deps.py measurement means: run `deps.py <dir> <args>` for each list in checks.py's `fix_checks`, and for `residual_check` when it is not null. Save each stdout to its own file and keep each exit code. Pass every fix check to gate.py as its own `--fix <file> --fix-exit <code>` pair. Pass the residual check as `--residual <file> --residual-exit <code>`, and each `unfixed_advisories` id as `--unfixed-advisory <id>`. Leave no check out: gate.py passes only when every fix check exits 0.

1. **Read the issue.** Call `get_issue` with `description`, `status`, and `attachments`, save the result to `<scratch>/<id>.json` as returned, and call `list_comments` for the issue to find this skill's latest comment and the `Advisory set:` value it recorded (`get_issue` does not return comments). Then run `checks.py --issue <scratch>/<id>.json > <scratch>/<id>-checks.json`.
   - **`skip`** is the outcome **skipped**, with checks.py's `reasons` in the report. This covers:
     - an issue with no advisory block, or a block that fails its integrity check. Triage refreshes the issue on its next run; never read the table or the title instead.
     - an issue with no GitHub repo (an asset name is not a repo: never clone or search for it).
     - a title that is not a Remediate title.
   - **`[Vanta] Assess` issues** whose block passes the integrity check come back as `skip` with `kind: "container"` and their `images`, `repo`, and `advisories` filled in; branch on `kind`, not the title. Vanta often reports no fix, and deps.py does not read OS packages. Find and fetch the clone as in step 2, and make the worktree as in step 4. Then follow [references/containers.md](references/containers.md) in place of step 2's measurement and steps 3, 5, and 6. Step 6's commit, clean-tree check, and changed-file listing still apply before its gate. Its PR goes through step 7, which moves the issue to In Review only on the gate's `pr-in-review` outcome. An Assess issue whose source repo is unknown, both in the block's `repo` and in the config's `images` map, is **skipped**.
   - **`ok`**: take the repo, ecosystem, package, and targets from checks.py's output. It spells the package as Vanta does (Go module paths are case-sensitive). Its `fix_checks`, `residual_check`, and `unfixed_advisories` are every measurement below. checks.py applies the stale-title, no-fix, and missing-range rules itself; never add, drop, or edit a check.
   - **In Review.** The Remediate queue lists only Todo issues, so this check runs only for an In Review issue passed by id.
     - With an open PR attached (its number is in the list that `<skill dir>/../using-github/scripts/read.py prs --repo <owner>/<repo>` prints), the issue is in flight: the outcome is **skipped**, unless its `Advisory set:` value differs from the one in this skill's last comment. Triage refreshes a description without moving its state. On a difference, find and fetch the clone as in step 2, then measure the PR as in step 3. On `linked`, comment the gate result with the new `Advisory set:` value and keep the issue In Review: outcome **existing PR linked**. Otherwise comment the gate's reasons with the new `Advisory set:` value and move the issue to Todo: outcome **blocked**.
     - With no open PR (its PR merged or closed), continue from step 2. A merged PR whose residual check still matches is handled under [Blocked outcomes](#blocked-outcomes).
   - **Any other state** (Backlog, Done, Canceled): the outcome is **skipped**, with the state in the report.

2. **Measure the default branch.**
   - Check the candidate clone at `$VANTA_REPOS_BASE/<repo name>` if present.
     From the target clone, run `python3 "<skill dir>/../using-github/scripts/checkout.py" origin`. Use the returned `host`, `owner` and `name` for that clone.
     Use that clone only when its host and repository match the issue’s target. Otherwise create the temporary clone with `git clone https://github.com/<owner/repo>.git <checkout-tmp>/<repo name>`. Never patch the user's checkout or its branches.
   - Run `git -C <clone> fetch origin`, and run `checkout.py default-branch` from that clone and record its `branch` as `<default>`.
   - Create a measurement worktree: `workspace.py --clone <clone> --path <fresh path under checkout-tmp> --detach origin/<default> --create --run-id <run id>`. Measure in it, then `--cleanup` it.
   - Run `gate.py --claim already-fixed --ref-kind default` with every check from that measurement.
     - `already-fixed`: mark the issue **Done** with a comment carrying the deps.py summaries, the commit sha (`git -C <clone> rev-parse origin/<default>`), and the `Advisory set:` value. Vanta clears it on its next scan, and vanta-triage reports it as awaiting rescan until then. Outcome **already fixed**.
     - `patch`: the default branch is still vulnerable; continue.
     - `blocked`: comment the gate's `reasons` and the deps.py summaries. Typical causes: only unfixed advisories remain, or a file could not be read. Outcome **blocked**.

3. **Check for a PR already in flight.**
   - Run `<skill dir>/../using-github/scripts/read.py prs --repo <owner>/<repo> --base <default> --mentions <package>`. It lists the **candidates**: the open PRs into the default branch, from Dependabot or a person, whose title or head branch names the package.
   - A title alone proves nothing: Dependabot often bumps one `package.json` without touching the lockfile. Measure each candidate:
     - Run `git -C <clone> fetch origin +pull/<n>/merge:refs/vanta-remediate/<run id>/pr-<n>`, the result of merging it, and use `--ref-kind merge`. The ref is this run's own, named by its run id, never `FETCH_HEAD`, which every fetch in the clone shares, so another run fetching at the same time, even for the same issue, cannot swap in another commit.
     - When GitHub has no merge ref (a conflict), fetch `+pull/<n>/head` into the same ref instead and use `--ref-kind head`. The gate's note says the comment must mention this.
     - Record the measured sha with `git -C <clone> rev-parse refs/vanta-remediate/<run id>/pr-<n>`, then measure in a `--detach refs/vanta-remediate/<run id>/pr-<n>` worktree, as in step 2.
     - Once the measurement ends, whatever its result, and also when it or its `--cleanup` fails, delete the ref with `git -C <clone> update-ref -d refs/vanta-remediate/<run id>/pr-<n>`. When the delete fails, list the ref in the report.
   - Run `gate.py --claim linked --ref-kind <merge|head> --pr-base <base> --default-branch <default>` with every check from that measurement. For this skill's own branch, also pass `--diff-files` (step 6's list).
   - On `linked`: `save_issue` with `links: [{url, title: "GitHub PR"}]` and `state: "In Review"`, plus a comment carrying the deps.py summaries, the GitHub ref measured (`pull/<n>/merge` or `pull/<n>/head`) and the recorded sha, any `must_name_unfixed` advisories, and the `Advisory set:` value. Outcome **existing PR linked**.
   - On `not-linked`: note the PR and the gate's reasons in the report and in this skill's PR body. A PR whose head is this issue's branch is resumed in step 4 and updated in step 7, never duplicated.

4. **Worktree.** The branch is `fix/<id lowercased>-<package slug>`. The package slug is the package name with `@` dropped and `/` turned into `-`. The path is `<clone>-<id lowercased>` for a local clone, or a fresh path under `<checkout-tmp>` otherwise.
   - Run `<skill dir>/../using-github/scripts/read.py prs --repo <owner>/<repo> --state all --head <branch> > <scratch>/prs.json`.
   - Run `workspace.py --clone <clone> --path <path> --branch <branch> --default <default> --pr-json <scratch>/prs.json --create --run-id <run id>`.
     - `blocked`: the outcome is **blocked**. Report its `reasons` and `evidence` (the leftover's status, including ignored files, or the commits that would be lost), and delete nothing. Never work around it with `git worktree add -B`, `worktree remove`, or `branch -D`: `-B` silently resets a branch holding commits.
     - `resume`: a previous run pushed `<branch>`. The worktree starts from `origin/<branch>`, which may already carry the patch, and may hold a human's later commits, which are kept. When `pr` is set, that open PR is this issue's PR: update it in step 7.
     - `create`: the worktree starts from `origin/<default>`.
   - **Every outcome from here on ends with `workspace.py --clone <clone> --path <path> --cleanup --run-id <run id>`.** The exceptions are a dry run that left a diff, and a refused cleanup, which goes in the report.

5. **Patch.** Follow [references/ecosystems.md](references/ecosystems.md) for the ecosystem. It escalates from an in-range update, to a manifest bump, to an override, and says when to stop. Fix every lockfile deps.py listed, not only the root one. A resumed worktree whose fix checks already all exit 0 needs no patch.

6. **Verify.**
   - Run the ecosystem's lockfile consistency check from ecosystems.md. CI runs the test suites, so don't run them locally.
   - Sign changes in the worktree with `git commit -S`; a resumed branch that already passes has none. The commit message is `fix(deps): patch <package> to <landed version(s)>`. Leave out the Linear id: some repos are open source, and the branch name already carries the id, which Linear's GitHub integration links on.
   - `git -C <path> status --porcelain` must print nothing, so what is measured is what will be pushed.
   - Measure the worktree. From the worktree run `checkout.py merge-base --base <default>`, then list the branch's changes with `git diff --name-only <mergeBase> HEAD`, which covers commits a human pushed as well as this run's.
   - Run `gate.py --claim opened --ref-kind fix-branch --diff-files <those files>` with every check from that measurement. Only manifests, lockfiles, and requirements or constraints files (the dependency files deps.py reads) may change.
   - On a failure, the outcome is **blocked**.
     - Comment the gate's reasons and the deps.py output.
     - When the target was not reached, also comment what pins the old version (the dependents chain from `cargo tree -i`, `pnpm why`, `npm explain`, or `go mod why`) and the smallest change that would unblock it.
     - A scope failure means the toolchain or a human changed other files: leave the branch for a human.

7. **Push and open or update the PR** (skip in dry-run mode).
   - Before pushing, run `python3 "<skill dir>/../using-github/scripts/signatures.py" <mergeBase> HEAD` in the worktree. Stop on failure. Preserve `U` and `E` signatures and report `B`, `X`, `Y` or `R`.
   - From the worktree, push with `git push -u origin HEAD:refs/heads/<branch>`.
     Compare the SHA from `git ls-remote origin refs/heads/<branch>` with the local `HEAD`. Report publication only on a match. On refusal or an unverified tip, preserve the local commits and report the error and observed tip.
   - On a rejected push, mark the issue **blocked**.
   - PR body: each advisory (id, link, severity), each lockfile's version before and after, the verification run, and every advisory in `must_name_unfixed`, marked as still unfixed. Write it to `<scratch>/pr-body.md`.
   - When step 4 returned a `pr`, update that PR in place: `gh api --method PATCH repos/<owner>/<repo>/pulls/<pr> -F "body=@<scratch>/pr-body.md"`.
   - Otherwise open one, with `GH_REPO=<owner>/<repo>` set in the command environment: `gh api --method POST repos/{owner}/{repo}/pulls -f "title=fix(deps): patch <package> to <version>" -f "head=<branch>" -f "base=<default>" -F "body=@<scratch>/pr-body.md" -F draft=<true|false>`. Type `{owner}/{repo}` literally, so the host's permission rules match the command. Use the response's `html_url` for Linear.
   - Draft when the patch changed a direct dependency's major line (0.x minor counts as major), or when the container gate returned `draft-todo` (mark it unverified), and say why in the body.
   - Linear:
     - `save_issue` with `links: [{url: <PR url>, title: "GitHub PR"}]` and `state: "In Review"`. For an Assess issue, set In Review only on `pr-in-review`.
     - A comment summarising the before and after versions, the head sha, any `must_name_unfixed` advisories, the draft reason when the PR is a draft, and the `Advisory set:` value. Step 1's In Review check compares against that value.

   Outcome **PR opened**.

### Blocked outcomes

A blocked issue stays in, or moves back to, **Todo**. An In Review issue whose PR has merged, but whose residual check (an advisory with no fix) still matches on the default branch, goes back to Todo with the residual summary. Post a blocked comment only when its evidence differs from this skill's last comment on the issue, so scheduled runs don't repeat themselves. A blocked issue in a request with no Linear issue goes in the report only.

## Report

When the run stopped early, lead with why: the missing connector, tool or config, or the `gh` or read.py error.

For a queue run, give `issues_read`, `pages_read`, and `selected`, list `aws_configuration` ids as left out, and list every `unrecognised` id as skipped because its title needs human correction. Include these ids even when no issue was selected.

One line per issue: id, outcome, repo, package, versions before → after, the PR link or the reason. Then anything unsupported, blocked, or needing a human decision (draft major bumps, container determinations to file in Vanta, leftover worktrees, branches and `refs/vanta-remediate/` refs, refused cleanups). In dry-run mode, list each kept worktree path and its diff stat, and say plainly that nothing was pushed or written. Also tell the human that each kept worktree must be removed by hand (`git worktree remove --force <path>`) and its branch deleted (`git branch -D <branch>`), after saving anything committed there, and that a leftover ref is safe to delete with `git -C <clone> update-ref -d <ref>`; for a `$VANTA_REPOS_BASE` clone, the issue cannot be applied until then. If the clone is temporary, give the `<checkout-tmp>` path to remove once its worktrees are no longer needed.

## Boundaries

- Never force-push, rewrite a branch that has a PR with review activity, merge PRs, or push to a default branch.
- Never weaken a lockfile check (`--no-frozen-lockfile` in CI config) or delete a lockfile to regenerate it, to make a bump pass.
- Never remove a worktree or delete a branch except through `workspace.py --cleanup`.
- Close nothing on the strength of a PR alone; vanta-triage closes issues when Vanta stops reporting them. The one exception is step 2's already-fixed case, which rests on the default branch's lockfile evidence.
