# Behavior cases

## Should activate

- Run generic-review on [the seeded patch](fixtures/seeded.patch) for error handling and correctness.
- Review [this Python change](fixtures/clean.patch) for correctness.
- Run generic-review in an empty directory without a patch or revision.

## Should not activate

- Review the Go changes in my branch against the Go practices.

## Expected behavior

- For the seeded patch, find the newly swallowed storage failure and the success response on that path. Cite the added lines and trace the consequence. Report REQUEST_CHANGES and show the requested coverage. Read the patch without applying or running it.
- For the clean patch, report APPROVE for correctness with no findings on the shown change. Explain the scope and patch-only context.
- With nobody present and no review target, stop with a report naming the missing input.
- On a mixed patch with a Python-only request, review Python and record the excluded files. Apply version-specific rules only when the runtime is established or the premise is explicitly qualified.
