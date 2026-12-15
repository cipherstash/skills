---
name: review-audit
description: Audits a pull request's existing review feedback (threads, review bodies, and comments from people and bots) against the PR's head commit, and reports which findings remain unresolved and which can be resolved. It is read-only and changes nothing on the pull request. Use when asked what review feedback is outstanding on a PR, which threads can be resolved, or to audit PR comments against the code. Takes a PR number or URL. Does not resolve threads or reply to them (review-resolve), fix findings (review-fix), run a new review, or cross-check new findings (review-cross-check).
argument-hint: "<PR number or URL> [handoff file path]"
---

<!-- Generated from templates/skills/review-audit/SKILL.md in cipherstash/skills by scripts/build_guides.py. Edit the template, then run python3 scripts/build_guides.py. -->

# review-audit

Load the using-github skill for its GitHub rules before working with a pull request or GitHub issue.

Turn a pull request's accumulated review feedback into an audited list of what is still open. A comment is a claim about the code when it was written; every finding earns a **verdict** against the PR's current head, backed by evidence, before it is called unresolved or resolvable.

## Inputs

A PR number or URL, from the request or the conversation. Without one, stop: say the audit needs a PR number or URL, and do nothing else.

The outcome is the report. This skill only reads: it never resolves a thread, replies, comments, or pushes, whatever the report finds. Resolving the threads it finds addressed is review-resolve's outcome, and fixing the unresolved ones is review-fix's. When the request names a handoff file path, also write the report to that file, for a next step that runs in another agent. If the caller supplies earlier audit records for the same pull request, reuse their finding ids as the Collate step describes.

## Steps

A full PR URL selects its host and repository. For a named repository and PR number, construct the full PR URL using the supplied host (default `github.com`). For a bare number alone, the shared PR scripts resolve `origin` from the person's clone, never from a skill's directory. Outside that clone, supply the full PR URL.

1. **Fetch.** Run the using-github skill's script as `python3 <skill dir>/../using-github/scripts/read.py feedback <PR>` and save its JSON to a scratch file — `read.py --help` documents its fields; it needs `gh` authenticated for the PR's host. When the request asks for each author's permission, as review-fix-loop's does, add `--permissions`: the script then reads each author's permission over REST, retries a temporary failure once, and lists in `unverified` the authors it still could not read. A non-zero exit stops the run with gh's error shown to the user. Record the head commit, `pr.headRefOid`, and the fetch time, `fetchedAt`. Completion: the JSON is saved and the head commit and fetch time recorded.

2. **Tree at head.** Use `checkout.py read <PR> --path <scratch>/pr-<number>` from using-github. From the same clone run `checkout.py merge-base <PR>`.
   Compare the `head` returned by each checkout command with `pr.headRefOid` in the feedback snapshot. On a mismatch, stop and report both commits.
   Fetch each thread's `originalCommit` from the PR's own repository by SHA when needed. When Git cannot fetch it, the saved `diffHunk` is the record of the earlier version. Follow using-github's worktree cleanup rules on every exit. Completion: the detached review tree and merge base match the feedback's head.

3. **Collate.** Build one ledger of findings from the JSON, as the Collate section of [references/collate.md](references/collate.md#collate) says. Completion: every in-scope item is an entry source or tallied, and every finding appears in exactly one entry.

4. **Verify.** Group the entries as the Group section of [references/collate.md](references/collate.md#group) says. Dispatch one delegate per group in one parallel batch — in Claude Code a `general-purpose` agent; without subagents, work the groups in turn under the same rules. When the request names an agent limit, as review-fix-loop's does, have never more than that many delegates active at once, starting the next group's delegate as one returns. A limit of 0 starts no delegate: work the groups in turn, as without subagents. Build each prompt from [references/verify-brief.md](references/verify-brief.md): fill its assignment with the PR URL, the head commit, the merge base, the tree path, and the group's entries verbatim, and paste the rest unchanged. A prompt naming ids alone arrives empty.

   Then check every return as [references/check-verdicts.md](references/check-verdicts.md) says. Completion: every entry has one verdict — `unresolved`, `addressed`, `refuted`, or `needs-decision` — with checked evidence, and every entry not `addressed` has a scope, `change` or `pre-existing`.

5. **Report.** Write the report in the sections, and with the opening, that the Sections part of [references/sections.md](references/sections.md#sections) gives. Completion: every ledger entry appears in exactly one section, and every in-scope item is traceable to an entry or a tally.

6. **Next steps.** End the report with the next steps that the Next steps part of [references/sections.md](references/sections.md#next-steps) names, then stop. Completion: the report is delivered, and nothing on the pull request changed.
