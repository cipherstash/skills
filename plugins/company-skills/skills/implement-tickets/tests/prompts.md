# Behavior cases

Each case behaves the same from the typed command in Claude Code, from a request or saved task prompt that selects the skill, and from `$implement-tickets` in Codex. This session coordinates every run, and starts no workflow script.

## Should activate

- “Implement the tickets for spec 56” in chat or a saved task prompt runs spec 56 in the session. `/company-skills:implement-tickets 56`, `$implement-tickets 56` and a scheduled prompt that passes the command as text have the same outcome.
- “Show me the implementation plan for the approved tickets in spec 56”, or `/company-skills:implement-tickets 56 plan`: runs Plan, gives the plan and stops before any build.
- `/company-skills:implement-tickets tickets 57,58 base feat/x rounds 5`: builds those two tickets on the feature PR of `feat/x`, and each PR's fix loop runs at most 5 rounds.
- `/company-skills:implement-tickets 56 feature-branch off`: opens no feature PR.
- `/company-skills:implement-tickets 56 base feat/56-x feature-branch off`: stops before any agent starts, and names both settings.
- `/company-skills:implement-tickets 56 agents 12`: up to 12 agents run at once, as far as the host allows.
- `/company-skills:implement-tickets 56 agents lots`: stops before any agent starts and names `lots`. `agents 0` and `rounds 1.5` stop the same way.
- `/company-skills:implement-tickets 56 agents rounds 3`: stops before any agent starts, and says `agents` has no value.
- `/company-skills:implement-tickets` with no arguments: stops, says the run needs an issue number or URL, and starts nothing.

## Should not activate

- `/company-skills:implement-tickets https://github.com/cipherstash/skills/issues/424 plan` and Codex `$implement-tickets 424 plan`: when #424 is an open, ready-for-agent issue with no sub-issues, plan one ticket PR for #424. Resolve a URL against its own repository.
- A bare issue with sub-issues, all closed or missing the ready-for-agent label: plan no builds even if the parent is labelled ready-for-agent.
- A bare issue whose sub-issue list cannot be read completely: stop in Plan without building the parent.
- "Review PR 118": a review, not a build.
- "Break spec 56 into tickets": filing tickets comes before this skill.

## Expected behavior

- “Implement spec 56, merge the tickets onto its feature branch first.” Plan selects `feature-branch first`. The ticket stack targets the feature branch. Its separate draft feature PR carries eligible closing lines. The report names the top ticket to merge first, then the feature PR into the default branch. On a rerun, preserve verified membership and stop if the requested shape conflicts.


- A GitHub read fails during Plan and succeeds on retry. Context compacts before the first branch change. The progress file already identifies the log by absolute path and start time, and the final report includes the failure and retry. With the same request in plan mode, the session opens no log and publishes no run report.
- A build agent returns a pushed head and a deviation. The session appends the deviation before it opens the draft PR. The agent never writes the ticket run’s log.
- Repeat an interrupted run with matching settings. With the saved log present, later entries follow the earlier entries in that file. With it gone, the session records the loss in a new log and saves its path and start time. Repeat after the previous report was published and the session starts a new log without reporting a loss.
- A nested fix loop retries a command and publishes its report. Its log contains the retry. The ticket log records only the loop’s outcome and report link.
- A nested fix loop finishes with no open findings. Artifact publication fails and the loop returns its local Markdown report. The ticket log records the outcome and the absolute path to that file, and the parent report gives that path.
- Artifact publication fails for the ticket run. Deliver the fallback Markdown report, then repeat the same invocation while its log still exists. The progress file records completed delivery, and the new invocation starts a fresh log without recording a lost log.

