# Prepared inputs

Read this for steps 1 and 2 of review-audit when the caller hands over prepared inputs: a feedback snapshot file, a checkout of its head and the merge base. The check makes sure they describe the pull request as it is now, so the audit can skip its own fetch and checkout.

## Check them

1. Read the pull request's current head from GitHub: `gh api repos/<owner>/<repo>/pulls/<number> --hostname <host> --jq .head.sha`. This is one read of the pull request, not a feedback fetch. On a failed read, stop with gh's error.
2. Run `python3 "<skill dir>/scripts/prepared_inputs.py" check <PR> --snapshot <snapshot file> --tree <checkout path> --merge-base <merge base> --pr-head <current head>`. Add `--permissions` when the request asks for each author's permission, so a snapshot fetched without them is refused. The script reads only the files and Git. It accepts the inputs only when the snapshot is for this pull request, the snapshot's `pr.headRefOid`, the checkout's `HEAD` and the current head are the same commit, the checkout is detached with no changed, untracked or ignored files, and the merge base is an ancestor of the head.
3. On a non-zero exit, stop and report both commits the script names, or its other reason. Never fall back to fetching or checking out yourself, since the caller expects this head.
4. On success, record the head commit and the fetch time from its output, as step 1 would. Use the snapshot as step 1's saved JSON, the checkout as step 2's tree and the merge base as step 2's merge base. Fetch each thread's `originalCommit` as step 2 says.

## The caller's checkout

The checkout belongs to the caller. The audit and its delegates only read it, and never remove, reset or clean it, even when the audit stops. When every reader has finished, the audit returns the path to the caller with the report.
