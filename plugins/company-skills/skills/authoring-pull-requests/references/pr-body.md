<!-- Generated from templates/skills/authoring-pull-requests/references/pr-body.md in cipherstash/skills by scripts/build_guides.py. Edit the template, then run python3 scripts/build_guides.py. -->

# Pull request writes and wording

Use authenticated `gh api` over REST. On access refusal or a denied action, stop. Run each GitHub write as one plain command with the literal target repository and host. Write the body to `<run directory>/body.md` and the title to `<run directory>/title.txt` without a trailing newline in the title. Use absolute paths in the commands.

Create a private run directory under `.scratch/authoring-pull-requests/` with `*` in its own `.gitignore`, or use `mktemp -d` outside a working tree. Remove it on every exit.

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
- **Related** — `Closes #N` or `Refs #N` for the GitHub issues this serves; cross-repository refs in full `owner/repo#N` form, only for a public repository. For an issue in a private repository, or one whose visibility is unknown, write no closing line; in your report, outside GitHub, name the issue URL and **Development** in the issue's sidebar, where a person can link the pull request. No Linear refs. `Closes #N` links the pull request to the issue only when its base is the default branch. When the base is another open pull request's branch, in a stack into the default branch, keep the line: it links the pull request once it is retargeted to the default branch. For a long-lived base, such as `next`, or when the link is needed sooner, link it with the linking-github-issues skill after you open the pull request.
- **Review notes** *(optional)* — where to look first, and anything deliberately deferred with the reason.

The PR title follows the commit-subject convention.
