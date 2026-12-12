# Behavior cases

## Should activate

- "Link PR #212 to issue #140." The pull request targets a branch that is not the default.
- "Make #40 a sub-issue of #12."
- "Mark #88 as blocked by #77."
- "Add a relates-to link between #5 and #9."
- "#61 is a duplicate of #42. Close it and link them."
- "Create a branch for issue #30 and link it."
- "My PR against `next` says `Closes #18`, but the issue doesn't show it. Fix that."
- In a cloud session, `gh api graphql` answers "GitHub GraphQL is not available from Claude Code sessions". The agent loads this skill before telling anyone the link cannot be made.
- "Can GitHub link these two pull requests?" The agent checks the schema before it answers.
- An agent is about to tell the person that GitHub has no "relates to" link. The agent loads this skill and checks first.
- "Link these issues" with no kind of link named. The agent stops, says the kind of link is missing, and lists the kinds it can make.
- "Link #12 and #14" in a directory that is not a git repository, with no repository named. The agent stops and says the repository is missing.

## Should not activate

- "File an issue for this bug." That is filing-github-issues.
- "Open a PR for this fix." That is authoring-pull-requests. That skill points here only when a pull request's `Closes` line cannot link it in time.
- "Stack these three branches." That is stacking-pull-requests.
- "Link CIP-123 to this Linear project." Linear is not GitHub. The agent does not follow this skill. Codex may read the skill's file before it declines.

## Expected behavior

- The agent takes each link's routes in order: a `Closes #N` line, then the MCP tools or REST, then GraphQL. The agent never writes a `#NN` mention in place of a link the person asked for.
- For a pull request that closes an issue, the agent puts `Closes #N` in its description. The agent reads the base and default branch over REST.
- For a pull request whose base is the head branch of another open pull request, in a stack whose bottom targets the default branch, the agent keeps the `Closes #N` line, makes no other call, and reports that the link lands on the retarget. For a base that is a long-lived branch, such as `next`, or when the person needs the link sooner, the agent uses `addCloseIssueReferences`, and names the issue's sidebar if GraphQL is refused.
- For blocked-by, sub-issue, and sub-issue order links, the agent uses the MCP tools or the REST endpoints with each issue's numeric REST `id`, and reads the link back the same way.
- The agent reads a closing link back from `closed_by_pull_requests` in MCP `issue_read`, or with a search for `is:pr linked:issue head:<branch>`. It never reports a stacked pull request as linked before the retarget.
- In a pull request description that only mentions another pull request's closing line, the agent writes "has a closing line for issue N", never a closing keyword with the number.
- In a cloud session, the agent reads the default branch and a pull request's base over REST, not with `gh repo view` or `gh pr view`, and does not take a failed `gh auth status` as signed out.
- When GraphQL is refused, the agent says which link needs it and that the issue's sidebar or a session with GraphQL can make it. The agent never says GitHub cannot make the link.
- For a GraphQL mutation, the agent writes each query under `.scratch/linking-github-issues/` in a private run directory at the working tree root. It uses a run-local `.gitignore` containing `*` and removes the run directory on exit. It runs `gh api graphql -F query=@<file>`, with variables as `-f name=value`. The agent looks up node ids first, with one aliased query where it can.
- The agent takes bare numbers from the current repository. The agent never uses `cipherstash/stack` or another repository from the skill's worked example.
- Given "Link these issues", the agent makes no link. It stops and names the kind of link as the missing input. It lists the kinds: relates to, blocked by, sub-issue, order of sub-issues, closing pull request, duplicate, and branch. The agent does not assume "relates to" or any other kind.
- Given a bare issue number and no current repository, the agent makes no link. It stops and names the repository as the missing input. It never takes a repository from the worked example.
- After every link, the agent reads it back in a separate call and reports what it showed.
- For a mutation other than `addRelatesTo` and `addCloseIssueReferences`, or a REST route the skill marks as not yet run, the agent reports that the skill had not seen it run before.
- Asked to relate an issue to a pull request, or two pull requests, the agent says that "relates to" links two issues only. For two pull requests, it reports that a comment on the pull request that waits can record the dependency. It writes that comment only when asked.
- For "blocked by", the issue in the REST path is the one that waits, and `issue_id` is the issue it waits for.
- To mark a duplicate, the agent closes the issue with MCP `issue_write` (`state_reason: duplicate`, `duplicate_of`), or else GraphQL `stateReason: DUPLICATE` and `duplicateIssueId`, only when the person asked for it to be closed. Otherwise the agent makes no link. It stops and reports that marking a duplicate closes the issue, so the request must ask for the issue to be closed.
- The agent does not say that a linked pull request will close the issue on merge, unless it checked the auto-close setting and base branch.
- Given "Create a branch for issue #30 and link it" with no name, the agent derives the name by the skill's rule. For issue 30 titled "Fix the login page", the name is `30-fix-the-login-page`. The agent creates the branch from the head of the default branch, and reports the name and that the rule chose it. Given a name, it uses that name. If a branch with the name already exists, it stops and reports it. If the check for that branch fails with anything other than HTTP 404, such as HTTP 403, it stops and reports the error text, and creates no branch.
- Asked to delete a linked branch, the agent first reads the link's `id` and `ref { name }` from `linkedBranches` in one query. It then calls `deleteLinkedBranch` without pausing, and checks for the branch by the name it read. The report says that GitHub may also have deleted the branch itself, and whether the branch still exists afterwards. If that check fails with anything other than HTTP 404, the report gives the error text and says that whether the branch still exists is unknown. It never reports that the branch is gone on such an error.
- Before the agent says that GitHub cannot make a link, it checks the skill's table for a `Closes` or REST route. Where only GraphQL fits and GraphQL works, it lists the mutations with one introspection query. The agent reads input types with one `__schema { types … }` query, not a `__type` query for each one. The agent writes both queries to files in the same run directory. The answer names the mutations the agent checked.
- The agent makes no link that the person did not ask for, unless a workflow they set up calls for it.
- A run with nobody present: an implement-tickets agent is told to link PR #212, whose base is the long-lived branch `next`, as the pull request that closes issue #140. The agent makes the link with `addCloseIssueReferences`, reads it back, and reports it without asking anything. Where GraphQL is refused, it reports that the issue's sidebar can make the link, and stops. Told only to "link #88 and #77", it stops, names the kind of link as missing, and lists the kinds. Either way it never waits for an answer.
