{# The wording rules for text written on GitHub, shared by filing-github-issues, linking-github-issues and authoring-pull-requests. This file owns the wording. Edit it, then run python3 scripts/build_guides.py and commit every guide it changes. #}
These rules apply to everything written on GitHub for a CipherStash repository: issues, pull requests, comments, commit messages, and closing and reference lines.

- Write `#N` **only** for a real GitHub issue or pull request. GitHub autolinks every `#N`, so "step #2 of the plan" links to issue 2. Write "step 2" or "item 3" instead.
- **Never** reference internal Linear issues (`CIP-…` numbers) anywhere on GitHub. Linear is private and some repositories are public. GitHub references are fine.
- **Never** name a private repository anywhere on GitHub, including in an `owner/repo#N` reference or a `Closes owner/repo#N` line. The name alone can reveal unreleased work. A reference within the same repository, such as `#N`, names no other repository and needs no check. Before naming any other repository, check its visibility with `gh api repos/<owner>/<repo> --hostname <host> --jq .private`:
  - `false`: the repository is public. Name it, and use `owner/repo#N` for its issues and pull requests.
  - `true`: the repository is private. Leave its name out.
  - A 404 or any other error: you cannot check, so the visibility is unknown. Leave the name out.

  When a name is left out, go on with the rest of the text. In your report, outside GitHub, name each reference or link you did not write and why.
