# Reviewer baseline

Use the four comparisons in [cases.csv](cases.csv) for each role and host. Freeze this protocol before collecting candidate results. Case 4 is the middle ticket of the three-ticket stack documented in #474. Its supplied base is the preceding ticket.

## Run one observation

1. Install the company-skills plugin from commit d2d7bc98 in a separate host profile. Read that revision's review-pr references/reviewers.md and reviewer-brief.md. Record the plugin revision, host version, resolved model identifier, reasoning effort and built-in reviewer version if exposed. Repeat each cell three times in fresh sessions with the same settings for each variant.
2. For each CSV row, fetch its original head with `git fetch origin "refs/pull/${pr_url##*/}/head"`. Check both fields returned by `gh api "repos/cipherstash/skills/pulls/${pr_url##*/}" --jq '[.base.sha,.head.sha] | @tsv'` against the row. Then run `git worktree add --detach "$scratch/checkout" "$head"` from a clone of cipherstash/skills with both objects available. Verify `git rev-parse HEAD` in that checkout and `git merge-base "$base" "$head"` against the row. Use a fresh scratch directory per observation. Give the reviewer only the assignment, repository, checkout, base, head and PR URL. Keep the expected outcomes and later commits out of its context.
3. From the checkout, dispatch the pinned brief for correctness or security using the reviewer command named for that role and host in reviewers.md. Pass the row’s PR URL to each Claude command. Request report-only output and the comparison actually inspected. Disable posting and workspace edits. For the candidate substitute its corresponding assignment only. Capture output before verification or deduplication. If the command requires a live PR whose comparison has changed or its actual comparison lacks evidence, mark the observation unverified.
4. Record case, role, host, variant, repeat, model, effort, versions, start/end UTC, elapsed seconds, available token counts, comparison evidence, completion status and redacted findings. Mark unavailable fields explicitly. Keep failed and unverified attempts alongside completed attempts. Never retain credentials, private prompts, or raw host transcripts in fixtures.

## Score after collection

Use the [answer key](answers.md) only after saving raw outputs. Match the same changed behavior, triggering condition and consequence, regardless of wording or line drift. Count the first match once and record later matches as duplicates. A maintainer blinded to the variant traces each unexpected claim to the pinned change. A second maintainer resolves disputed labels before unblinding. Apply newly confirmed defects to both variants and record the amended key.

For each role and host report matched expected instances / expected instances on verified complete runs, distinct confirmed claims / distinct adjudicated claims, missed high or critical instances / expected high or critical instances, duplicate reports / raw reports and incomplete attempts / planned observations. Also count failed, unverified and unattempted observations separately. Show zero denominators as unavailable. Pair the same case and repetition. Block release on a newly missed serious defect, lower recall or precision, a higher duplicate fraction, or incomplete matched coverage. Report elapsed time and available tokens alongside these decisions.

## Measurement status

For each of Claude Code correctness, Claude Code security, Codex correctness and Codex security, 0 of 12 planned baseline observations were attempted. All 12 are outstanding per cell. Recall, precision, serious misses, duplicates, elapsed time and tokens are unavailable in each cell. No comparison or release conclusion is available. The preparation session identified Claude Code 2.1.353 and Codex CLI 0.179.0-alpha.5.1. These are inventory versions only.
