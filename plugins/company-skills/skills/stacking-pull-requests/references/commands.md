# `gh stack` commands and exit codes

Read this when you need a command's non-interactive form, or when a `gh stack` command exits with a code other than 0.
SKILL.md names the gh-stack version these commands were checked against.

## Commands that never prompt

Some commands open a prompt or a full-screen view when they detect a terminal.
Complete the CLI setup in step 1 of SKILL.md first, then give each command its arguments.

| Run this | Not this |
|---|---|
| `gh stack init --base <base> <branch> ...` | `gh stack init` with no branch |
| `gh stack add <branch>` | `gh stack add` with no branch name |
| `python3 "<skill dir>/../using-github/scripts/guard_push.py" submit "<lease file>"` | `gh stack submit` |
| `gh stack view --json` | `gh stack view` |
| `gh stack checkout <stack, pull request or branch>` | `gh stack checkout` with no argument |
| `gh stack up`, `down`, `top`, or `bottom` | `gh stack switch` |
| `gh stack merge <pull request> --yes --<method>` | `gh pr merge` on a pull request in a stack |

- Never run `gh stack modify`, because the command works only in a full-screen view. If a command reports a paused `modify` session with exit code 10, run `gh stack modify --abort`.
- Pass `--remote origin` to `push`, `submit`, `sync`, `rebase`, and `link`. Without that flag, gh-stack stops in a clone with several remotes and no default remote.
- `gh stack <command> --help` lists a command's flags. `gh stack help <command>` prints only the general help.

## Exit codes

gh-stack defines these codes in `cmd/utils.go`, checked at the version that SKILL.md names.

| Code | Meaning | What to do |
|---:|---|---|
| 1 | The command failed, and has already printed the error. | Read the error, then stop and report it. |
| 2 | The branch is not in a stack. | Run `gh stack init` or `gh stack checkout <target>`. |
| 3 | A conflict. The meaning depends on the command. | See the next table. |
| 4 | A GitHub API call failed. | Run `gh auth status`, then try again once. If it fails again, stop and report the error. |
| 5 | The arguments are not valid. `gh stack merge` also returns 5 for a draft, a closed pull request, or one outside the stack. | Read the error. For a draft, stop and report the drafts. Do not mark a pull request ready unless the request asks. |
| 6 | gh-stack cannot choose between several stacks or remotes. | Check out a branch that only one stack contains, and pass `--remote origin`. |
| 7 | A rebase is already in progress. | Run `gh stack rebase --continue` or `gh stack rebase --abort`. |
| 8 | Another `gh stack` command has taken the lock. | Wait 30 seconds, then try again, up to three times. Then stop and report it. Do not delete the lock file. |
| 9 | GitHub refused the Stacks API. | Stop and report it. Do not switch to REST, which uses the same API, and do not set the bases alone. |
| 10 | A `modify` session is paused. | Run `gh stack modify --abort`. |

For any code that this table does not list, stop and report it.

### Exit code 3 by command

| Command | What code 3 means | What to do |
|---|---|---|
| `rebase` | The rebase stopped on a conflict, and is still in progress. | Fix the files, run `git add`, then run `gh stack rebase --continue`. |
| `sync` | The rebase hit a conflict. `sync` has already restored every branch, so no rebase is in progress. | Run `gh stack rebase --remote origin`, and resolve the conflict there. |
| `merge` | GitHub found a conflict when it tried to merge. | Stop and report it. |
| `checkout` | The local stack and the stack on GitHub list different branches. | Stop and report it. |

Only after `rebase` does `gh stack rebase --continue` work. After the other commands, it fails with "no rebase in progress".

`sync` exits with code 0 when the local stack and the stack on GitHub have diverged.
In that case, `sync` prints `Sync aborted` and changes nothing.
Check the output for that message.
