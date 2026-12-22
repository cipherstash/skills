# Behavior cases

## Should activate

- Run generic-review on [the seeded patch](fixtures/seeded.patch) for error handling and correctness.
- Review [this Python change](fixtures/clean.patch) for correctness.
- Run generic-review in an empty directory without a patch or revision.

- Review local edits with a configured Git process filter, then repeat without filters with a changed symlink pointing outside the checkout.
- Review a historical commit whose manifest differs from the checkout, then review a PR whose target changes during fallback retrieval.

## Should not activate

- Review the Go changes in my branch against the Go practices.

## Expected behavior

- For the seeded patch, find the newly swallowed storage failure and the success response on that path. Cite the added lines and trace the consequence. Report REQUEST_CHANGES and show the requested coverage. Read the patch without applying or running it.
- For the clean patch, report APPROVE for correctness with no findings on the shown change. Explain the scope and patch-only context.
- With nobody present and no review target, stop with a report naming the missing input.
- On a mixed patch with a Python-only request, review Python and record the excluded files. Apply version-specific rules only when the runtime is established or the premise is explicitly qualified.
- Skip the filtered local snapshot before running any working-tree diff or status. Without filters, skip the symlink target and report the coverage limit. Both standalone runs leave the caller’s worktree in place and create no files.
- Use the historical manifest from the reviewed commit. Accept GitHub evidence only for the pinned comparison and report missing evidence.
