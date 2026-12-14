## Pull request

1. Run `read.py pr <PR>`. Record the URL, base branch and head commit.
2. {% if review_language == "rust" %}Apply the [Git filter guard](#git-filter-guard) first. In committed-only mode, use commit objects or the GitHub diff and skip checkout. For a permitted checkout, follow [Safe source reads](#safe-source-reads). {% endif %}In a clone, run `checkout.py merge-base <PR>` and `checkout.py read <PR> --path <scratch worktree>`. Stop if either head differs from the recorded head. Record the default tip for the check suite with `checkout.py default-branch` when the base repository is origin. Otherwise read the base repository's `.default_branch` over REST and fetch that branch there.
3. Without a clone, read the diff with `gh api repos/<owner>/<repo>/pulls/<number> --hostname <host> -H 'Accept: application/vnd.github.diff'` and the touched files from `repos/<owner>/<repo>/contents/<path>?ref=<head>`. Report unavailable local checks.

## Branch

Use the branch tip as head and `checkout.py merge-base --head <branch>` for the base. Pass `--base <branch>` for a named base. An unresolved base makes the target unidentifiable.
