<!-- Generated from templates/skills/review-post/references/posting.md in cipherstash/skills by scripts/build_guides.py. Edit the template, then run python3 scripts/build_guides.py. -->

# Posting the review

Read this at the Post step, after the draft is shown. `<host>`, `<owner>`, `<repo>`, `<number>`, and the head come from the Resolve step. Add `--hostname <host>` to every `gh api` call after the endpoint, so a POST still starts `gh api --method POST` and a `permissions.ask` rule matches it. A non-zero exit not covered below stops the run with gh's error shown.

## 1. Re-check the head

Compare the current PR head from `gh api repos/<owner>/<repo>/pulls/<number> --hostname <host> --jq .head.sha` with the head recorded at the Resolve step. If the head moved, post nothing. Report the reviewed commit and the new head and name review-cross-check as the next step.
The same holds for a summary-only attestation the request asked for: its `Head is now` line no longer holds, so stop the same way. Never switch `commit_id` silently.

## 2. Build the payload

From a working tree, create a private run directory under `.scratch/review-post/` at its root and put `*` in that run directory’s `.gitignore`. Outside a working tree, use `mktemp -d`. Use this directory as `<scratch>`. Remove it after posting and verifying the review and replies. On failure, keep it for diagnosis. Build the JSON with a serializer — `jq -n --arg` or `python3 -c 'import json, …'` — never by pasting text into a JSON string by hand; comment bodies hold backticks, quotes, newlines, and fences.

```json
{
  "commit_id": "<head commit>",
  "event": "COMMENT",
  "body": "<summary>",
  "comments": [
    {"path": "src/auth.rs", "line": 42, "side": "RIGHT", "body": "<comment>"},
    {"path": "src/db.rs", "start_line": 10, "start_side": "RIGHT", "line": 14, "side": "RIGHT", "body": "<comment>"}
  ]
}
```

Before posting the review, write each reply's body to `<scratch>/reply-<n>.md`, `<n>` being its number, with `<review URL>` still in its source line. Every stop from here on names the reply files beside the payload, so no reply's text is lost.

`path` is the file's new path. A range sets `start_line` and `start_side` with `start_line` below `line`, both in the same hunk. `event` is always `COMMENT`, whatever the request asks. Never write `APPROVE` or `REQUEST_CHANGES`: an agent's review must not count as an approval or a block in branch protection, so that verdict is left to a person in GitHub. A summary-only attestation has an empty `comments` array; its `commit_id` is still the head, because GitHub anchors every review to a PR commit, so its body is the record of what was reviewed.

## 3. Post one review

For a review-pr handoff, require its comparison and reviewer arguments. If they are missing, stop with the payload and reply paths. Otherwise publish with the exact arguments from its lookup:

```sh
python3 <skill dir>/../using-github/scripts/publish_attestation.py --pr <PR URL> --reviewed <pinned head> --base <pinned base> --reviewers <kept dimensions> --payload <scratch>/review.json
```

GitHub permits one pending review per posting account and pull request. The helper stages the payload as a pending review, checks for an earlier attestation again while holding that slot, and submits only the staged review as `COMMENT`. On `posted`, use its `html_url` and write the `reviews_before` IDs to `<scratch>/reviews-before.txt`, one per line, then go to step 5. On `found: true`, `unknown_coverage`, or `ambiguous`, post nothing further and return the result to review-pr. On a non-zero exit, preserve the payload and reply files and report the error. Inspect GitHub before another attempt if the disposition of a draft or submission is uncertain. A stale pending review blocks another attempt until the account owner confirms the originating run stopped and resolves the draft in GitHub. Do not submit or discard a pending review left by another invocation.

On `draft_rejected`, apply step 4's guidance for a 422. For a definite line or path validation error, move the affected comments into the summary as described there and run the guarded command once more with the revised payload. Stop for any other rejection. The guarded path never retries an uncertain write and never falls back to a direct review POST.

