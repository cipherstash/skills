## Pull request

{% with mode='target', prefix='1. ' %}
{% include "includes/repo-resolution.md" %}
{% endwith %}
   Record the resolved URL, base branch, base commit and head commit from `read.py pr <PR>`.
2. {% if review_language == "rust" %}Apply the [Git filter guard](#git-filter-guard) first. In committed-only mode, use commit objects or the GitHub diff and skip checkout. For a permitted checkout, follow [Safe source reads](#safe-source-reads). {% endif %}In a clone, run `checkout.py merge-base <PR>` and `checkout.py read <PR> --path <scratch worktree>`.
{% with observed='the `head` returned by each command', expected='the recorded PR head commit', mismatch='If either differs, stop before reviewing and report both commits.', prefix='   ' %}
{% include "includes/verify-head.md" %}
{% endwith %}
   Record the default tip for the check suite with `checkout.py default-branch` when the base repository is origin. Otherwise read the base repository's `.default_branch` over REST and fetch that branch there.
3. Without a clone, read the diff with `gh api repos/<owner>/<repo>/pulls/<number> --hostname <host> -H 'Accept: application/vnd.github.diff'` and the touched files from `repos/<owner>/<repo>/contents/<path>?ref=<head>`. Read the PR again after fetching the diff.
{% with observed='the latest `pr.headRefOid`', expected='the recorded PR head commit', mismatch='If it moved, discard the diff and report both commits. Also discard the diff if the PR base commit changed. Report unavailable local checks.', prefix='   ' %}
{% include "includes/verify-head.md" %}
{% endwith %}

## Branch

Use the branch tip as head and `checkout.py merge-base --head <branch>` for the base. Pass `--base <branch>` for a named base. An unresolved base makes the target unidentifiable.
