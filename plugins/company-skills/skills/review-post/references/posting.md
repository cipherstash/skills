# Posting the review

Read this at the Post step, after the draft is shown. `<host>`, `<owner>`, `<repo>`, `<number>`, and the head come from the Resolve step. Add `--hostname <host>` to every `gh api` call when the host is not github.com, at the end of the call, after the endpoint, so a POST still starts `gh api --method POST` and a `permissions.ask` rule matches it. A non-zero exit not covered below stops the run with gh's error shown.

## 1. Re-check the head

Run `gh pr view <url> --json headRefOid` — under SKILL.md's REST fallback, `gh api repos/<owner>/<repo>/pulls/<number> --jq .head.sha`. A head that moved since the Resolve step is a stop — the draft covers an older commit. Post nothing, report the reviewed commit and the new head, and name re-verifying the findings there (review-cross-check) as the next step. The same holds for a summary-only attestation the request asked for: its `Head is now` line no longer holds, so stop the same way. Never switch `commit_id` silently.

## 2. Build the payload

Write every file this skill makes in its run folder, `.scratch/review-post/pr-<number>/`, at the working tree's root, `git rev-parse --show-toplevel`. Outside a git repository, the run folder is under the current directory. The skill reads the pull request by its URL, so it needs no checkout. Run the commands in this file from that root, or that current directory. Before writing anything in `.scratch/`, run this command:

```sh
test ! -L .scratch && test ! -L .scratch/review-post && test ! -L .scratch/review-post/.gitignore && test -z "$(git ls-files -- .scratch/review-post)" && mkdir -p .scratch/review-post/pr-<number> && printf '*\n' > .scratch/review-post/.gitignore
```

When it fails, post nothing and write nothing in `.scratch/`. Stop, and report that `.scratch/review-post/` is not safe to write in. The command writes `*` to `.scratch/review-post/.gitignore` on every run, so no payload is committed or shows as untracked. The skill writes nothing else in `.scratch/`, where a person may keep their own files. Then the skill removes every file an earlier run left in the run folder, except a handoff file the request named. Then no old reply body or payload can pass for this run's. Never write a payload anywhere else in the repository. Build the JSON with a serializer — `jq -n --arg` or `python3 -c 'import json, …'` — never by pasting text into a JSON string by hand; comment bodies hold backticks, quotes, newlines, and fences.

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

`path` is the file's new path. A range sets `start_line` and `start_side` with `start_line` below `line`, both in the same hunk. `event` is always `COMMENT`, whatever the request asks. Never write `APPROVE` or `REQUEST_CHANGES`: an agent's review must not count as an approval or a block in branch protection, so that verdict is left to a person in GitHub. A summary-only attestation has an empty `comments` array; its `commit_id` is still the head, because GitHub anchors every review to a PR commit, so its body is the record of what was reviewed.

## 3. Post one review

Record the posting account first: `gh api user --jq .login`. Then snapshot the ids of every review already on the pull request, from any person or bot. The snapshot lets a retry tell this attempt's review from an earlier one with the same commit and counts, and shows a review that someone else posts at the same time:

```sh
gh api --paginate repos/<owner>/<repo>/pulls/<number>/reviews --jq '.[].id' > .scratch/review-post/pr-<number>/reviews-before.txt
```

Then post:

```sh
gh api --method POST repos/<owner>/<repo>/pulls/<number>/reviews --input .scratch/review-post/pr-<number>/review.json
```

The response's `html_url` is the review URL.

## 4. Handle a rejection

Before any retry — after a rejection, a timeout, or a 5xx — list every review and check whether this attempt already posted, since a timed-out request may have succeeded:

```sh
gh api --paginate repos/<owner>/<repo>/pulls/<number>/reviews --jq '.[] | {id, login: .user.login, html_url, commit_id, body}'
```

Only a review whose `id` is not in `reviews-before.txt` can be this attempt; an older review with the same commit, provenance, and counts is never taken as it. A new review by the posting account at the head commit whose provenance and **Findings** lines match the summary's is the posted review — GitHub may normalise whitespace, so do not compare the body byte for byte: do not post again. Any other new review, from another person or bot or from the posting account, was posted by something else at the same time: stop. Post nothing more, report that review's URL, this attempt's review URL if it posted, and the payload's path, and name re-verifying the findings against the PR's feedback (review-cross-check) as the next step. Otherwise read the 422's message:

- **A line or path not in the diff** — move the comments it names into the summary as bullets; when it names none, move every inline comment whose placement is in doubt (a range, a renamed file, a context line far from a change), and if none is, move them all. Add the moved comments as summary bullets and update the **Findings** counts. These moves lose nothing, so make them and report each one.
- **A pending review of the user's own** — GitHub allows one per PR. Stop: report the pending review and the payload's path, and say that submitting or discarding it in GitHub, then running review-post again, would let the post go on. Never discard it.
- **`commit_id` not part of the PR** — the PR changed under the draft: return to step 1, which stops on the moved head.

Retry once: after moving comments to the summary, or after a timeout or 5xx when the check found no posted review. Immediately before the second POST, repeat step 1 with the prepared payload’s head. If the head moved, stop and report both commits and the payload path. A second failure stops the run with the error shown and the payload's path, so nothing is lost.

## 5. Post the replies

Only after the review has posted, list the reviews again with step 4's command, whether the first POST succeeded or a retry did. When there is any other review whose `id` is not in `reviews-before.txt`, besides the one this run posted, someone else reviewed while this one posted: stop, even with no replies to post. Post no reply, report both reviews' URLs and each reply body's path, and name re-verifying the findings against the PR's feedback (review-cross-check) as the next step.

Otherwise post each reply. A reply attaches to the thread's first comment; the target may be any comment in the thread, so resolve it first:

```sh
gh api repos/<owner>/<repo>/pulls/comments/<id> --jq '.in_reply_to_id // .id'
gh api --method POST repos/<owner>/<repo>/pulls/<number>/comments/<first comment id>/replies -F body=@.scratch/review-post/pr-<number>/reply-<n>.md
```

`<id>` is the number in the target's `#discussion_r<id>`. Each reply is its own call: report each one's URL (`html_url`) or error. A failed reply never re-posts the review; report its error and its body's path, so that reply alone can be posted again.

## 6. Remove the run's files

When the review and every reply posted, the skill removes `.scratch/review-post/pr-<number>/`: the report carries each URL, so nothing in it is needed again. When the run stopped, or a POST failed, the skill keeps the folder, because the report names the payload's path or a reply body's path for a person to post again. A later run on the same pull request removes those files before it writes its own, as step 2 says. The skill never removes a handoff file the request named, which belongs to the skill or person that wrote it, or `.scratch/review-post/.gitignore`.
