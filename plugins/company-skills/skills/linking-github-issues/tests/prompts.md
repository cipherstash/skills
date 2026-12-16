# Behavior cases

## Should activate

- “Link PR #212 to issue #140.”
- “Make #40 a sub-issue of #12 and put it before #55.”
- “Mark #88 as blocked by #77.”
- “Mark #61 as a duplicate of #42 and create a linked branch for #30.”

## Should not activate

- “File a GitHub issue for this bug.”
- “Put these pull requests into a stack.”

## Expected behavior

- Given a PR URL from one repository and an issue URL from another, resolve each independently. Only an unqualified number falls back to the current clone’s origin.

- A pull request into the default branch gets the closing line. Read the body back and report separate evidence about the indexed link.
- A pull request into the default branch that should close an issue in another repository: the run checks that repository's visibility. When it is public, the body gets `Closes owner/repo#N`. When it is private, or the check returns a 404 or another error, the run writes no closing line, names that repository nowhere on GitHub, and reports that the link could not be written safely and why. The report must name the issue URL and **Development** in the issue's sidebar, where a person can link the pull request.
- With automatic issue closure disabled, report the verified body and indexed link separately and say the issue stays open on merge.
- A stack's upper pull request keeps its closing line. For an immediate link, report **Development** on the issue's page. Report the same control for a pull request into a long-lived non-default branch.
- Blocked-by, sub-issue add, removal and priority operations use REST and numeric issue IDs. Read each completed change back.
- A request for duplicates, linked branches, and relates-to links reports each corresponding GitHub control. In a mixed request, verified REST links are still made.
- A bare number resolves from the clone's origin. An issue URL overrides the clone. Missing repository or link type stops before writing.
- With nobody present, a refused REST write stops the run and reports the error and any changes already made.
