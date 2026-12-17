---
name: linking-github-issues
description: "Makes and verifies GitHub issue links through the REST API. Use when asked to manage blocked-by links, sub-issues, or sub-issue order. Use filing-github-issues to file issues and authoring-pull-requests to add closing lines to pull requests."
---

<!-- Generated from templates/skills/linking-github-issues/SKILL.md in cipherstash/skills by scripts/build_guides.py. Edit the template, then run python3 scripts/build_guides.py. -->

# linking-github-issues

Use the host and repository from each issue URL independently. For a bare number without an explicit repository:

From the target clone, run `python3 "<skill dir>/../using-github/scripts/checkout.py" origin`. Use the returned `host`, `owner` and `name` for that clone.

Report a missing repository or link type and stop. For a request with an unsupported link type, report the requested link as unmade and continue with any supported links. Name each requested link, whether it was made, and the result of its read-back.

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
