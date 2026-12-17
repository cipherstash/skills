---
name: linking-github-issues
description: "Makes and verifies GitHub issue links through the REST API. Use when asked to manage blocked-by links, sub-issues, or sub-issue order. Use filing-github-issues to file issues and authoring-pull-requests to add closing lines to pull requests."
---

# linking-github-issues

Use the host and repository from each issue URL independently. For a bare number without an explicit repository:

{% with mode='origin' %}
{% include "includes/repo-resolution.md" %}
{% endwith %}

Report a missing repository or link type and stop. For a request with an unsupported link type, report the requested link as unmade and continue with any supported links. Name each requested link, whether it was made, and the result of its read-back.

{% include "includes/github-transport.md" %}

## GitHub wording

{% include "includes/github-wording.md" %}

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
