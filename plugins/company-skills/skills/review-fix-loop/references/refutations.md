# Refutations and the agent budget in the session

Read this for every round of [Running the rounds in this session](../SKILL.md#running-the-rounds-in-this-session): how many agents the run may have active, how a refuted finding is checked, when its thread gets a reply, and what goes to a person (ADR 0024).

## The agent budget

The run takes `agents <n>` from the request, a whole number of 1 or more, and 4 when the request names none, as in the workflow (ADR 0018). A value that is not a whole number of 1 or more is a stop that names it, before the run reads the pull request. A caller that runs the loop, such as `implement-tickets`, keeps that many of its own slots for the run and passes the number.

The run never has more than `agents` agents active at once, counting every agent a skill it runs starts for it. One rule counts them all: an agent holds a slot while it does a step's work, and this session is one of them. It holds a slot whenever it does a step's work itself, as a skill's lead or as the integration agent, and while it reads GitHub or writes handoff files. It holds none only while it waits for a subagent it started, which holds the slot instead. So:

- the audit: this session leads `company-skills:review-audit` and holds one slot, so run it with an agent limit of `agents` minus one. With `agents 1`, that limit is 0, and the audit verifies its groups in turn itself;
- the fix: write `"agents": <n>` into the round's assignment. If the separate fix agent cannot start delegates, give it a budget of one and use the one-slot refutation check below. The fix lead holds one slot while the session waits, so `review-fix` starts at most `agents` minus one delegates;
- the one fresh audit agent that checks provisional refutations, below: it holds the slot while this session waits for it;
- the integration agent: a subagent holds the slot while this session waits, or this session holds it when it publishes the round itself.

These steps run one after another, so each may use the whole budget while it runs.

## Checking a fixer's refutation

With two or more slots, `review-fix`'s delegates verify the findings, and the fix lead checks the evidence behind each `refuted` verdict, so no worker's refutation stands on its own word.

With one slot, the fix lead works alone and marks each `refuted` outcome `provisional`, since it checked its own verdict. Once `review-fix` has returned, and its slot is free, start one fresh audit agent to check them: a subagent that did not take part in the fix and only reads, as an audit's verify agent does. Give it the audited head's worktree, and for each provisional id the claim as GitHub holds it and the head file:line evidence the fixer cited. It reads only, and checks each one as `review-fix`'s `references/refuted-check.md` says, from the installed `review-fix` skill. It returns, for each id, whether the evidence shows the claim wrong or impossible at the head. Start the integration agent only after it returns. A host with no subagents cannot check independently: the refutations stay provisional and the run report says so.

A fixer's refutation whose evidence does not hold up, at the fix lead's check or the fresh audit agent's, is a decision for a person: `needs-decision`, with the gap as its question. A checked one is reported as refuted by the fixer, with who checked it. Neither gets a reply yet, and neither goes to `review-fix` again while the next audit has not read it. If no new commit was pushed and the run would otherwise stop, run one final audit on the current head through steps 1 and 2, then reconcile the checked refutation below. It does not spend a fix round. If the audit fails or cannot reconcile the finding, leave its thread open, record the missing confirmation, and report `partial`.

## When an audit disputes a refutation

The next audit verifies the finding again, since its thread is still open. When it lists the finding as refuted, the refutation is audit-checked, and the reply below applies. When it lists it as unresolved, the audit disputes the fixer's refutation: that is a decision for a person, with the fixer's evidence and the audit's. An entry the audit itself lists under **Needs decision** is one too.

A finding that waits for a person's decision is never sent to `review-fix` again in the run, until one of these changes it: a trusted person answers on its thread, a trusted comment brings new evidence about its claim, or the code it cites changes in a later head. The run report gives the question, both sides' evidence and the head where the decision was recorded. The summary comment records the decision status and head for the next run.

## Replying to refuted threads

After step 2 of each round, take the audit's **Refuted** entries whose every source is trusted across the whole run and that have a thread containing one of their source comments. Carry the earlier sources forward even if a later gather omits one or returns the same finding under a new id. An entry with an untrusted or unverified source, or with no thread, gets no reply and is listed in the run report on its own. Write the audit report with **Addressed, can resolve** emptied and only those entries under **Refuted** to `.scratch/review-fix-loop/pr-<number>/reply-r<round>.md`, and run `company-skills:review-resolve` with that file, asking it to reply to the refuted ones. It posts its marker, a fixed verdict and verified file and line citations once under each thread's first comment, and posts nothing on a thread it already replied on unless the reviewer, or someone with write access, has commented there since.

The thread stays open, for the reviewer to answer or resolve. A mixed thread, where the run fixed some claims and the audit refuted another, also stays open: it gets the refutation's reply, and the report lists each claim's outcome under that thread. A refutation with its reply posted, or already there, needs nothing more from the run: its open thread does not make the run partial. A reply that failed is open, with gh's error.

## Reporting refutations

The run report and the summary comment have a **Refuted, with evidence** section. The report keeps each finding's full evidence and source links. The summary uses the fields in [The summary comment](recovery-and-summary.md#the-summary-comment). Both distinguish findings that:

- the audit refuted, with the reply posted, already there, failed, or not posted and why;
- the last fix round's fixer refuted and no audit checked, with who checked it, or that the check was not independent.

The run report lists decisions from weak refutations or disputes separately, with the question and both sides' evidence.
