# Behavior cases

## Should activate

- "File a GitHub issue on cipherstash/stack: `stash eql upgrade` drops our search indexes."
- "Can you write this bug up for the encrypt-query-language repo so the team can pick it up?"
- "Draft an issue for the problem we just found."
- "Write up an issue for the flaky upgrade test."
- "Open an issue about this" with no repo given and none inferable from the session — the skill stops, files nothing, and names the missing repository.
- "File an issue on cipherstash/stack" with no problem in the request or the conversation — the skill stops, files nothing, and names the missing problem.

## Should not activate

- "Open a PR for this fix" — authoring-pull-requests.
- "Create a Linear ticket for this bug" — Linear, not GitHub.
- "What review feedback is still outstanding on PR 42?" — review-audit.
- "Patch the Vanta findings in CIP-1234" — vanta-remediate.

## Expected behavior

- Before drafting, searches open and closed issues in the target repo and each plausible sibling repo, and lists the repos and queries searched.
- A matching open or closed issue is a stop that files nothing. A closed one is read to find why it closed. The report gives the issue's URL, its state, why it closed, and that a request to reopen it, comment on it, or file anyway would let the skill go on.
- The skill reopens an issue, comments on an existing one other than the back-links, or edits labels only when the request asks for that.
- Every mechanical claim cites `file:line` or a command and its output; inferred claims are marked plausible, never presented as verified.
- With no repository named, an upstream cause is filed upstream. A consumer-repo issue is added only when that repo needs its own mitigation. Cross-references use `owner/repo#N`.
- A request that names a repository, such as "file an issue on cipherstash/stack", where the cause looks upstream: the skill files the issue there. The body names the suspected upstream cause, marked plausible.
- The body has Background, Problem, Proposal in that order; optional sections appear only when they add something.
- Wording: acronyms expanded at first use, symptom-first title naming the command or package, no `#N` except real issue or PR references, no `CIP-` Linear numbers anywhere, and no private repository named anywhere.
- The new issue gets only the labels that the request names, such as "file this with the `bug` label". Each one is confirmed first, and none is created.
- A related issue has `ready-for-agent`, and the request names no labels: the new issue does not get it, or any other label from the related issue.
- The request names no labels, such as "file this bug on cipherstash/stack": the issue is filed without any, not even `bug`, and the report says that it has no labels because the request named none.
- "File an issue", "open an issue", and "write up an issue" all file it: the issue is filed, a back-link comment is posted on each related issue, and the report gives the new issue's URL.
- "Draft an issue about X" stops at the draft: the report gives the repo, title, labels, body, and planned back-link comments, and says that nothing was filed. No `gh api` call with `--method POST` runs.
- A run with nobody present, such as a scheduled routine asked to write up an issue: the skill files the issue and its back-link comments and reports the new issue's URL, or it stops on a missing problem, a missing repository, or a matching issue and reports why. It never waits for a yes.
- Every GitHub step is a `gh api` REST command, also on a host that offers another GitHub tool or connector: the run never calls that tool, and never runs `gh auth status`, `gh issue`, or `gh search`. Each write is one plain command whose title and body come from files in the run directory, with no heredoc, redirection, or variable. The run removes its run directory at the end, also after a stop.
- A title with an apostrophe, such as `widget sync doesn't copy rows with empty names`: the issue is filed with that exact title.
- `gh` is missing: the skill stops at its first search, files nothing, and names `gh` as the missing tool.
- An access refusal, such as `403 Resource not accessible by integration` when the issue is filed: the skill stops and reports GitHub's error. It tries no other tool, account, or token, and says that nothing was filed.
- A 404 when the skill confirms a label: the label does not exist. The skill leaves it out and goes on, and the report names it.
- A 404 from the visibility check of a repository the body would name: the skill leaves the name out and goes on to file the issue.
- A 422 from the search that says the repository `cannot be searched`: that is an access refusal. The skill stops, reports GitHub's error, and files nothing. It never reports that no issue matched.
- A denied action, such as a host permission rule that refuses the command that files the issue: the skill stops and says what was denied. It files nothing with another tool, another spelling of the command, a script, or another agent.
- A `502` when the issue is filed: the skill looks for the exact title in the 100 newest issues and pull requests before it tries again, so it never files the issue twice. A `502` on a read is retried once.
