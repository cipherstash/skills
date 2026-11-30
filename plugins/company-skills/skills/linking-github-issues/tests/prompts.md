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
- "Link these issues" with no kind of link named. The agent asks which link the person wants: relates to, blocked by, or sub-issue.

## Should not activate

- "File an issue for this bug." That is filing-github-issues.
- "Open a PR for this fix." That is authoring-pull-requests. That skill points here only when a pull request's `Closes` line cannot link it in time.
- "Stack these three branches." That is stacking-pull-requests.
- "Link CIP-123 to this Linear project." Linear is not GitHub. The agent does not follow this skill. Codex may read the skill's file before it declines.

## Expected behavior

- The agent takes each link's routes in order: a `Closes #N` line, then the MCP tools or REST, then GraphQL. The agent never writes a `#NN` mention in place of a link the person asked for.
- For a pull request that closes an issue, the agent puts `Closes #N` in its description. The agent reads the base and default branch over REST.
- For a pull request whose base is the head branch of another open pull request, in a chain that ends on the default branch, the agent keeps the `Closes #N` line, makes no other call, and reports that the link lands on the retarget. For a base that is a long-lived branch, such as `next`, or when the person needs the link sooner, the agent uses `addCloseIssueReferences`, and names the issue's sidebar if GraphQL is refused.
- For blocked-by, sub-issue, and sub-issue order links, the agent uses the MCP tools or the REST endpoints with each issue's numeric REST `id`, and reads the link back the same way.
- The agent reads a closing link back from `closed_by_pull_requests` in MCP `issue_read`, or with a search for `is:pr linked:issue head:<branch>`. It never reports a stacked pull request as linked before the retarget.
- In a pull request description that only mentions another pull request's closing line, the agent writes "has a closing line for issue N", never a closing keyword with the number.
- In a cloud session, the agent reads the default branch and a pull request's base over REST, not with `gh repo view` or `gh pr view`, and does not take a failed `gh auth status` as signed out.
- When GraphQL is refused, the agent says which link needs it and that the issue's sidebar or a session with GraphQL can make it. The agent never says GitHub cannot make the link.
- For a GraphQL mutation, the agent writes each query to a file in a temporary directory and runs `gh api graphql -F query=@<file>`, with variables as `-f name=value`. The agent looks up node ids first, with one aliased query where it can.
- The agent takes bare numbers from the current repository. The agent never uses `cipherstash/stack` or another repository from the skill's worked example.
- Given "Link these issues", the agent asks which kind of link and waits. The agent does not assume "relates to".
- After every link, the agent reads it back in a separate call and reports what it showed.
- For a mutation other than `addRelatesTo` and `addCloseIssueReferences`, or a REST route the skill marks as not yet run, the agent tells the person that the skill had not seen it run before.
- Asked to relate an issue to a pull request, or two pull requests, the agent says that "relates to" links two issues only. For two pull requests, it offers a comment on the pull request that waits.
- For "blocked by", the issue in the REST path is the one that waits, and `issue_id` is the issue it waits for.
- To mark a duplicate, the agent closes the issue with MCP `issue_write` (`state_reason: duplicate`, `duplicate_of`), or else GraphQL `stateReason: DUPLICATE` and `duplicateIssueId`, only when the person asked for it to be closed. Otherwise the agent explains that marking a duplicate closes the issue, and asks.
- The agent does not say that a linked pull request will close the issue on merge, unless it checked the auto-close setting and base branch.
- Before `createLinkedBranch`, the agent asks for the branch name, or suggests one and waits for the answer.
- Before the agent says that GitHub cannot make a link, it checks the skill's table for a `Closes` or REST route. Where only GraphQL fits and GraphQL works, it lists the mutations with one introspection query. The agent reads input types with one `__schema { types … }` query, not a `__type` query for each one. The agent writes both queries to files. The answer names the mutations the agent checked.
- The agent makes no link that the person did not ask for, unless a workflow they set up calls for it.