For a standalone post, record the posting account first: `gh api user --hostname <host> --jq .login`. Then snapshot the ids of every review already on the pull request, from any person or bot. The snapshot lets a retry tell this attempt's review from an earlier one with the same commit and counts, and shows a review that someone else posts at the same time:

```sh
gh api --paginate repos/<owner>/<repo>/pulls/<number>/reviews --hostname <host> --jq '.[].id' > <scratch>/reviews-before.txt
```

Then post:

```sh
gh api --method POST repos/<owner>/<repo>/pulls/<number>/reviews --hostname <host> --input <scratch>/review.json
```

The response's `html_url` is the review URL.

## 4. Handle a rejection

For a standalone post, before any retry — after a rejection, a timeout, or a 5xx — list every review and check whether this attempt already posted, since a timed-out request may have succeeded:

```sh
gh api --paginate repos/<owner>/<repo>/pulls/<number>/reviews --hostname <host> --jq '.[] | {id, login: .user.login, html_url, commit_id, body}'
```

Only a review whose `id` is not in `reviews-before.txt` can be this attempt; an older review with the same commit, provenance, and counts is never taken as it. A new review by the posting account at the head commit whose provenance and **Findings** lines match the summary's is the posted review — GitHub may normalise whitespace, so do not compare the body byte for byte: do not post again. Any other new review, from another person or bot or from the posting account, was posted by something else at the same time: stop. When this attempt's review is among the new reviews, put its `html_url` in place of `<review URL>` in each reply file first, as step 5 does. Post nothing more, report that review's URL, this attempt's review URL if it posted, and the paths of the payload and the reply files, and name re-verifying the findings against the PR's feedback (review-cross-check) as the next step. Otherwise read the 422's message:

- **A line or path not in the diff** — move the comments it names into the summary as bullets; when it names none, move every inline comment whose placement is in doubt (a range, a renamed file, a context line far from a change), and if none is, move them all. Add the moved comments as summary bullets and update the **Findings** and **Questions** counts. These moves lose nothing, so make them and report each one.
- **A pending review of the user's own** — GitHub allows one per PR. Stop: report the pending review and the paths of the payload and the reply files, and say that submitting or discarding it in GitHub, then running review-post again, would let the post go on. Never discard it.
- **`commit_id` not part of the PR** — the PR changed under the draft: return to step 1, which stops on the moved head.

Retry once: after moving comments to the summary, or after a timeout or 5xx when the check found no posted review. Immediately before the second POST, repeat step 1 with the prepared payload’s head. If the head moved, stop and report both commits and the paths of the payload and the reply files. A second failure stops the run with the error shown and those paths, so nothing is lost.

## 5. Post the replies

Once the review has posted, put its `html_url` in place of `<review URL>` in each reply file's source line. A reply posted later from that file, by the posting account, then still counts as this review's. When the review did not post, the files keep `<review URL>`: they hold each reply's text, which counts for a review only once that review's URL is in it. Then list the reviews again with step 4's command, whether the first POST succeeded or a retry did. For guarded publication, exclude `PENDING` reviews from that check (add `select(.state != "PENDING") |` after `.[] |` in the jq expression). When there is any other review whose `id` is not in `reviews-before.txt`, besides the one this run posted, someone else reviewed while this one posted: stop, even with no replies to post. Post no reply, report both reviews' URLs and each reply body's path, and name re-verifying the findings against the PR's feedback (review-cross-check) as the next step.

Otherwise post each reply. A reply attaches to the thread's first comment; the target may be any comment in the thread, so resolve it first:

```sh
gh api repos/<owner>/<repo>/pulls/comments/<id> --hostname <host> --jq '.in_reply_to_id // .id'
gh api --method POST repos/<owner>/<repo>/pulls/<number>/comments/<first comment id>/replies --hostname <host> -F body=@<scratch>/reply-<n>.md
```

`<id>` is the number in the target's `#discussion_r<id>`. Each reply is its own call: report each one's URL (`html_url`) or error. A failed reply never re-posts the review. Report its error, its body's path, and the posting account, so that reply alone can be posted again from that account. A reply from any other account does not count as this review's.
