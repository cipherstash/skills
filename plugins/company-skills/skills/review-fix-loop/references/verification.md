<!-- Generated from templates/skills/review-fix-loop/references/verification.md in cipherstash/skills by scripts/build_guides.py. Edit the template, then run python3 scripts/build_guides.py. -->

# Verifying fixes and bounding retries

Read this for steps 5 and 7 of [Running the rounds in this session](../SKILL.md#running-the-rounds-in-this-session): what the round cap counts, how the run checks that a fix held, what it does with a fix that did not, and how it publishes when someone else pushed meanwhile (ADR 0024).

## What the round cap counts

The round cap counts `review-fix` runs: each round runs `review-fix` once, and the cap is 1 unless the request names another number. Audits, resolutions, publishing and waits count none. A round whose audit leaves nothing eligible starts no `review-fix` run and uses none of the cap.

The run verifies the last head it pushed even when the cap is spent: after the last push, it audits that head while CI runs, reconciles the audit with CI and any due review, then resolves eligible addressed threads, before it stops. No fix counts as fixed without that audit.

## Accounting for every finding

Every finding the run read ends with one outcome in the run report and the summary comment, whether or not a round pushed:

- a run whose audits leave nothing eligible, with no `review-fix` run and no push, still lists each finding: resolved, open, pre-existing, from an untrusted or unverified author, or needing a person;
- a round whose `review-fix` run lists no files to commit pushes nothing, and its `refuted`, `needs-decision` and `blocked` outcomes still go into the report;
- a `fixed` outcome that was never pushed, or whose push was kept on a local branch, is reported as not fixed, with the branch that holds it.

## A fix that comes back

A finding comes back when a round reported it `fixed`, the fix reached the branch with the [CI outcome](completion.md#reading-ci-on-the-head) `passed` on its commit, and a later audit of a head holding that commit still finds it open.

1. The first time, it gets one more attempt, when the cap leaves a round for it. The next round's assignment carries it under its stable id, with the commit of the fix that did not hold and the audit's evidence that it is still open, so `review-fix` works from what failed rather than from the comment alone.
2. If it comes back again, or the cap leaves no round for the retry, record a pending decision alongside its checked technical verdict. The run sends it to no further `review-fix` run, and the run report names the exact decision needed: the finding's id and source links, each fix commit that did not hold, the audit's evidence at the last head, and the question a person must answer, such as whether the claim is right or which guarantee should give way. The summary comment records the decision status and the attempted fix commits for trusted findings.

Either way, the other findings go on: the round still fixes, publishes and verifies them. A finding left with a pending decision makes the run's result `partial`.

## When someone else pushed meanwhile

The publish command in [Publishing the round](fix-round.md#publishing-the-round) reads the branch tip with `git ls-remote` before it pushes, and pushes nothing when the tip is not the audited head: it returns `branch-moved`. It returns `push-refused` when the tip matched but the push was then refused, for example because the branch moved after that read or the remote rejected it. Either way it keeps the round's commits on `review-fix-loop/pr-<number>-r<round>-<run>` and reports the tip it observed, and the session starts the integration agent. The agent publishes through `authoring-pull-requests`, on the path in its [Adding commits to an existing pull request](../../authoring-pull-requests/SKILL.md#adding-commits-to-an-existing-pull-request) section, which never rewrites the branch. A branch that is absent from the remote returns `branch-missing` instead: the commits stay on the recovery branch and no integration agent starts.

Fetch and verify the replacement tip, then check whether it descends from the audited commit. For a non-descendant or unknown ancestry, discard the prepared publication and audit the replacement head with its current base before integrating anything. Keep the old commits on the recovery branch. A candidate survives only when the replacement audit confirms its finding is still eligible and a check at the replacement tip validates the change. Attribute fixes already present to the replacement tip and never count stale claims as fixes that came back. Any push must be a normal fast-forward from the verified replacement tip with covering checks on the resulting tree. If the replacement cannot be verified, keep the commits unpublished and report partial.

This procedure also covers an ordinary advance. The integration agent reads the tip again and checks each `fixed` finding's change, from the recovery branch, against the new tip, in a new worktree detached at that tip, before anything is pushed again. Check each change:

- **Redundant.** The fix is already on the branch, because the new tip holds one: the finding's regression test passes there without the round's change, or, with no test, the lines its evidence cites no longer show the defect. The round's change for it is left out, and the report says the finding was fixed by the new commits, naming them, not by this run.
- **Materially changed.** The code the finding's evidence cites changed at the new tip in another way, or the round's change no longer applies cleanly there. That change is left out too, and the finding goes back to the audit: the next round's audit judges it again on the new head, and it is not counted as a fix that came back.
- **Unaffected.** The change still applies and the code it fixes is as the audit saw it. It is kept.

The integration agent applies the kept changes in that worktree and hands it to `authoring-pull-requests`, naming the new tip as the head commit, so the local tests for the changed code run again on the combined tree before the push. Once that push is read back, it deletes the recovery branch. It checks against a moved branch once per round: a second refusal keeps the round's commits on the recovery branch, and the combined commits on `review-fix-loop/pr-<number>-r<round>-<run>-retry`, as below.

A round whose branch moved sends its findings back to the audit: the next round's audit starts on the new tip, to settle the findings that went back to the audit and verify the ones the new commits fixed. So when nothing is kept and the round pushes nothing, the run does not stop at step 5.

The loop never force-pushes, rebases or re-signs. If publishing fails, at a refused push, a conflict or a failed check, the round's own commits stay on `review-fix-loop/pr-<number>-r<round>-<run>`, as `authoring-pull-requests` keeps them, and the round's original worktree is not removed until they are. The run report and the summary comment name that branch.
