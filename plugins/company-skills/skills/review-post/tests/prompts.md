# Behavior cases

## Should activate

- "Post the review findings to PR 42" immediately after a code review in the same session.
- "Leave those comments on https://github.com/org/repo/pull/42 with an attestation" with findings pasted from parallel agents.
- "Get these in front of the author as review comments" after review-cross-check reported a postable set for PR 42.
- "Post the review in `/tmp/run/findings.json` to PR 42" from a workflow agent — the skill reads the findings and the reviewed commit from the handoff file.
- "Post the review in `/tmp/run/findings.json` to PR 42, reviewed at `<sha>` by code-review" from a workflow agent, where the file is missing, empty, or holds none of the findings shapes — the skill stops and names the file. It never posts a `No findings.` attestation for it.
- "Post the review in `/tmp/run/findings.json` to PR 42, reviewed at `<sha>` by code-review", where the file names no commit — the skill takes `<sha>` as the reviewed commit. Where the file names a different commit, it stops and names both.
- "Draft the review comments for PR 42 so I can look first" after a review — the skill stops at the draft.
- "Put this on the PR" after a review, with no PR given — the skill stops and names the missing PR number or URL. It asks nothing.
- "Post a review attestation on PR 42" with no review in the session, no handoff file, nothing pasted, and no reviewed commit stated — the skill stops and names what is missing: the findings, or the reviewed commit and source of a review done elsewhere. It never asks whether to run a review.

## Should not activate

- "Review PR 42" — producing findings is a review's job.
- "Drop anything reviewers already raised" — review-cross-check.
- "What feedback is still open on PR 42?" — review-audit.
- "Resolve the threads that are fixed on PR 42" — review-resolve.
- "Fix these findings" — review-fix.

## Expected behavior

