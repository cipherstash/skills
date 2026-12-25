---
name: review-post
description: "Posts a finished code review to a GitHub pull request as one comment review, without waiting for approval: an inline comment per finding, or a reply on an existing thread it adds to, and an attestation summary, posted even with no findings. Never approves or requests changes. Use when asked to post or leave review findings or a review attestation on a PR. Takes a PR number or URL. Does not perform, verify, or cross-check the review (review-cross-check), or resolve threads (review-resolve)."
argument-hint: "<PR number or URL> [handoff file path]"
---

<!-- Generated from templates/skills/review-post/SKILL.md in cipherstash/skills by scripts/build_guides.py. Edit the template, then run python3 scripts/build_guides.py. -->

# review-post

Load the using-github skill for its GitHub rules before working with a pull request or GitHub issue.

Publish a review as an **attestation**: a durable record on the PR that a named commit was examined, by what, and what it found. Every review posts one, findings or not. An attestation states only what is known — never a commit that was not reviewed, a source not stated, or a model not used. Comments are terse: the defect, its trigger, the fix.

Invoking this skill is the request to post. It shows the target and the full draft, then posts, and never waits for approval. It stops at the draft only when the request explicitly asks for a draft, such as "draft the review" or "just show me the comments". Every review is a comment review: approving a pull request, or requesting changes on it, is left to a person in GitHub. A **stop** posts nothing more and reports what the skill found, what it had already posted, and what would let it go on.

## Inputs

