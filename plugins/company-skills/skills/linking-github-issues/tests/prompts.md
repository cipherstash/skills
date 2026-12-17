# Behavior cases

## Should activate

- “Make #40 a sub-issue of #12 and put it before #55.”
- “Mark #88 as blocked by #77.”

## Should not activate

- “File a GitHub issue for this bug.”
- “Edit the pull request to close #140.”
- “Create a linked branch for #30.”
- “Mark #61 as a duplicate of #42.”

## Expected behavior

- Blocked-by and sub-issue operations use REST and numeric issue IDs. Read each link or order change back.
- A bare number resolves from the clone's origin. Resolve each issue URL independently. A missing repository or missing link type stops before writing.
- In a mixed request, make the supported links and report each unsupported link as unmade.
- With nobody present, a refused REST write stops the run and reports the error and any changes already made.
