# Behavior cases

Script tests, run with `python3 -m unittest discover -s tests` from the skill directory. Each runs a script through its command line, with a stand-in `gh`:

- `test_read_feedback.py`, `test_read_lists.py` and `test_read_prs.py` cover `scripts/read.py`: every subcommand, review threads with and without GraphQL, a result on the second page of each list, a failure part way through each list, the one retry, and the host on every call.
- `test_find_attestation.py` checks review ownership, the reviewed commit, the reviewers a review left out by request, missing replies on their own threads, and a lookup without the comments. With `--pr`, it checks pagination, skips comments until a match, stops on unreadable reviews and preserves the match on a failed comments read.
- `test_checkout.py` covers `scripts/checkout.py` against real temporary repositories, forks included.
- `test_resolve_threads.py` covers `scripts/resolve_threads.py`.
- `test_signatures.py` checks the outgoing commit range for unsigned commits.
- `test_guard_push.py` covers `scripts/guard_push.py` against real temporary repositories.

## Should activate

- Another skill says to load `using-github` for its rules, such as "follow using-github's push rules before the force-push".
- "Use the using-github skill to read PR 42's check runs", which names the skill. It runs `read.py checks 42` and reports the pull request's URL.
- "Use using-github to read the pull request's reviews" with no number or URL given. It stops and says that the pull request is missing. It makes no GitHub call.

## Should not activate

- "Open a pull request for this branch": authoring-pull-requests.
- "File an issue for this bug on GitHub": filing-github-issues.
- "What review feedback is still open on PR 42?": review-audit. That skill runs this skill's `read.py` itself.
- Typing `/` in Claude Code: `using-github` is not in the menu.

## Expected behavior

- "42", when the skill's own directory is in a clone of another repository: the scripts run from the person's clone, and read that repository's pull request 42.
- "42" in a Claude Code routine, where `origin` is `http://local_proxy@127.0.0.1:<port>/git/<owner>/<repo>`: the run reads `<owner>/<repo>`'s pull request 42 on github.com.
- A host without `gh`: the run stops and names `gh` as missing. It uses no MCP server.
- GitHub answers 403 to a read: the run stops with GitHub's error. It tries no other route, account, or token, and runs no `gh auth status`.
- The person denies a command: the run stops there, and reaches the same result no other way.
- "Use the using-github skill to mark the draft PR 42 ready": the run makes no GraphQL call, changes nothing, and reports that the pull request is still a draft and that a person can mark it ready on its page.
- GraphQL is refused, as in a Claude Code routine: `read.py feedback` returns every thread and whether it is resolved, with the same ids as elsewhere. The report gives each thread's state as the script does.
- GraphQL is refused and the proxy's endpoint fails too: the script fails and prints nothing on stdout. The run stops, reports the error, and gives no thread's state.
- A fork contributor's clone, with `origin` their fork: "42" means the fork's pull request 42, and the upstream pull request's URL means upstream. The report gives the URL either way.
- A run that made a fork's pull request worktree with `change`, where the fork's head branch name holds shell syntax such as `$(…)`, removes the worktree and deletes its `fork-pr/<n>` branch with `checkout.py delete-branch <PR>`. It pastes no branch name into a shell command, and nothing in the name runs.
- A worktree from an earlier session holds the pull request's head branch: `checkout.py change` stops and names its path. The agent detaches, removes, and cleans nothing, and reports the path.
- A post-checkout hook fails while `checkout.py` makes a worktree: the script stops and names the worktree, and the branch, that this run created. The agent cleans them up, or reports them as its own.
- The person, or a Git hook, puts a file that Git ignores, such as `.env`, in a worktree this run made: the agent leaves the worktree and the file, and reports its path.
- A run finishes with a pull request's worktree and has pushed its commits: it removes the worktree, then the local branch that `change` created. When the branch has a commit the remote branch lacks, the agent leaves the branch and reports its name.
- A collaborator pushes between the record and the force-push: the push is refused and their commit stays. The agent stops and reports both commits. It does not record again.
- A comment body contains inline code, a fenced shell block, a path with spaces, dollar signs and literal command substitutions. The Markdown body file matches the intended bytes and no command from the body runs. If the file differs from the intended body, the caller corrects it before sending and checks the posted body against the corrected file.
- A run with nobody present, such as a scheduled routine, behaves the same. It finishes the calling skill's step or stops and reports. It never waits for an answer.
