<!-- Generated from templates/skills/authoring-pull-requests/references/pr-body.md in cipherstash/skills by scripts/build_guides.py. Edit the template, then run python3 scripts/build_guides.py. -->

# Pull request writes and wording

Use authenticated `gh api` over REST with `--hostname <host>` after the endpoint. Run each write as one plain command for the resolved repository. Preserve the documented endpoint spelling, including literal `{owner}/{repo}` where permission rules require it, and pass the resolved hostname literally. On access refusal or a denied action, stop and report it. Retry a temporary read failure once (the shared scripts already do). After a temporary write failure, read back the result before retrying.

Write the body to `<run directory>/body.md` and the title to `<run directory>/title.txt` without a trailing newline in the title. Use absolute paths in the commands.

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
- **Related** — list closing lines or references (`Refs #N`) for the GitHub issues this serves. Use full `owner/repo#N` references across repositories only after confirming the repository is public. Omit Linear references.
- **Review notes** *(optional)* — where to look first, and anything deliberately deferred with the reason.

Read the current base of an open pull request. When drafting a new pull request, use the planned base for `--base`. In its repository's clone, find the default branch with using-github's `checkout.py default-branch`. Without a clone, read `gh api repos/<owner>/<repo> --hostname <host> --jq .default_branch`.

For a pull request into the default branch, use `Closes #N` in its description for an issue it should close. For a stack that will retarget to the default branch, keep the closing line and report that the link takes effect once the base changes. For a pull request into a long-lived non-default branch such as `next`, use `Refs #N` and report that the issue remains unlinked.

In a stack built by `implement-tickets` on the default branch, the bottom pull request closes every verified ticket in the stack ([ADR 0032](https://github.com/cipherstash/skills/blob/main/docs/adr/0032-close-tickets-after-verification.md)). The other pull requests keep `Refs #N`, because a closing line works only on a pull request into the default branch. The stack merges together from its top pull request. Merging the bottom pull request alone would close the other tickets early. An older stack can have a feature branch as its trunk. There, the separate feature pull request into the default branch has the closing lines.

On any stack that merges from its top, however it was built, the bottom pull request can close issues whose work is in other pull requests of the stack. Beside those closing lines, its description names the pull request that contains each such issue's work, and says that the stack merges from its top. On a stack that merges one pull request at a time from the bottom, say so in the description and put each closing line on the pull request that contains the work, and a parent spec's on the last one that merges, because GitHub changes each pull request's base to the default branch once the one below it merges.

When describing another pull request's closing line, write “PR #12 has a closing line for issue 140”. Repeating the closing keyword with the issue reference would give this pull request its own closing link.

For a cross-repository issue, check the issue repository's visibility first. Write `Closes owner/repo#N` only when that repository is public. If it is private or its visibility is unknown, omit the issue reference and report outside GitHub which issue remains unlinked and why. Use `Refs owner/repo#N` for a reference to a public issue in another repository.

To change issue references or closing lines on an open pull request, read its current body and preserve the other content. If the intended body already matches, return the read-back without writing. Otherwise, confirm any head, base and original body supplied by the caller still match the latest PR. Stop and report a mismatch. Write the edited body with `gh api --method PATCH repos/<owner>/<repo>/pulls/<number> --hostname <host> -F body=@<file>`, then read it back to verify the change.

The PR title follows the commit-subject convention.
