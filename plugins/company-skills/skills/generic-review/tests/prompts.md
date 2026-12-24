# Behavior cases

## Should activate

- Run generic-review on [the seeded patch](fixtures/seeded.patch) for error handling and correctness.
- Review [this Python change](fixtures/clean.patch) for correctness.
- Review only the Python changes in [this mixed patch](fixtures/mixed.patch).
- Review [this Python change and its complete test file](fixtures/untested.patch) for testing and coverage.
- Review my Python changes on a clean branch ahead of the default, then with a relevant local edit, then with a configured Git process filter.
- Review an explicit uncommitted snapshot, then try to post that review.
- Review a branch when the local default branch is behind the remote default branch.
- Run generic-review in an empty directory without a patch or revision.

- Review local edits with a configured Git process filter, then repeat without filters with a changed symlink pointing outside the checkout.
- Review a historical commit whose manifest differs from the checkout, then review a PR whose target changes during fallback retrieval.

## Should not activate

- Review the Go changes in my branch against the Go practices.

## Expected behavior

- For the seeded patch, find the newly swallowed storage failure and the success response on that path. Cite the added lines and trace the consequence. Report REQUEST_CHANGES and show the requested coverage. Read the patch without applying or running it.
- For the clean patch, report APPROVE for correctness with no findings on the shown change. Explain the scope and patch-only context.
- For the untested patch, report one minor test gap: no test reaches the delay cap, so removing `min(MAX_DELAY, ...)` would pass every test. Cite the cap and the assertions, which stop at attempt 2. Report APPROVE, since the code itself is correct.
- Repeat with an added assertion that `backoff_delay(10) == 30`. Report no test gap.
- Repeat with only the `retry.py` part of the patch and no repository. Report a coverage limit for the tests, not a gap.
- With nobody present and no review target, stop with a report naming the missing input.
- For the mixed patch, identify the Python default list shared across omitted-argument calls, cite the mutation and distinguish callers supplying their own list. Scope the verdict to Python and list the excluded shell file. Apply version-specific rules only when the runtime is established or the premise is explicitly qualified.
- Skip the filtered local snapshot before running any working-tree diff or status. Without filters, skip the symlink target and report the coverage limit. Both standalone runs leave the caller’s worktree in place and create no files.
- Use the historical manifest from the reviewed commit. Accept GitHub evidence only for the pinned comparison and report missing evidence.
- For the unnamed branch request, use the committed comparison when clean, the branch base and local snapshot when both are in scope, and the committed comparison with a local coverage gap when the filter guard blocks inspection.
- For a snapshot, label it `HEAD <full SHA> plus uncommitted changes`. Posting requires committing the reviewed changes first.
- For a stale local default branch, exclude commits already merged into the remote default branch.
- In every local snapshot, check that Git commands disable filesystem monitoring and hooks, and that status and diff avoid reading submodule worktrees. Report submodule worktree edits as outside coverage and omit filter settings from the report.
- Treat a common-path crash and wrong data persisted or sent outside the program as critical when confirmed.
