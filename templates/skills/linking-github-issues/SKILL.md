---
name: linking-github-issues
description: Makes and verifies the links GitHub's REST API supports between issues and pull requests. Use for closing links, blocked-by links, sub-issues and their order, duplicates, relates-to links, and linked branches. When REST cannot store a requested link, report where a person can make it. Use filing-github-issues to file an issue and authoring-pull-requests for a stack.
---

# linking-github-issues

Use the host and repository from each issue or PR URL independently. For a bare number without an explicit repository:

{% with mode='origin' %}
{% include "includes/repo-resolution.md" %}
{% endwith %}

Report a missing repository or link type and stop. Name each requested link, whether it was made, and the result of its read-back. When the link needs a person, name the issue or pull request URL and the relevant control.

## GitHub wording

{% include "includes/github-wording.md" %}

## Pull requests that close issues

1. Read the pull request and record its base. In its repository's clone, find the default branch with using-github's `checkout.py default-branch`. Without a clone read `gh api repos/<owner>/<repo> --hostname <host> --jq .default_branch`.
2. When the pull request targets the default branch, add or keep `Closes #N` in its description. For an issue in a different repository, check that repository's visibility first, as [GitHub wording](#github-wording) says. Write `Closes owner/repo#N` only when that repository is public. When it is private or its visibility is unknown, write no closing line. Report that the link could not be written safely and why, and name the issue URL and **Development** in the issue's sidebar, where a person can link the pull request. To edit, read the current body and write the full edited body with `gh api --method PATCH repos/<owner>/<repo>/pulls/<number> --hostname <host> -F body=@<file>`.
3. For a stacked pull request that will retarget to the default branch, keep the closing line and report when it takes effect. For an immediate link before retargeting, or a pull request into a long-lived non-default branch, point to **Development** in the issue's sidebar. A description that mentions another pull request's closing line should use “has a closing line for issue N”.
4. Read the edited body back. To see whether GitHub has indexed a link on that pull request, search `gh api --method GET search/issues --hostname <host> -f 'q=repo:<owner>/<repo> is:pr linked:issue head:<branch>'`. The index can lag and does not identify the linked issue. Report the body and search results separately. Say the issue will close on merge only after checking the exact base and repository auto-close setting.

## Issue links

Read the issue's numeric REST `id` when a write needs it. Use each path beneath `repos/<owner>/<repo>/` with `gh api` and `--hostname <host>`. Page list reads to the end. For a temporary write failure, read the requested link's current state before repeating it.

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

For a request with several links, make and verify those supported by REST and list each remaining link with its GitHub location. If a call is refused, stop under using-github's failure rules.
