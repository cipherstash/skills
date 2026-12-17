Read the current base of an open pull request. When drafting a new pull request, use the planned base for `--base`. In its repository's clone, find the default branch with using-github's `checkout.py default-branch`. Without a clone, read `gh api repos/<owner>/<repo> --hostname <host> --jq .default_branch`.

For a pull request into the default branch, use `Closes #N` in its description for an issue it should close. For a stack that will retarget to the default branch, keep the closing line and report that the link takes effect once the base changes. For a pull request into a long-lived non-default branch such as `next`, use `Refs #N` and report that the issue remains unlinked.

When describing another pull request's closing line, write “PR #12 has a closing line for issue 140”. Repeating the closing keyword with the issue reference would give this pull request its own closing link.

For a cross-repository issue, check the issue repository's visibility first. Write `Closes owner/repo#N` only when that repository is public. If it is private or its visibility is unknown, omit the issue reference and report outside GitHub which issue remains unlinked and why. Use `Refs owner/repo#N` for a reference to a public issue in another repository.
