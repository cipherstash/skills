---
name: linking-github-issues
description: Makes and verifies the links GitHub's REST API supports between issues and pull requests. Use for closing links, blocked-by links, sub-issues and their order, duplicates, relates-to links, and linked branches. When REST cannot store a requested link, report where a person can make it. Use filing-github-issues to file an issue and authoring-pull-requests for a stack.
---

<!-- Generated from templates/skills/linking-github-issues/SKILL.md in cipherstash/skills by scripts/build_guides.py. Edit the template, then run python3 scripts/build_guides.py. -->

# linking-github-issues

Use the host and repository from each issue or PR URL independently. For a bare number without an explicit repository:

From the target clone, run `python3 "<skill dir>/../using-github/scripts/checkout.py" origin`. Use the returned `host`, `owner` and `name` for that clone.

Report a missing repository or link type and stop. Name each requested link, whether it was made, and the result of its read-back. When the link needs a person, name the issue or pull request URL and the relevant control.

Use authenticated `gh api` over REST with `--hostname <host>` after the endpoint. Run each write as one plain command for the resolved repository. Preserve the documented endpoint spelling, including literal `{owner}/{repo}` where permission rules require it, and pass the resolved hostname literally. On access refusal or a denied action, stop and report it. Retry a temporary read failure once (the shared scripts already do). After a temporary write failure, read back the result before retrying.

## GitHub wording

These rules apply to everything written on GitHub for a CipherStash repository: issues, pull requests, comments, commit messages, and closing and reference lines.

- Write `#N` **only** for a real GitHub issue or pull request. GitHub autolinks every `#N`, so "step #2 of the plan" links to issue 2. Write "step 2" or "item 3" instead.
- **Never** reference internal Linear issues (`CIP-…` numbers) anywhere on GitHub. Linear is private and some repositories are public. GitHub references are fine.
- **Never** name a private repository anywhere on GitHub, including in an `owner/repo#N` reference or a `Closes owner/repo#N` line. The name alone can reveal unreleased work. A reference within the same repository, such as `#N`, names no other repository and needs no check. Before naming any other repository, check its visibility with `gh api repos/<owner>/<repo> --hostname <host> --jq .private`:
  - `false`: the repository is public. Name it, and use `owner/repo#N` for its issues and pull requests.
  - `true`: the repository is private. Leave its name out.
  - A 404 or any other error: you cannot check, so the visibility is unknown. Leave the name out.

  When a name is left out, go on with the rest of the text. In your report, outside GitHub, name each reference or link you did not write and why.

## Pull requests that close issues

Read the current base of an open pull request. When drafting a new pull request, use the planned base for `--base`. In its repository's clone, find the default branch with using-github's `checkout.py default-branch`. Without a clone, read `gh api repos/<owner>/<repo> --hostname <host> --jq .default_branch`.

For a pull request into the default branch, use `Closes #N` in its description for an issue it should close. For a stack that will retarget to the default branch, keep the closing line and report that the link takes effect once the base changes. A closing line has no effect while the base is a long-lived non-default branch such as `next`.

For a cross-repository issue, check the issue repository's visibility first. Write `Closes owner/repo#N` only when that repository is public. If it is private or its visibility is unknown, omit the closing line and report the reason outside GitHub.

1. When a cross-repository closing line cannot be written safely, name the issue URL and **Development** in the issue's sidebar, where a person can link the pull request. Give these details in your report. Also point to **Development** for an immediate link before retargeting or for a long-lived non-default base.
2. To edit, read the current body and write the full edited body with `gh api --method PATCH repos/<owner>/<repo>/pulls/<number> --hostname <host> -F body=@<file>`. A description that mentions another pull request's closing line should use “has a closing line for issue N”.
3. Read the edited body back. To see whether GitHub has indexed a link on that pull request, search `gh api --method GET search/issues --hostname <host> -f 'q=repo:<owner>/<repo> is:pr linked:issue head:<branch>'`. The index can lag and does not identify the linked issue. Report the body and search results separately. For a pull request into the default branch, check the issue repository’s automatic closure setting under **Settings → General → Pull Requests**, or use the setting confirmed by a repository administrator. If enabled, report that the merge will close the issue. If disabled, report that the issue stays open on merge. If the setting is unknown, report that closure is unconfirmed.

## Issue links

Read the issue's numeric REST `id` when a write needs it. Use each path beneath `repos/<owner>/<repo>/` with `gh api` and `--hostname <host>`. Page list reads to the end.

| Link | Write | Read back |
|---|---|---|
| Blocked by | `POST issues/<waiting>/dependencies/blocked_by -F issue_id=<id of blocker>` | `GET issues/<waiting>/dependencies/blocked_by` |
| Remove a blocker | `DELETE issues/<waiting>/dependencies/blocked_by/<id of blocker>` | `GET issues/<waiting>/dependencies/blocked_by` |
| Add a sub-issue | `POST issues/<parent>/sub_issues -F sub_issue_id=<id>` | `GET issues/<parent>/sub_issues` |
| Remove a sub-issue | `DELETE issues/<parent>/sub_issue -F sub_issue_id=<id>` | `GET issues/<parent>/sub_issues` |
| Move a sub-issue | `POST issues/<new parent>/sub_issues -F sub_issue_id=<id> -F replace_parent=true` | `GET issues/<sub-issue>/parent` |
| Change sub-issue order | `PATCH issues/<parent>/sub_issues/priority -F sub_issue_id=<id> -F after_id=<id>` (or `before_id`) | `GET issues/<parent>/sub_issues` |

Write the matching plain REST command. For example, `gh api --method POST repos/<owner>/<repo>/issues/<waiting>/dependencies/blocked_by --hostname <host> -F issue_id=<id of blocker>`. Read the result in a separate call. A blocked-by link goes from the issue waiting to the issue it waits for. A sub-issue has at most one parent. Change an existing parent only when asked.

## Links that need a person

- **Relates to:** point to the issue sidebar's relationships controls.
- **Duplicate:** the target of a duplicate closure needs the duplicate control on the issue's page. Report the intended target and that marking it duplicate closes the issue. Make a standalone closure only when the request authorises one separately from the link.
- **Linked branch:** point to **Development** on the issue page to create, link or unlink the branch. Report which branch operation was requested.
- **Pull request dependency:** two dependent pull requests can form a GitHub stack with authoring-pull-requests. A comment can record a dependency when asked.

For a request with several links, make and verify those supported by REST and list each remaining link with its GitHub location.
