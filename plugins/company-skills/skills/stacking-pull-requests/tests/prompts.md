# Behavior cases

## Should activate

- “Stack these three branches so they merge together.”
- “Add PR #15 above the current top of this stack.”
- “The bottom pull request merged. Sync the branches.”
- “Swap the second and third pull requests in my stack.”
- “Merge my stack.”

## Should not activate

- “Open one pull request for this change.”
- “Open separate pull requests for these independent fixes.”

## Expected behavior

- The run resolves the Git repository and REST host from origin using `checkout.py origin`. With Claude Code's proxy as origin, Git uses the proxy and REST targets the GitHub repository it identifies.
- For a new line, prepare and push the branches, open the drafts, confirm the bases, create one GitHub stack, and read its members and positions back before calling it a stack.
- For an existing stack, take the actual top as the base of the new pull request, append it, and read the new membership back.
- A worktree holding a stack branch can be detached only when the run owns it and its worker returned. An unrelated worktree, including one holding the branch in a rebase or bisect, stops the rewrite.
- The run writes its lease and REST payloads in a private run directory under `.scratch/stacking-pull-requests/` with its own `.gitignore` containing `*`. It removes those files on exit.
- A request to land tickets on the feature branch first makes it the trunk and keeps its PR outside the stack. Merge the top ticket before the feature PR.
- A concurrent push causes the recorded lease to fail. No branch moves in an atomic push when one lease is refused. Report the expected and actual tips and stop.
- A failed rebase stops before changing any pull request base. A conflict while preparing a reorder stops before unstacking the old line.
- After the bottom merges, preserve GitHub's rebased history and report any unpublished local changes before adopting the remote tips.
- A merge request directs the person to the top pull request. Drafts are made ready in GitHub from the bottom up.
- With nobody present, a refused REST write stops the run and reports the error and any changes already made.
