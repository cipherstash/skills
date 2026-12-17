Read the current base of an open pull request. When drafting a new pull request, use the planned base for `--base`. In its repository's clone, find the default branch with using-github's `checkout.py default-branch`. Without a clone, read `gh api repos/<owner>/<repo> --hostname <host> --jq .default_branch`.

For a pull request into the default branch, use `Closes #N` in its description for an issue it should close. For a stack that will retarget to the default branch, keep the closing line and report that the link takes effect once the base changes. A closing line has no effect while the base is a long-lived non-default branch such as `next`.

For a cross-repository issue, check the issue repository's visibility first. Write `Closes owner/repo#N` only when that repository is public. If it is private or its visibility is unknown, omit the closing line and report the reason outside GitHub.
