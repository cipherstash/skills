The assignment is a JSON object with these fields:

- `pr`, `headBranch`, `remote`, `sha` identify the PR, its head branch, the remote that owns that branch (including a fork), and the full audited commit.
- `ids` lists the eligible stable finding IDs. `findings` gives one entry per ID with `id`, `severity`, `location`, `claim`, `evidence` and `source`. For a comment, use the original trusted comment text and links. For a CI finding, cite the failing check on the audited commit.
- `checks` selects `ci` or `local`. The loop sends `ci` unless it established that no CI applies. With `ci`, `baselineCi` records observed results for `sha`, including pending or missing results. Older assignments without `checks` use `local`.
- `agents`, when supplied, is a positive whole number covering the fix lead and its delegates. Stop and name an invalid budget. The lead may start at most `agents` minus one delegates, up to three.

The result identifies the assigned PR, head branch, remote and audited SHA. Give every assigned id exactly one outcome with its evidence: `fixed`, `refuted`, `needs-decision` or `blocked`. For a decision, state the guarantee or question to settle. For a fix that differs from the suggestion, explain why. Mark a refutation checked only by its author `provisional`. List the changed paths to commit and the check results for this tree. Leave the fixes in the worktree for the publisher.