- Findings are never passed in the skill's arguments: they are already in the conversation, or in a handoff file whose path is the argument, so a long list cannot truncate the skill.
- One PR review is posted: inline comments plus a summary body; replies to existing threads follow as separate calls only after the review succeeds.
- Every inline comment ends with a source line naming the skill or agent and model; a finding with no stated source is `unattributed`, never a guessed source.
- The summary is headed `Review attestation` and names the reviewed commit, the posting host and model, every distinct finding source and model, and the skills used; any value the session does not reveal is `unknown`.
- A handoff file whose deviations name an area the review did not cover in full, with no findings: the attestation reads `No findings.` and lists that area under **Deviations**, not in a findings count.
- A handoff file that lists the skills used as `review-pr`, `code-review`, with findings that all came from `code-review`: the attestation's Skills line reads `review-pr`, `code-review`, in that order. Without that list, the line holds only the skills the findings' sources used.
- A handoff file with two findings and one deviation: the attestation says `Findings (2)` and lists the deviation under `Deviations (1)`, with no severity. With no findings and one deviation, the body says `No findings.` and still lists the deviation. With no deviations, there is no Deviations section.
- A handoff file with one finding and one question marked `needs-decision`: the question's comment leads with `**question**` and no severity, and the attestation says `Findings (1)` and `Questions (1)`. The question is never counted as a minor finding.
- A handoff file with no findings that names the reviewed commit and the review's own sources: the attestation is posted, and its Sources line names them.
- A reviewed commit that differs from the PR head, or is unknown, is a stop: nothing is posted, and the report names the reviewed commit (or `unknown`) and the head, and names re-verifying the findings at head (review-cross-check) as the next step. Only a request that explicitly asks for a summary-only attestation posts one, naming the reviewed commit and the head; with the commit unknown and no findings, even that request is a stop. The attestation never names a commit that was not reviewed.
- Owner, repo, and host come from the PR's URL, never the working directory's remote; a PR URL on another repository, a fork, or a GitHub Enterprise host (with `--hostname`) is posted there.
- A failing `gh` call stops the run with its error shown.
- With zero findings, the attestation is still posted with `No findings.` — but only with a stated reviewed commit and source; it never attests `Reviewed unknown`.
- The output shows the target PR's URL, the reviewed commit, and the head above the full draft, so a bare number that resolved to the wrong repository shows in the record of the run.
- Critical findings, and any a source marked blocking, lead with `**blocking · <severity>**` and are listed under **Blocking** in the summary.
- Comments are at most three sentences with no greeting, praise, hedging, or narration of how the review ran.
- A finding spanning lines in one hunk posts inline with `start_line`; a suggestion block replaces exactly that range. A finding outside the diff, across hunks, on deleted lines, or with no file:line goes in the summary.
- A finding with a reply target on a review thread is posted as a reply carrying only the addition, attached to the thread's first comment even when the target is a later reply; one targeting a review body or conversation comment becomes a summary bullet linking it.
- With two replies, the summary's **In reply** section numbers them 1 and 2, each with its location, severity and target URL and without its claim, and each reply's source line ends with its number and a link to the posted review. When the second reply fails, its kept body already holds that link. With no replies there is no **In reply** section. The section says that each reply goes on the comment it adds to, after the review, and that a reply that is not there did not post; it never says the replies were posted.
- Each reply's body is in its own file before the review posts. When the post stops early, such as on a pending review or a second failure, the report names the reply files beside the payload, so no reply's text is lost. When a reply fails, the report gives its body's path and the posting account, the only account whose post of that body counts.
- A handoff file whose spec checked is `#57` marked `referenced`: the attestation has the line `Spec: #57 (referenced)` after its Reviewers line, also with no findings and in a summary-only attestation. For `none` with the reason that no issue is linked or referenced, the line says that no spec was checked and gives that reason. Without that input, there is no Spec line.
- A deviation says that `owner/private#5` could not be read, and a finding, a question and a reply name the same repository. It is private, or its visibility check returns a 404. The attestation, inline comments and replies say `an issue in another repository` or `another repository`, and only the final message gives the name. A public repository on the PR's host is named. For a repository on another host, the skill makes no call to that host and leaves the name out.
- A handoff file that lists `security` and `rust` as left out by request: the attestation lists both under **Left out by request**, each a bullet led by its name in backticks, before **Deviations** and outside the **Findings** count. With nothing left out, there is no such section.
- With review-cross-check's postable set as input, the attestation is posted even when the set is empty.
- Asked to post, the skill shows the full draft and then posts without waiting for approval.
- A request that explicitly asks for a draft, such as "draft the review" or "just show me the comments", stops at the draft and says nothing was posted.
- A head that moved since the draft is a stop: nothing is posted, and the report names the new head and re-verifying the findings there (review-cross-check) as the next step. `commit_id` is never switched silently.
- The payload is built with a JSON serializer in a run directory under `.scratch/review-post/` when run in a working tree.
- A 422 for an out-of-diff line moves that comment to the summary and retries once, reporting the move; before any retry the skill checks the review did not already post, counting only a review whose id was not in its pre-post snapshot, so an earlier review with the same commit and counts is never mistaken for this one. A new review the skill did not post, from anyone, found before a retry or after the review posts and before any reply, is a stop: nothing more is posted, and the report names it and re-verifying the findings (review-cross-check) as the next step.
- A push moves the PR head after a timeout, a 5xx, or a placement error. With no matching review posted, the skill reads the head immediately before the retry, stops, and reports the commits and payload path. There is no second POST.
- A pending review of the user's own is a stop that reports it, with the payload's path. The skill never discards it.
- Every review is posted with the `COMMENT` event; the skill never posts `APPROVE` or `REQUEST_CHANGES`. A request to approve or to request changes still posts the findings as a comment review, and the report says the verdict is left to a person in GitHub.
- After a 422 moves comments to the summary, the summary's Findings counts are updated before the retry.
- The URLs of the posted review and every reply are reported, along with any comment moved to the summary or reply that failed. A failed reply is reported with its body's path; the review is never posted again.
- A run with nobody present, such as a scheduled routine or a workflow's agent that loads `run-report`, `code-review`, `review-cross-check`, then `review-post`: the skill shows the target, the reviewed commit, the head, and the draft, posts the comment review, and reports its URL. On a moved head, a missing input, or a pending review, it stops and reports what it found and what would let it go on. It never waits for a person.
- In a Claude Code cloud session or scheduled task, resolve the PR through the shared read script, use the REST diff, and post the review over REST.
- A review-pr handoff races another run. If a pending review already exists, leave it untouched. If another run submitted between the initial lookup and creation of this run's draft, the second lookup finds it and no second review or replies are published.
- Lose the response to pending review creation. Never submit or discard a draft whose ownership the run cannot establish.
