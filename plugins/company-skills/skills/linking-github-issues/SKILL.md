---
name: linking-github-issues
description: Makes and checks the links GitHub stores between issues, pull requests, and branches (a pull request that closes an issue, blocked by, sub-issues and their order, relates to, duplicates, and a branch linked to an issue), with a Closes line, then the GitHub MCP tools or the REST API, and GraphQL only when nothing else works, and reads each link back. Use when linking an issue to a pull request, a branch, or another issue; when adding a sub-issue or a relates-to, blocked-by, or duplicate link; when a pull request targets a branch that is not the repository's default branch; when GraphQL is refused; and before telling anyone that GitHub cannot link something. Not for writing an issue (filing-github-issues), opening a pull request (authoring-pull-requests), linking pull requests into a GitHub stack (stacking-pull-requests), or Linear and other issue trackers.
---

# linking-github-issues

Make the links that GitHub stores between issues, pull requests, and branches, and check each one after you make it. Every stored link has an issue at one end. Most of them appear in the issue's **Relationships** or **Development** section.

Agents often tell people that GitHub cannot make a link that it can make. Most often they tried GraphQL, it was refused, and they stopped. Take each link's routes in the order [The links](#the-links) gives: a `Closes #N` line, then the GitHub MCP tools or REST, then GraphQL last. A refused GraphQL call means only that one route is closed.

## Inputs