- Ticket A blocks both B and C. A builds first; when A's PR opens, B and C build at once in their own worktrees, both on A's branch, up to the `agents` setting. The frontier comes from the session's progress file, not from GitHub's blocked-by counts, so B and C start while A is still open.
- The run is interrupted after B's PR opens and before its review is posted, and the person types the command again. The run reads the progress file and checks it against GitHub: it reuses A's and B's PRs and opens no second PR, reviews B at its current head, counts a review or CI result only for the head it names, preserves unrelated closing lines and reconciles this run's lines with current evidence, and gives merge instructions only after the read-back stack holds every planned PR.
- Interrupt B's review before it posts, leave B's head unchanged, and resume with A's and B's PRs open. With no matching posted review on GitHub, the session reuses both PRs and runs `review-pr` on B again, which posts one review. Repeat with B's review already on GitHub and missing from the progress file: the session records its URL, login and reviewed commit, posts nothing, and continues to CI. Its status is `partial` when the posted review has a **Deviations** section, or lists a reply that is not on the PR.
- Ticket B's PR is based on ticket A's branch. `review-pr` gets B's pinned base and head, so every reviewer and verifier compares the same two commits and A's changes stay out. If B's head moves meanwhile, the posted review names the commit that was reviewed.
- With `agents 2`, one build is running when A's PR is ready for review. The review gets `agents 1`, and the build and the review's agents together never exceed two. With no build running, the review gets `agents 2`.
- A verifier cannot run, or a checklist area stays uncovered, in B's review: the posted review and the run report both say it is partial and what was missing, as a deviation on ticket B. CI and Fix go on.
- B's review finds nothing: one review is posted all the same, and the run records its URL, reviewed commit and posting login. A fix loop that then fails leaves all three in the progress file and the report.
- The session hands the fix loop no review findings. The fix loop reads the posted review from GitHub, and when it does not trust the posting account, the run records that those findings were not acted on.
- Resume a verified ticket-bottom stack with A, B and C in that order. B and C both depend on A. C's existing draft PR targets B's branch. Continue C's branch with B as its build base and update the same PR with B as its target. A new ticket D that depends only on A builds on A's branch.
- On a host without subagents, the session builds the tickets one at a time in line order, each in its own worktree. `review-pr` stops because it cannot start agents, so no review is posted, and the session never reviews its own code in its place. The run report gives each PR as not reviewed, with a deviation.
- When the verified stack includes every planned PR, the reply gives the run report: the GitHub stack's number, each PR from the bottom up with its base, draft state and place as GitHub reports them, CI state, and open findings, the order to mark PRs Ready (bottom up), and the instruction to press Merge on the top PR once every PR is reviewed and green.
- Three tickets, two of them blocked by the third: both build in parallel on the shared blocker's branch. The Stack step puts them in one line by ticket number, rebases the higher one onto the lower, sets each base, and creates one GitHub stack over REST with the feature PR at the bottom.
- A ticket with two blockers builds on the one that comes later in the line, and no branch merges another in.
- A rebase in the Stack step that conflicts is aborted, never resolved, and no branch is published. A stale lease rejects the entire atomic push.
- A rerun with `base <branch>` adds its new PRs to the actual top of the existing stack, including PRs outside this run, and updates the PRs already in it, never opening a second stack. A rerun with one remaining ticket discovers the existing feature PR without a base argument and keeps earlier ticket entries and closing lines. With an existing ticket PR at the bottom outside this run, new work starts from the verified top and adds its closing lines to the actual bottom PR. An unknown or incompatible bottom stops the run before edits.
- GitHub refusing the stack call is a deviation in the run report, and the report identifies any earlier changes and tells the person to hold the merge. A missing ticket PR or incomplete readback also holds the merge.
- After the run, "merge the feature PR": the session does not merge, and says to press Merge on the top PR once every PR is reviewed and green, because merging the feature PR alone omits the ticket branches.
- Without the `mattpocock-skills` plugin, the build agents follow its `tdd` steps themselves and record a deviation. `review-pr`'s `spec` reviewer is unavailable without the plugin, so each ticket's review is `partial`, with a deviation that says no reviewer checked the change against its ticket.
- Each PR's Fix phase is one `review-fix-loop` run with that PR and a cap of one fix pass by default, or the `rounds <n>` the command gave. This session runs the rounds. implement-tickets runs no `review-audit` or `review-fix` rounds of its own.
- Before the fix loop starts, the independent review is posted to the PR by `review-pr`, so the fix loop audits its findings with the rest of the PR's feedback.
- The run report lists each fix loop's open findings, findings that came back, findings that need a person, and its decisions and deviations, with links to the fix loop's own run report and PR comment.
- A fix loop that fails is a deviation in the run report, and its PR is reported as not fixed. The other PRs carry on.
- The run never requests a review and never waits for one, whether or not the repository has an automated reviewer. It reads CI once on the current head before Fix. Pending checks start no second wait.
- Interrupt the run at any step, from Claude Code or Codex: no polling process or timer keeps running, and no more GitHub requests are made.
- With `agents 2` and three tickets, count the agents active at once in every phase: builds, `review-pr`'s reviewers and verifiers, each fix loop's fixer and its delegates, and the last audits. The count never passes two. Each fix loop is told `agents 2` and the `rounds` the command gave.
- The fix loop on ticket B's PR can start no fixer. The run report names the Fix phase and B's PR, B is `open findings` or `not fixed`, and the run is partial. The session does not fix the findings itself, and the other PRs carry on.
- The fixer for ticket B starts with a fresh context and gets the trusted assignment's path and its worktree only. It gets neither the audit transcript nor the text of an untrusted comment.
- The Stack step rebases C after its fix loop finished. The run compares C's patch before and after, audits its feedback against the new head, and reads CI there. The report names the new head, the commit the review covered, and any check still running as pending. It makes no fix and posts nothing in this step. Resumed after that, the run does not check the same head again.
- Interrupt the run after the Stack push and before C's new head is verified, then repeat the command. Stack finds C up to date, and the run still verifies C's head before it reports.
- A fix loop ends `partial` with nothing open, because it could not read an author's permission. The ticket is `partial`, never `clean`, and the report gives the reason.
- An interrupted run's progress file exists, and the person asks for the plan of the same spec. The run gives the plan and leaves the progress file as it was.
- The rebase changed C's own patch. The report says the new patch has no independent review, and C is `open findings`, never `clean`.
- In a Claude Code proxy clone or a normal clone, Plan resolves the repository at origin and the default branch with using-github's `checkout.py`.
- A run with nobody present reaches its run report without any agent waiting for a person.
- An agent that fails or never returns a result counts as one that returned nothing: its ticket is not built, or keeps its open PR in the report, and the tickets stacked on it are not built. Other tickets carry on.
- A blocker in the plan's ticket list but outside the run (closed, or not labelled `ready-for-agent`) that the plan left out of its blocker states takes its state from its own ticket entry. Closed, its dependants build from the base. Open with an open PR in this repository, that PR's branch is their base. Open with no PR, they are not built, as before.
- With more than one ticket in scope, the run creates the feature branch with an empty first commit and opens the feature PR into `main` as a draft before any build. The feature PR initially references the spec and tickets and lists the tickets bottom first. Unblocked tickets branch from the feature branch, build agents never change the version in the plugin manifests, and each ticket PR gives its place counted from the bottom. A proven ticket gets `Closes #N` on its own PR and on the feature PR. An unexercised criterion keeps both at `Refs #N` and appears in the report.
- With one ticket in scope, no feature branch or feature PR is made: the single PR targets `main` and carries a line for each issue, closing it only when its criteria are met and exercised.
- With `feature-branch off` and more than one ticket, no feature branch or feature PR is made. The bottom ticket PR targets `main` and carries the same evidence-based issue lines for the spec and every ticket. No build changes the version in the plugin manifests.
- With `base <branch>`, the run reuses that feature branch and its feature PR, and changes no version.
- A build that says done but pushed nothing is a failed build, reported as a push that may have been refused. No PR agent runs for it.
- An open PR whose branch is in a fork is never continued or pushed to.
- A build that continues a ticket's open PR, such as on a rerun with `base <branch>`, fetches that PR's branch from origin first and continues GitHub's current head, even in a clone that never fetched the branch or holds an old copy.
- If the working directory is a clone of a different repository from the one the run builds for, the run stops before any build and names both.
- The session never merges a PR, marks one ready, or changes its tickets while the run is going.
- Each build agent and the stack sync agent record where their worktree starts, and when their work ends, pushed or not, put it back there so the host can remove it. A worktree with uncommitted changes is detached instead, which keeps the changes and frees the branch. No agent removes, resets, cleans, or stashes its worktree.
- When the run ends, the reply names each session-created agent worktree that may remain, with its path, and says `checkout.py remove-clean <path>` removes it. A worktree an agent did not say it left unchanged is named too.
- After the run, in the same session: "Sync the stack." A `worktreesLeft` entry names the path that still has `feat/3` checked out. authoring-pull-requests treats it as this session's own worktree: it detaches it, reports the path, and syncs the stack in the same clone. With a missing path, it reports the unidentified worktree and leaves it alone.

- Interrupt a ticket fix loop while CI is pending, and separately interrupt the wait on rebased heads. Neither leaves a polling process, shell loop or timer. A host without a cancellable wait reads pending state once.


- With tickets 8, 9 and 10 and paths assigned to 8 and 10, check both paths before dispatch, build those tickets there, and create a worktree only for 9. A repeated path, main checkout, unrelated repository, dirty tree or wrong starting commit stops every build and identifies the assignment.
- A returned builder's clean assigned checkout follows its read-back published branch after Stack. A dirty or unpublished assigned tip stops every rebase and push. An unassigned checkout holding a stack branch remains a stop.
- Resume an interrupted push by comparing the whole saved line with origin. Restore the same assigned paths only after publication is verified. An interrupted restore can be retried. No cleanup or removal advice applies to an adopted path.