- A PR number or URL. Without one, stop and name the missing PR number or URL.
- The findings: this session's review, merged with any pasted, or a **handoff file** whose path the request names. A handoff file holds the findings in any of the shapes this list describes: review-cross-check's report, or a list of findings each with file:line, claim, severity, and source, and the reviewed commit. Keep findings out of the skill's arguments: a long list goes in a file. Each carries file:line or range (none for a design-level finding), claim, severity, and source — the skill or agent and the model that produced it. A source not stated is `unattributed`; never guess one. A finding may carry a **reply target** — an existing comment's URL — when it adds to feedback already on the PR (review-cross-check's Adds to existing); it then carries only the addition. A finding marked as a **question**, its claim `needs-decision — <question for a person>`, asks a person to decide: it has no severity, is never blocking, and states no defect.
- The **reviewed commit**: the commit the findings were checked against. Take review-cross-check's stated head commit verified; for this session's own review, the commit it read, as recorded when it ran — if it was not recorded, run `git rev-parse HEAD` and `git status --porcelain` now only when nothing in the session has committed, edited, or checked out since the review, and accept HEAD only with a clean tree; for pasted findings or a handoff file, the commit they name or the request states. When they name different commits, stop and name both. Otherwise it is `unknown`.
- Optional, from the request or the handoff file, apart from the findings:
  - the **reviewed base**: the full SHA of the base branch tip used in the reviewed comparison. Use the value recorded at review time.
  - the **review's own sources**: each skill or agent that ran the review, with its model. They state the source of a review with no findings.
  - the **skills used**: the skills the review used, in order, including one that ran the review and raised no finding itself, such as a coordinator.
  - the **reviewers**, when supplied: the dimensions the run selected and kept, in selection order.
  - the **spec checked**: each issue the review checked the change against, marked `linked` or `referenced`, or `none` with the reason.
  - the **left out by request**: each reviewer or area the request asked to leave out, by name, such as the reviewers review-pr's `only` left out. The review did not cover them, but that is what was asked, so they are neither findings nor deviations.
  - the **deviations**: each finding the review could not account for, by id, and each step it did not finish or area it did not cover in full, with what is wrong. A deviation is not a finding: it has no severity and makes no claim about the code.
- The posting session's provenance: host (Claude Code, Codex), model ID, effort level when one was set. Any value the session does not reveal is `unknown`.

A handoff file the request names that cannot be read, or holds none of these shapes, is a stop that names the file; never treat it as no findings.

With no review in the session, nothing pasted, no handoff file, and no stated reviewed commit, stop and name what is missing: the findings, or the reviewed commit and source of a review done elsewhere. Never ask whether to run a review. Post a no-findings attestation only with a stated reviewed commit and source.

## Steps

A full PR URL selects its host and repository. For a named repository and PR number, construct the full PR URL using the supplied host (default `github.com`). For a bare number alone, the shared PR scripts resolve `origin` from the person's clone, never from a skill's directory. Outside that clone, supply the full PR URL.

1. **Ledger.** One entry per finding. Normalise severity to critical/major/minor — P0, blocker, or critical → critical; P1, major, or high → major; anything else, or unstated, → minor — keeping the original wording. The same defect reported twice is one entry listing both sources, at the higher severity. An entry is **blocking** when it is critical or a source called it blocking. A question keeps no severity and is never blocking. Order blocking first, then by severity, then questions. A deviation is never a ledger entry. Completion: every input finding is in exactly one entry.

2. **Resolve the PR.** Run `python3 <skill dir>/../using-github/scripts/read.py pr <PR>`. Record the resolved URL, its host, owner, repository and number, and the head commit, `headRefOid`. Use the resolved repository and host for each REST call. A non-zero exit stops the run with the error.
   Compare the resolved `headRefOid` with the reviewed commit. On a mismatch or an unknown reviewed commit, stop unless the request explicitly asks for the summary-only attestation below.
   On that stop, report both commits and name review-cross-check as the next step. For an explicitly requested **summary-only attestation**, post one naming the reviewed commit and the current head, every entry as a summary bullet. With the reviewed commit `unknown`, that attestation reads `Reviewed commit unknown`; with no findings as well, stop and name the reviewed commit as missing. Completion: host, owner, repo, number, and head recorded, and the reviewed commit equals head or the request asked for the summary-only attestation.

3. **Place.** Read the diff with `gh api repos/<owner>/<repo>/pulls/<number> --hostname <host> -H 'Accept: application/vnd.github.diff'`; when it is too large, page `gh api --paginate repos/<owner>/<repo>/pulls/<number>/files --hostname <host>` and read each file's `patch`, a file without one being outside the diff. Each entry is exactly one of:
   - **reply** — its reply target is a review thread comment (`#discussion_r<id>`).
   - **inline** — every line it cites is an added or context line in one hunk on the new side of the diff, under the file's new path; a range is inline as `start_line`..`line`.
   - **summary** — everything else: no file:line, lines outside the diff or spanning hunks, deleted lines, a reply target that is a review body (`#pullrequestreview-<id>`) or conversation comment (`#issuecomment-<id>`), and every entry of a summary-only attestation.

   Completion: every entry is reply, inline, or summary.

4. **Draft.** Each inline comment, each reply and the summary, with its `Spec:` line, questions and deviations, names another repository only when that repository is public. A repository on another host counts as not public: never call that host. Check one on the pull request's host with `gh api repos/<other owner>/<other repo> --hostname <host> --jq .private`. Only `false` means public. For one that is not public, or whose check returns an error, such as a 404, write `another repository` or `an issue in another repository` in its place, and give the name in the final message only.

   Write each inline comment:

   ```markdown
   **blocking · critical** `parse()` returns `None` on an empty header, so `auth()` admits the request. Return `Err(Invalid)` instead.

   <sub>Source: code-review · claude-opus-5-5</sub>
   ```

   Lead with `**blocking · <severity>**` or `**<severity>**`, and a question with `**question**` followed by the question for a person, never stated as a defect. At most three sentences, identifiers in backticks, no hedging, praise, or narration. A ```` ```suggestion ```` block only when the replacement is exact and complete; its content replaces exactly the commented lines, `start_line` through `line`. A reply uses the same format with only the addition — never restating, agreeing with, or crediting the existing comment. Number the replies from 1, and end each one's source line with its number and a link to this review, which posting fills in once the review has a URL. A later run finds a reply that never posted by that ending, so keep its wording:

   ```markdown
   <sub>Source: code-review · claude-opus-5-5 · reply 1 of [review](<review URL>)</sub>
   ```

   Write the summary:

   ```markdown
   ## Review attestation

   Reviewed `<reviewed full sha>` · posted from Claude Code · `claude-opus-5-5` · effort high
   Reviewed base: `<reviewed base full sha>`
   Sources: code-review · claude-opus-5-5; security agent · gpt-5.2-codex
   Skills: `code-review`, `rust-practices`
   Reviewers: correctness, spec, rust
   Spec: #12 (linked)

   **Blocking (1)**
   - `src/auth.rs:42` empty header admits the request

   **Findings (4):** 1 critical, 2 major, 1 minor — 2 inline, 1 below, 1 in reply.

   - `src/lib.rs:7` (outside diff) **minor** `Config` derives `Debug` over `api_key`.

   **Questions (1):** for a person to decide, not findings — 1 inline.

   **In reply (1):** each goes on the comment it adds to, after this review. A reply that is not there did not post.

   1. `src/db.rs:10` **major** on [this comment](https://github.com/o/r/pull/7#discussion_r123)

   **Left out by request (1):** not findings, and not deviations: the request asked to leave these out.

   - `security`

   **Deviations (1):** not findings, and not in the count above.

   - `R3` (code-review) has no outcome.
   ```

   Print the reviewed commit as a full SHA when supplied. Print `Reviewed base: ` followed by the full base SHA in backticks on its own line immediately after the reviewed commit when supplied, including for a clean or summary-only attestation. Omit the base line when the reviewed base is unknown. **Sources** lists every distinct source and model across the ledger and the review's own sources. **Skills** lists the skills used input first, in its order and spelling, then any other skill the ledger's sources used; a later run can look for a name there, so never drop one the input gives. When supplied, print the reviewers as `Reviewers: <comma-separated dimensions>` on its own line after `Skills:`, with plain dimension names in their input order. Print the `Spec:` line next, whenever the input gives the spec checked, also with no findings and in a summary-only attestation. It lists each issue with its mark, such as `Spec: #12 (linked)` or `Spec: #57 (referenced), #58 (referenced)`. For `none`, write `Spec: no spec was checked (<reason>)`. Without that input, leave the line out. The **Findings** line counts every entry but the questions, and how it was placed — inline, below, or in reply. The **Questions** line counts the questions and how each was placed, apart from the findings; omit it when there are none, and lead a question's summary bullet with `**question**`. Omit **Blocking** when there are none. Summary entries follow as bullets in the inline comment's format, led by `path:line`, the file alone, or `general`, and link their reply target when they have one. A summary-only attestation adds `Head is now <head short sha>; findings were not re-checked against it.` **In reply** lists each reply under its number, on one line, with its location, its severity or `question`, and its target's URL, and not its claim, which only the reply makes. The review posts before its replies, so this list is how a reader or a later run knows one is missing. Omit it when there are none. With no findings, the body after the provenance lines is `No findings.`, followed by any **Questions**. **Left out by request** comes next, one bullet for each, led by its name in backticks, also when there are no findings; omit it when there are none. A later run reads these names to tell a narrowed review from a whole one, so keep the name's spelling from the input. **Deviations** comes last, one bullet for each, also when there are no findings; omit it when there are none. Completion: every entry appears once — reply, inline, or summary bullet — and every blocking entry is also listed under **Blocking**, every question is counted under **Questions** and not **Findings**, every reply is listed under **In reply** with the number its source line gives, every item left out by request is listed under **Left out by request**, every deviation is listed under **Deviations**, and every skill in the skills used input is on the **Skills** line.

5. **Show.** Show the target PR's URL, the reviewed commit, and the head above the full draft — summary, inline comments with their `path:line`, and replies with their target URL — in one fenced block whose fence is longer than any fence inside it (````` ```` ````` around suggestion blocks). Then go straight on to Post; do not wait for approval. When the request explicitly asks for a draft, end here and say that nothing was posted. When the request asks to approve or to request changes, say above the draft that the review posts as a comment review and the verdict is left to a person in GitHub. Completion: the draft was shown, and the run ended at the draft or went on to Post.

6. **Post.** Read [references/posting.md](references/posting.md) and follow it: re-check the head, build the payload with a serializer in a scratch directory, post one comment review, handle a rejection, then post the replies. Completion: the URL of the review and of each reply reported, any comment moved to the summary or reply that failed named, and, when the request asked to approve or to request changes, the report says the verdict is left to a person in GitHub.
