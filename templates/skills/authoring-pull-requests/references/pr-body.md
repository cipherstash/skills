# Pull request writes and wording

{% set skill = "authoring-pull-requests" %}
{% include "includes/github-write.md" %}

Use these commands for PR writes and fork lookup:

- Find a same-repository PR with using-github’s `read.py prs --repo <host>/<owner>/<repo> --head <branch>`. For a fork use `gh api --method GET repos/<owner>/<repo>/pulls --hostname <host> -f state=open -f 'head=<fork owner>:<branch>'`
- Open a PR: `gh api --method POST repos/<owner>/<repo>/pulls --hostname <host> -F title=@<run directory>/title.txt -f 'head=<branch>' -f 'base=<base>' -F draft=true -F body=@<run directory>/body.md`
- Edit a PR: `gh api --method PATCH repos/<owner>/<repo>/pulls/<number> --hostname <host> -F title=@<run directory>/title.txt -F body=@<run directory>/body.md`
- Close a PR, only when the request asks: `gh api --method PATCH repos/<owner>/<repo>/pulls/<number> --hostname <host> -f state=closed`
- Comment: `gh api --method POST repos/<owner>/<repo>/issues/<number>/comments --hostname <host> -F body=@<run directory>/body.md`
- Read comments with `read.py comments <PR URL>`.
- Read draft state from `read.py pr <PR URL>` (`pr.isDraft`).

When opening a PR from a fork, use `head=<fork owner>:<branch>`.

To check whether a write landed after a temporary failure, find the open PR again for one you opened or edited, and read the comments for one you posted.

## Title and body

Write for a reviewer who is new to CipherStash and the repository: plain wording, product terms and acronyms explained at first use, effects stated in the user's world and not only the code's. Apply the [GitHub wording](../SKILL.md#github-wording) rules.

Sections, in order:

- **Summary** — what and why, in two or three plain sentences. Lead with the user-visible effect.
- **Changes** — grouped by area, one line each.
- **Verification** — exactly what was run and what it showed. Be honest: state a failing, skipped, or unrun check rather than omitting it. "Ran `cargo test -p stack-core`: 214 passed" beats "should work".
- **Related** — list closing lines or references (`Refs #N`) for the GitHub issues this serves. Use full `owner/repo#N` references across repositories only after confirming the repository is public. Omit Linear references.
- **Review notes** *(optional)* — where to look first, and anything deliberately deferred with the reason.

{% include "includes/github-issue-closure.md" %}

When visibility prevents a closing line, name the issue URL and **Development** in the issue's sidebar, where a person can link the pull request. Give these details in your report outside GitHub. For a long-lived base or a link needed before retargeting, use linking-github-issues after opening the pull request.

The PR title follows the commit-subject convention.
