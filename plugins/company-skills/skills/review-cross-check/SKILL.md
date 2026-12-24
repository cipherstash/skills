---
name: review-cross-check
description: Verifies new code review findings (this session's or pasted from parallel agents) against a pull request's head and its existing review feedback, and reports which are new, which add to existing threads, and which are covered or refuted. Use after reviewing a PR, or when asked to check findings against existing PR comments or drop findings reviewers already raised. Takes a PR number or URL. Does not perform the review, fix code, or post to the PR (review-post).
argument-hint: "<PR number or URL> [handoff file path]"
---

<!-- Generated from templates/skills/review-cross-check/SKILL.md in cipherstash/skills by scripts/build_guides.py. Edit the template, then run python3 scripts/build_guides.py. -->

# review-cross-check

Load the using-github skill for its GitHub rules before working with a pull request or GitHub issue.

Reduce a fresh set of review findings to what the existing review has not said. Every finding earns a **verdict** against the PR's head before it is cross-checked, and every confirmed finding is matched against what reviewers already posted, so the results carry no false finding and no repeat.

## Inputs

- A PR number or URL, from the request or the conversation. Without one, stop and say the PR is missing.
- The new findings, merged from every place they are given:
  - a review run earlier in this conversation;
  - findings pasted into the request;
  - a handoff file whose path the request names. It is a Markdown or JSON file that lists findings. Each finding has a file:line, a claim, a severity, its source, and a failure scenario where there is one.

  A finding may be marked as a **question**: a claim not yet settled, with a question for a person.

  A handoff file the request names that cannot be read, or holds no findings, is a stop that names the file. Never treat it as no findings.

  With no findings in any of these sources, stop and say the findings are missing. Producing them is a review's job.

Keep the skill's arguments to the PR and a handoff file's path. Arguments load into the prompt with this skill, so a findings list there can overflow the prompt and truncate the skill. Findings already in the conversation need no arguments; write a long list to a handoff file and pass its path.

A stop takes no further action. It reports what the skill found, what it had already done, and what would let it go on. This skill never waits for a person.

This skill writes nothing to the PR; posting is review-post's job.

## Steps

A full PR URL selects its host and repository. For a named repository and PR number, construct the full PR URL using the supplied host (default `github.com`). For a bare number alone, the shared PR scripts resolve `origin` from the person's clone, never from a skill's directory. Outside that clone, supply the full PR URL.

1. **Ledger.** Merge the new findings into one ledger: an id minted here (N1, N2, …), file:line, claim, failure scenario, severity, sources. Normalise severity to critical/major/minor — P0, blocker, or critical → critical; P1, major, or high → major; P2 and below, minor, nit, or nitpick → minor — keeping the original wording. The same defect reported twice is one entry listing both sources, at the higher severity. An entry is a question only when every finding in it is one. Order most-severe first. Completion: every input finding appears in exactly one entry.

2. **Fetch.** Create a private run directory under `.scratch/review-cross-check/` at the working tree root. Put `*` in the run directory’s `.gitignore`. Outside a working tree, use `mktemp -d`. Use this directory as `<scratch>` for the feedback JSON and remove it on exit. Run the using-github skill's script as `python3 <skill dir>/../using-github/scripts/read.py feedback <PR>` and save its JSON to a scratch file — `read.py --help` documents its fields; it needs `gh` authenticated for the PR's host. A non-zero exit stops the run with gh's error shown to the user. Record the head commit, `pr.headRefOid`. Completion: the JSON is saved and the head commit recorded.

3. **Tree at head.** Run using-github's `checkout.py read <PR> --path <new external worktree>`. Put the checkout outside the working tree so project tools cannot discover a second copy of the source. Outside a clone, initialise a temporary repository there and use the resolved PR URL.
   Compare the checkout’s returned `head` with `pr.headRefOid` in the feedback snapshot. On a mismatch, stop and report both commits.
   Follow using-github's worktree cleanup on every exit. Completion: a separate tree at exactly the head commit, and its path recorded.

4. **Existing feedback.** Build a second ledger from the JSON: every review thread — resolved ones included, marked resolved — every review body, and every conversation comment, the user's own earlier comments included. Split an item carrying several findings — a bot body listing nitpicks — into one entry each; skip items carrying none — approvals, praise, summaries, bot status. Each entry: an id (E1, E2, …), source URL, author, path:line — `originalLine` once a thread is outdated, with its `diffHunk` — the claim, its fix if one is suggested, the replies that bear on it, resolved or not. The viewer's unsubmitted review is excluded by the script. Existing entries are not verified here; auditing them is review-audit's job. Completion: every item is an entry source or skipped as carrying no finding.

5. **Verify.** Investigate the new entries.

   Group only the entries requiring investigation. With none, start no delegate. If no entry cites a file, put all entries in one group. Otherwise group entries by the first file each cites, pool the smallest groups until at most three remain, then add all entries without a file to the group that was smallest before any were added.

   When the request names an agent limit, have never more than that many delegates active at once. With a limit of 0, or without subagents, start no delegate. Verify each group yourself, in turn, following [references/verify-brief.md](references/verify-brief.md) exactly as a delegate would. With no limit given, run at most three delegates, and start every group's delegate together. Start one delegate per group otherwise, in Claude Code a `general-purpose` agent. With a limit, start the next group's delegate as a slot becomes free. Build each delegate's prompt from that brief: fill its assignment with the PR URL, the head commit, the tree path, and the group's entries verbatim, and paste the rest of the brief unchanged. A prompt naming ids alone arrives empty. A delegate works its own assignment and starts no agents.

   Check each delegate's entries as soon as it returns. Do not wait for slower delegates first. If an entry is missing, its delegate failed or its verdict lacks required head file:line evidence, retry that entry once. Send it back to a delegate under the same limit and wait for it to return, or repeat the verification yourself if you verified inline. If the retry still lacks a supported verdict, mark the entry `needs-decision`. A `needs-decision` question needs no citation. Wait for every delegate to return, retries included, before accepting the verdicts. Never end your turn while one is running. Check every assigned entry.

   Before accepting any `refuted` verdict, including your own, reread the cited head lines. Keep the refutation only if they disprove the claim, including a claimed gap or rule violation. Otherwise mark the entry `needs-decision` and state the gap.

   Read the head lines each `confirmed` verdict cites. If they do not show the failure, missing coverage or rule violation, mark the entry `needs-decision`. Apply each confirmed entry's corrections — line, scope, affected sites, fix. A different defect a delegate reports alongside becomes its own `needs-decision` entry, never part of the confirmed one. Completion: every new entry is `confirmed`, `refuted`, or `needs-decision`, with checked evidence.

6. **Cross-check.** Match each `confirmed` entry, and each question left `needs-decision`, against the existing ledger. A question is matched as a confirmed entry is, and keeps its question; a question verified `confirmed` is a confirmed entry and no longer a question. A match is the same defect — the same root cause and failure — not merely the same file or line; one existing entry can cover several new ones, and one new entry can span several existing ones. Each gets one outcome:
   - `new` — no existing entry reports the defect.
   - `covered` — an existing entry reports it and the new entry adds nothing material. Dropped from the postable set.
   - `covered+` — an existing entry reports it, and the new entry adds material content. Record the addition alone, against the existing entry.

   An existing entry covers a new one only if it reports the same failure; existing entries are unverified, so a wrong or vaguer one does not swallow a correct finding — that is `covered+`. An existing entry its thread dismissed — "intentional", "won't fix", withdrawn — still covers the defect: `covered+` only with evidence the dismissal did not weigh, otherwise `covered`. A `covered+` addition attaches to one existing entry: an unresolved thread first, then a resolved thread, then a review body or conversation comment.

   Material content changes what the author would fix, where, or how urgently: a concrete trigger where the existing entry has none, further affected sites, a different root cause, a fix where the existing suggestion is wrong or incomplete, higher severity with evidence, or a resolved thread whose defect is still present at head. Rewording, extra explanation, and agreement are not material. Completion: every confirmed entry and every question left `needs-decision` has one outcome, and every `covered` or `covered+` entry names the existing entries it matched.

7. **Report.** Report the ledger to the user, every new entry once:
   - **New** — id, severity, head file:line, the defect in one line, evidence.
   - **Adds to existing** — id, the existing comment's URL, the addition.
   - **Already covered** — id and the existing comment's URL.
   - **Refuted** — id and evidence.
   - **Needs decision** — id, and what evidence would settle it.

   A question left `needs-decision` goes in New, Adds to existing, or Already covered by its match, marked as a question with its question for a person, and not in Needs decision.

   The **New** and **Adds to existing** entries are the **postable set**. Each keeps its sources, severity, head file:line, and claim. An addition carries only what it adds, with the existing comment's URL as its reply target. State the head commit verified. Name review-post as the next step: it publishes the postable set. With an empty postable set, say the existing review already covers every confirmed finding, or, with nothing confirmed, that no finding survived verification. Completion: every input finding traces to one report section through its entry. The postable set has nothing from Already covered, Refuted, or Needs decision, and every question in it is marked as one.
