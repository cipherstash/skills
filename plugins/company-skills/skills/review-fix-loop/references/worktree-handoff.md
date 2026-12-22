# Hand the audit checkout to the fix lead

Record the checkout creation result against the run, round, PR and audited SHA in the loop log outside the candidate. Use only that creation record as proof of ownership. A path supplied in a finding, a previous run's checkout or a checkout the helper reused has no such proof.

Before writing the assignment, wait for every reader to finish. Verify the canonical path is the registered linked worktree in this clone that the creation record names. In it, require detached HEAD, the exact audited commit from git rev-parse HEAD and empty output from `git --no-optional-locks status --porcelain --ignored --untracked-files=all --ignore-submodules=none`. Treat a failed check as a rejected candidate. Leave it untouched and record the reason and path.

Read the current PR head again before dispatch. If it moved, start a new audit at the new head before editing. If the read fails, stop. At the verified audited head, pass the accepted tree to the fix lead. For a rejected or unavailable candidate create a fresh detached worktree outside the person's checkout at that SHA, log its creation and verify it the same way before assignment.

When replacing or discarding an audit checkout, on cancellation, on early stop or on an empty assignment, remove only a recorded owned tree with all readers and workers finished and no unpublished work. Run `python3 "<skill dir>/../using-github/scripts/checkout.py" remove-clean "<owned worktree path>"`. Keep rejected trees untouched. If reader completion or safe removal cannot be established, report the path. On failed publication preserve the commits on the round's recovery branch, retain the tree and its assignment through final cleanup, and report its path, branch and unpublished SHA.
