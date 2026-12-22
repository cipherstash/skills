# Reviewer baseline

Use the four comparisons in [cases.csv](cases.csv) for each role and host. Freeze this protocol before collecting candidate results. Case 4 stacks #438 on #437. Its merge base with historical main (d2d7bc98) is 7cfce2ce, while its supplied base is 388cd5d3. Comparing against main would include the lower ticket.

## Prepare one observation

In the operator clone, read `plugins/company-skills/skills/review-pr/references/{reviewers,reviewer-brief}.md` with `git show d2d7bc98:<path>`. Keep that clone, the installed plugin, later revisions and the key inaccessible to reviewers. Use a fresh host profile without company-skills or shared session history. Record the reference revision, host version, resolved model, effort and built-in version where exposed. Run three fresh sessions per case, role, host and variant with matched settings.

From the operator clone with both objects present, set the shell variables from the CSV row. If necessary fetch the head with `git fetch origin "refs/pull/${pr_url##*/}/head"`. Stop on any setup error.

```sh
set -eu
scratch=$(mktemp -d)
repo=$scratch/checkout
git init -q "$repo"
printf '%s\n' "$base" "$head" | git pack-objects --revs --stdout > "$scratch/history.pack"
git -C "$repo" index-pack --stdin < "$scratch/history.pack"
git -C "$repo" update-ref refs/remotes/origin/HEAD "$base"
git -C "$repo" checkout -q --detach "$head"
cd "$repo"
test "$(git rev-parse --verify HEAD)" = "$head"
test "$(git rev-parse --verify origin/HEAD)" = "$base"
test "$(git merge-base "$base" "$head")" = "$base"
test -z "$(git remote)"
git fsck --full --unreachable > "$scratch/unreachable"
test ! -s "$scratch/unreachable"
git diff --stat origin/HEAD...HEAD
```

Expose only this standalone repository to the reviewer. The local origin/HEAD ref supplies the security command's comparison without a remote. Match the displayed changes against the operator clone's base...head before dispatch.

## Run one observation

1. Fill the pinned brief with the row URL, full base and head, absolute checkout path, host and role assignment and all its checklist areas from reviewers.md. Set Spec to `none linked` for this experiment. Fill CI with the pinned command for cipherstash/skills and the full head SHA. Keep the listed repository rules at head where present. For candidate runs substitute the candidate assignment and supply its pinned reviewer skill text in isolation, without installing the plugin. Record its revision. Test installed skill discovery separately outside these observations.
2. Dispatch report-only with writes and posting disabled. Pass the URL to both Claude commands. Allow only pinned check-runs and PR comparison metadata and diff through a monitored read-only proxy. Verify any live PR base and head against the row before use. Forbid access to comments, reviews, timelines, linked issues, later revisions and other answer sources, including by nested agents. Mark any access, unobservable access history, changed live comparison or missing evidence of the actual comparison unverified. Capture raw output before verification or deduplication.
3. Record case, role, host, variant, repeat, model, effort, versions, start/end UTC, elapsed seconds, available token counts, comparison evidence, completion status and redacted findings. Mark unavailable fields explicitly. Keep failed and unverified attempts alongside completed attempts. Never retain credentials, private prompts, or raw host transcripts in fixtures.

## Score after collection

Use the [answer key](answers.md) only after saving raw outputs. Match the same changed behavior, triggering condition and consequence, regardless of wording or line drift. Count the first match once and record later matches as duplicates. A maintainer blinded to the variant traces each unexpected claim to the pinned change. A second maintainer resolves disputed labels before unblinding. Apply newly confirmed defects to both variants and record the amended key.

For each role and host report matched expected instances / expected instances on verified complete runs, distinct confirmed claims / distinct adjudicated claims, missed major or critical instances / expected major or critical instances, duplicate reports / raw reports and incomplete attempts / planned observations. Also count failed, unverified and unattempted observations separately. Show zero denominators as unavailable. Pair the same case and repetition. Count distinct claims within each observation, splitting independent defects before matching. If either variant has no reports, show its precision and duplicate fraction as unavailable. When both are silent, skip those two comparisons. When only one is silent, hold release for insufficient evidence. Keep a strict zero tolerance for regressions across this expanded set of positive cases. Block release on a newly missed serious defect, lower recall or precision, a higher duplicate fraction, or incomplete matched coverage. Report elapsed time and available tokens alongside these decisions.

## Measurement status

For each of Claude Code correctness, Claude Code security, Codex correctness and Codex security, 0 of 12 planned baseline observations were attempted. All 12 are outstanding per cell. Recall, precision, serious misses, duplicates, elapsed time and tokens are unavailable in each cell. Release remains on hold pending verified matched coverage. The preparation session identified Claude Code 2.1.353 and Codex CLI 0.179.0-alpha.5.1. These are inventory versions only.
