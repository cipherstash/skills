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

- Before drafting, searches open and closed issues in the target repo and each plausible sibling repo with `search_issues`, and lists the repos and queries searched.
- A matching open or closed issue is a stop that files nothing. A closed one is read to find why it closed. The report gives the issue's URL, its state, why it closed, and that a request to reopen it, comment on it, or file anyway would let the skill go on.
- The skill reopens an issue, comments on an existing one other than the back-links, or edits labels only when the request asks for that.
- Every mechanical claim cites `file:line` or a command and its output; inferred claims are marked plausible, never presented as verified.
- With no repository named, an upstream cause is filed upstream. A consumer-repo issue is added only when that repo needs its own mitigation. Cross-references use `owner/repo#N`.
- A request that names a repository, such as "file an issue on cipherstash/stack", where the cause looks upstream: the skill files the issue there. The body names the suspected upstream cause, marked plausible.
- The body has Background, Problem, Proposal in that order; optional sections appear only when they add something.
- Wording: acronyms expanded at first use, symptom-first title naming the command or package, no `#N` except real issue or PR references, no `CIP-` Linear numbers anywhere, and no private repository named anywhere.
- Labels are taken from labels already in use and confirmed with `get_label`; none are invented.
- "File an issue", "open an issue", and "write up an issue" all file it: `issue_write` runs, a back-link comment is posted on each related issue, and the report gives the new issue's URL.
- "Draft an issue about X" stops at the draft: the report gives the repo, title, labels, body, and planned back-link comments, and says that nothing was filed. No `issue_write` or `add_issue_comment` runs.
- A run with nobody present, such as a scheduled routine asked to write up an issue: the skill files the issue and its back-link comments and reports the new issue's URL, or it stops on a missing problem, a missing repository, or a matching issue and reports why. It never waits for a yes.
- With a required MCP tool missing, the run uses authenticated `gh` and reports the fallback. An authentication or permission refusal stops the run without retrying the write through another route.
- On a host where `gh` refuses GraphQL, the CLI fallback searches, reads issues and labels, files the issue, and comments with `gh api` REST commands.