- **The link**: which kind of link, between which items. When the request does not name the kind, stop. Make no link, say that the kind of link is missing, and list the kinds in [The links](#the-links). Never choose a kind for the person.
- **The items**: each as `owner/repo#N`, a URL, or a number in the current repository. A bare number belongs to the current repository. When no current repository can be found, stop, and say that the repository is missing. Never take a repository from this skill's worked example.
- **Permission**: make a link only when the request asks for it, or when a workflow the person set up calls for it. A link changes a record that other people read.

Needs the `gh` CLI, authenticated for the target repository, or the GitHub MCP server's tools. If neither works, stop and report it.

A stop makes no further change. Its report says what you found and which links you had already made. It also says what the request needs to name so that you can go on. Never wait for an answer. Do the same whether a person is watching or not.

## GraphQL is often refused

In Claude Code cloud sessions and scheduled tasks, the GitHub proxy refuses every GraphQL call, including the ones `gh repo view`, `gh pr view`, `gh issue view`, `gh issue develop`, and `gh auth status` make for you. A failed `gh auth status` there does not mean `gh` is signed out:

```
GitHub GraphQL is not available from Claude Code sessions; use the REST API (gh api repos/{owner}/{repo}/...). (HTTP 403)
```

So use the GitHub MCP server's tools where the table names one, and `gh api repos/<owner>/<repo>/...` for every other read and write that has a REST route. Both work in cloud sessions. Use GraphQL only for a link that has no other route, as the table says. When GraphQL is refused for such a link, say which link needs GraphQL and that this session cannot reach it. Then name what still works: the issue's sidebar on github.com, or a session where GraphQL is allowed. Never say that GitHub cannot make the link.

## A mention is not a link

Writing `#NN` in an issue, a pull request, or a comment is only a mention. GitHub shows it as a cross-reference in the other item's timeline. Nothing else reads it. A mention does not make an issue a sub-issue, mark it blocked, or relate it to another issue.

A closing keyword in a pull request's description is different: `Closes #N`, `Fixes #N`, or `Resolves #N` makes a stored link, as the next section says. GitHub reads the keyword anywhere in the description, also mid-sentence. So when a description only talks about another pull request that closes an issue, write "has a closing line for issue N", not the keyword and the number.

## A pull request that closes an issue

Put `Closes #N` in the pull request's description. Use `owner/repo#N` for an issue in another repository. This is the first route, and usually the only one needed.

GitHub honours the line only while the pull request targets the repository's default branch. Check both:

```sh
gh api repos/<owner>/<repo> --jq .default_branch
gh api repos/<owner>/<repo>/pulls/<number> --jq .base.ref
```

- **The base is the default branch.** The line links the pull request now. Nothing else to do.
- **The base is the head branch of another open pull request**, as in a stack into the default branch. Check with `gh api 'repos/<owner>/<repo>/pulls?head=<owner>:<base>&state=open' --jq length`, which answers 1 or more. The same line links the pull request once it is retargeted to the default branch: when the pull request below merges and its branch is deleted, GitHub retargets this one to that pull request's base. So keep the line, make no other call, and report that the link lands on the retarget. If that pull request's own base is not the default branch either, follow the stack down: the retarget reaches the default branch only if the bottom of the stack targets it. Retarget it yourself only when the person asks: `gh api -X PATCH repos/<owner>/<repo>/pulls/<number> -f base=<default branch>`.
- **The base is a long-lived branch**, such as `next` or `release/2`, that no open pull request comes from, or a stack whose bottom targets one. Nothing retargets the pull request to the default branch, so the line never links it. Use `addCloseIssueReferences`, as [GraphQL, the last resort](#graphql-the-last-resort) shows.
- **The person needs the link before the retarget.** Use `addCloseIssueReferences` too.

If GraphQL is refused in either of the last two cases, report that the person can add the link under **Development** in the issue's sidebar. For a stacked pull request, also report that its `Closes` line will link it on the retarget.

To add the line to an open pull request, read its body with `gh api repos/<owner>/<repo>/pulls/<number> --jq .body`, add the line, and write it back with `gh api -X PATCH repos/<owner>/<repo>/pulls/<number> -F body=@<file>`.

**Read it back** with the MCP tool `issue_read`, method `get`, on the issue. Its `closed_by_pull_requests` lists the pull requests that close it. Without the MCP server, REST has no field for this link, so search instead:

```sh
gh api -X GET search/issues -f q='repo:<owner>/<repo> is:pr linked:issue head:<head branch>' --jq '[.items[].number]'
```

Scope the search to the pull request's head branch: without it, the answer lists every linked pull request in the repository, a page at a time. The pull request is in the answer once GitHub has linked it to an issue. The search does not say which issue, so also check that its description names the one you meant. Search results can lag a minute behind. `closed_by_pull_requests` lists at most 5 pull requests; on an issue with more, use the search.

A stacked pull request's link appears only after the retarget. Until then, report that it will link on the retarget. Never report a link that the read-back does not show. Where GraphQL works, `closingIssuesReferences` on the pull request names the issue.

Whether the issue closes when the pull request merges also depends on the repository's auto-close setting. Do not tell anyone that it will, unless you have checked both the setting and the base.

## The links

Take the routes in order. Every read route in the table was checked on 30 November 2026, except the GraphQL fields. Of the write routes, only these had been run: `Closes #N`, REST blocked-by add, and REST sub-issue add. Every other write route, MCP or REST, follows GitHub's reference or the tool's schema only: when you use one, read the link back, and say that this skill had not seen it run before. `<id>` is an issue's numeric REST id, not its number: get it with `gh api repos/<owner>/<repo>/issues/<number> --jq .id`.

| Link | First route | Read it back | Last resort, GraphQL |
|---|---|---|---|
| Pull request closes issue | `Closes #N` in the description | MCP `issue_read`, method `get` (`closed_by_pull_requests`), or search `is:pr linked:issue head:<branch>` | `addCloseIssueReferences` |
| Blocked by | `POST issues/<waiting>/dependencies/blocked_by -F issue_id=<id of blocker>` | `GET issues/<n>/dependencies/blocked_by`, `.../blocking` | `addBlockedBy` |
| Sub-issue | MCP `sub_issue_write`, method `add`, or `POST issues/<parent>/sub_issues -F sub_issue_id=<id>` | MCP `issue_read`, method `get_sub_issues` or `get_parent`, or `GET issues/<parent>/sub_issues`, `GET issues/<n>/parent` | `addSubIssue` |
| Order of sub-issues | MCP `sub_issue_write`, method `reprioritize`, or `PATCH issues/<parent>/sub_issues/priority -F sub_issue_id=<id> -F after_id=<id>` (or `before_id`) | MCP `issue_read`, method `get_sub_issues`, or `GET issues/<parent>/sub_issues` | `reprioritizeSubIssue` |
| Relates to | none | GraphQL `relatesTo` | `addRelatesTo` |
| Duplicate | MCP `issue_write`, method `update`, with `state: closed`, `state_reason: duplicate`, and `duplicate_of` | MCP `issue_read` or `GET issues/<n>`: `state_reason` only; GraphQL `duplicateOf` for the target | `closeIssue` with `stateReason: DUPLICATE` |
| Branch | none | GraphQL `linkedBranches` | `createLinkedBranch` |

Every REST path starts `repos/<owner>/<repo>/`. Run each with `gh api`, for example `gh api -X POST repos/<owner>/<repo>/issues/52/dependencies/blocked_by -F issue_id=6481572267`. Use `-F`, not `-f`, for ids, so they go as numbers.

To remove a link over REST:

- **Blocked by:** `gh api -X DELETE repos/<owner>/<repo>/issues/<waiting>/dependencies/blocked_by/<id of blocker>`.
- **Sub-issue:** MCP `sub_issue_write`, method `remove`, or `gh api -X DELETE repos/<owner>/<repo>/issues/<parent>/sub_issue -F sub_issue_id=<id>`.

### What each link means

- **Blocked by.** The path's issue is the one that waits. `issue_id` is the issue it waits for.
- **Sub-issue.** An issue has one parent at most. To move an issue that already has a parent, add `-F replace_parent=true`. `after_id` puts a sub-issue straight after that one, and `before_id` straight before it.
- **Relates to.** GraphQL only. One call links both issues: each one's `relatesTo` then lists the other. "Relates to" links two issues only, never a pull request. GitHub refuses a pull request id with "Could not resolve to Issue node with the global id of …".
- **One pull request depends on another.** Nothing links one pull request to another. When asked to link two pull requests, make no link, and say that "relates to" links two issues only. Report that a comment on the pull request that waits can record the dependency. Write that comment only when the request asks for one. For pull requests that each need the code in the one below, use the stacking-pull-requests skill.
- **Duplicate.** No call marks an issue as a duplicate and leaves it open. MCP `issue_write` with `state_reason: duplicate` and `duplicate_of`, or the GraphQL `closeIssue` with `stateReason: DUPLICATE` and `duplicateIssueId`, closes the issue and records the target. Never make it unless the request asks for that issue to be closed. Asked only to mark a duplicate, stop: report that this link closes the issue, so the request must ask for the issue to be closed. The MCP route had not been run: say so when you use it. Without GraphQL, the read-back shows only `state_reason: duplicate`, not the target, so report that the target was not confirmed. Without the MCP server or GraphQL, report that the duplicate link needs the issue's sidebar.
- **Branch.** GraphQL only: `gh issue develop` uses GraphQL too. `createLinkedBranch` creates a new branch on GitHub at once, from the commit `oid`, linked to the issue. The name cannot change once a pull request is open from the branch. Take the name and the starting commit from the request. Without a name, derive one by this rule. Start with the issue number and a hyphen. Add the issue's title in lowercase, with each run of characters other than `a` to `z` and `0` to `9` turned into one hyphen. Cut the name to 60 characters, and drop any hyphen left at either end. For example, issue 30 titled "Fix the login page" gets `30-fix-the-login-page`. Without a starting commit, use the head of the repository's default branch, read from `defaultBranchRef { target { oid } }` on the repository. Before the call, check for a branch with that name with `gh api repos/<owner>/<repo>/branches/<name>`. If it finds one, stop and report it. If the check fails with any error other than HTTP 404, also stop, and report the error text: the name may be taken. The report names the branch and says whether its name came from the request or from the rule. A pull request whose description has `Closes #N` already shows in the issue's **Development** section, so a linked branch is seldom needed.
- **Deleting a linked branch.** `deleteLinkedBranch` takes the link's own id, from `linkedBranches`. Nobody has tested whether it also deletes the branch itself. Before the call, read the link's `id` and `ref { name }` from `linkedBranches` in one query, because the link is gone once the call has run. Call it when the request asks, without pausing. Then check whether the branch still exists, with `gh api repos/<owner>/<repo>/branches/<name>`, using the name you read. The report says that the branch itself may also have been deleted, and what the check showed. If the check fails with any error other than HTTP 404, report the error text, and say that whether the branch still exists is unknown.
- **Checking for a branch.** `gh api` exits with an error both when no branch has the name and when the check itself fails. Only HTTP 404 means that no branch has the name: any error text that ends `(HTTP 404)`, such as `gh: Branch not found (HTTP 404)`, the text GitHub's branches endpoint gives. Any other error, such as HTTP 403 or 5xx, means the check failed and you do not know.
- **Tracked in.** `Issue` has a `trackedInIssues` field, but nothing sets it. Report that this link cannot be made through the API, and that a sub-issue is the nearest link GitHub can make. Make the sub-issue only when the request asks for one.

## GraphQL, the last resort

Use this only for a link whose first route is missing or cannot do what the person asked. If the first call answers "GitHub GraphQL is not available", stop using GraphQL in this session and report as [GraphQL is often refused](#graphql-is-often-refused) says.

These mutations come from GitHub's GraphQL schema, read on 11 October 2026 and checked again on 27 November 2026. `!` marks a required input. Every id is a GraphQL node id, not an issue or pull request number.

| Mutation | Remove | Read it back on `Issue` |
|---|---|---|
| `addCloseIssueReferences(issueId!, pullRequestIds!)` | `removeCloseIssueReferences(issueId!, pullRequestIds!)` | `closedByPullRequestsReferences` |
| `addBlockedBy(issueId!, blockingIssueId!)` | `removeBlockedBy(issueId!, blockingIssueId!)` | `blockedBy`, `blocking` |
| `addSubIssue(issueId!, subIssueId or subIssueUrl, replaceParent)` | `removeSubIssue(issueId!, subIssueId!)` | `subIssues`, `parent` |
| `reprioritizeSubIssue(issueId!, subIssueId!, afterId or beforeId)` | none | `subIssues` |
| `addRelatesTo(issueId!, relatedIssueId!)` | `removeRelatesTo(issueId!, relatedIssueId!)` | `relatesTo` |
| `closeIssue(issueId!, stateReason: DUPLICATE, duplicateIssueId)` | `unmarkIssueAsDuplicate(duplicateId!, canonicalId!)` | `duplicateOf` |
| `createLinkedBranch(issueId!, oid!, name, repositoryId)` | `deleteLinkedBranch(linkedBranchId!)` | `linkedBranches` |

`addRelatesTo` and `addCloseIssueReferences` have been run and checked. The others only the schema describes: when you use one, read the link back, and report that this skill had not seen it run before. `removeCloseIssueReferences` removes only a link made by the mutation or in the sidebar. A link made by a `Closes #N` line stays until somebody edits the pull request's description.

1. **Write the GraphQL to a file.** Use a private run directory under `.scratch/linking-github-issues/` at the working tree root. Put `*` in the run directory’s `.gitignore`. Outside a working tree, use `mktemp -d`. Use its absolute path as `<query-dir>` for every query, including introspection. Remove the run directory on exit. Pass it with `gh api graphql -F query=@<file>`, and each variable as `-f name=value`. Typed on the command line, the braces can make some agent sandboxes refuse the command.
2. **Look up the node ids.** One query can fetch several, with an alias for each:

   ```graphql
   query {
     repository(owner: "OWNER", name: "REPO") {
       i: issue(number: 101) { id }
       p: pullRequest(number: 102) { id }
     }
   }
   ```

   Over REST, `node_id` on the issue or pull request is the same id.
3. **Run the mutation.** For example:

   ```graphql
   mutation($i: ID!, $p: ID!) {
     addCloseIssueReferences(input: { issueId: $i, pullRequestIds: [$p] }) {
       issue { number }
     }
   }
   ```

   ```sh
   gh api graphql -F query=@"<query-dir>/link.graphql" -f i=<issue node id> -f p=<pull request node id>
   ```
4. **Read the link back** in a separate query, from the field in the table's last column. A mutation's answer says only that GitHub accepted the request.

### Worked example

This example records one past fix. Never use its repository or numbers for a new link.

On 27 November 2026, from a session where GraphQL worked, two pull requests in `cipherstash/stack` targeted `next`, but the default branch was `main`. Each had `Closes #N` in its description. `addCloseIssueReferences` linked `cipherstash/stack#1912` to `#1849`, and `#1913` to `#1848`.

## Before you say GitHub cannot make a link

1. Check the table above. If the link has a `Closes`, MCP, or REST route, use it.
2. If only GraphQL fits and GraphQL works here, use the run directory from step 1 of [GraphQL, the last resort](#graphql-the-last-resort). Then list every mutation with GitHub's own description of it:

   ```graphql
   query { __schema { mutationType { fields { name description } } } }
   ```

   ```sh
   gh api graphql -F query=@"<query-dir>/mutations.graphql" --jq '.data.__schema.mutationType.fields[].name'
   ```

   Read the input types in one query, and pick out the ones you need with `--jq`. GitHub refuses a query that uses one introspection field more than twice, so do not ask `__type(name: …)` once for each type:

   ```graphql
   query { __schema { types { name inputFields { name type { kind } } } } }
   ```

   ```sh
   gh api graphql -F query=@"<query-dir>/types.graphql" --jq '.data.__schema.types[] | select(.name == "AddBlockedByInput")'
   ```

3. Say that GitHub cannot make the link only when no route fits. Name the routes you checked. Then name what GitHub can do instead, such as a comment on the item that waits. Do it only when the request asks for it. A refused GraphQL call is not that: report it as [GraphQL is often refused](#graphql-is-often-refused) says.

## Boundaries

- Make a link only when the request asks for it, or when a workflow the person set up calls for it.
- Never close an issue to mark it a duplicate unless the request asks for it to be closed.
- Never remove a link that you did not make unless the request asks for it.
- Never write a `#NN` mention in place of a link the person asked for.

## Report

For each link, give the two items, the route you used (`Closes` line, MCP tool, REST path, or mutation), and what the read-back showed. For a stacked pull request, say that its `Closes` line links it on the retarget. Say which routes had not been run before this skill used them. Name any link you could not make, with GitHub's error text, and what would make it.

For a stop, say what was missing or unexpected, and what the request needs to name. For a linked branch, give its name and where the name came from. For a deleted linked branch, say that the branch itself may also have been deleted, and whether it still exists. If the check failed, say that this is unknown.
