# Behavior cases

Claude Code and Codex can select this skill for a request to implement approved tickets. The command examples with workflow arguments assume Claude Code dispatched the command and the Workflow tool is available. Other requests use the in-session path.

## Should activate

- “Implement the tickets for spec 56” in chat or a saved task prompt selects the skill and runs spec 56 in the session. A scheduled prompt that passes `/company-skills:implement-tickets 56` as text has the same outcome.
- “Show me the implementation plan for the approved tickets in spec 56” runs Plan and stops before any build.

- “Implement ticket 57 in the worktree at `/work/57`” runs ticket 57 in the session and builds in that worktree.
- `/company-skills:implement-tickets 56`: starts the workflow with `{spec: 56, fixLoop: "<staging directory>/review-fix-loop.js"}`, the absolute path of the staged fix loop. Every case below passes `fixLoop` the same way.
- `/company-skills:implement-tickets 56 plan`: starts it with `{spec: 56, planOnly: true}` and returns the plan without building.
- `/company-skills:implement-tickets tickets 57,58 base feat/x rounds 5`: starts it with `{tickets: [57, 58], base: "feat/x", maxFixRounds: 5}`, and each PR's fix loop runs at most 5 rounds.
- `/company-skills:implement-tickets 56 feature-branch off`: starts it with `{spec: 56, featureBranch: false}`.
- `/company-skills:implement-tickets 56 base feat/56-x feature-branch off`: starts it with `{spec: 56, base: "feat/56-x", featureBranch: false}`, and the script stops before any agent starts with an error naming both.
- `/company-skills:implement-tickets 56 agents 12`: starts it with `{spec: 56, agents: 12}`, so up to 12 agents run at once, within the runtime's own cap.
- `/company-skills:implement-tickets 56 agents 2`: starts it with `{spec: 56, agents: 2}`. A ticket build and a nested fix loop together never have more than two agents active: each fix loop waits for a free slot, holds as many free slots as it can, up to two, for its whole run, and gets that number as its own `agents`.
- `/company-skills:implement-tickets 56 agents lots`: starts it with `{spec: 56, agents: "lots"}`, and the script stops before any agent starts with an error naming `"lots"`.
- `/company-skills:implement-tickets 56 agents rounds 3`: starts it with `{spec: 56, agents: "", maxFixRounds: 3}`, and the script stops before any agent starts with an error naming `""`.
- `/company-skills:implement-tickets` with no arguments: stops, says the run needs an issue number or URL, and starts nothing.

## Should not activate

- `/company-skills:implement-tickets https://github.com/cipherstash/skills/issues/424 plan` and Codex `$implement-tickets 424 plan`: when #424 is an open, ready-for-agent issue with no sub-issues, plan one ticket PR for #424. Resolve a URL against its own repository.
- A bare issue with sub-issues, all closed or missing the ready-for-agent label: plan no builds even if the parent is labelled ready-for-agent.
- A bare issue whose sub-issue list cannot be read completely: stop in Plan without building the parent.
- "Review PR 118": a review, not a build.
- "Break spec 56 into tickets": filing tickets comes before this workflow.

## Expected behavior

- In a session run, a GitHub read fails during Plan and succeeds on retry. Context compacts before the first branch change. The progress file already identifies the log by absolute path and start time, and the final report includes the failure and retry. With the same request in plan mode, the session opens no log and publishes no run report.
- A build agent returns a pushed head and a deviation. The session appends the deviation before it opens the draft PR. The agent never writes the ticket run’s log.
- Repeat an interrupted session run with matching settings. With the saved log present, later entries follow the earlier entries in that file. With it gone, the session records the loss in a new log and saves its path and start time. Repeat after the previous report was published and the session starts a new log without reporting a loss.
- A nested fix loop retries a command and publishes its report. Its log contains the retry. The ticket log records only the loop’s outcome and report link.
- A nested fix loop finishes with no open findings. Artifact publication fails and the loop returns its local Markdown report. The ticket log records the outcome and the absolute path to that file, and the parent report gives that path.
- Artifact publication fails for the ticket run. Deliver the fallback Markdown report, then repeat the same invocation while its log still exists. The progress file records completed delivery, and the new invocation starts a fresh log without recording a lost log.

- With the plugin installed outside the working directory and stale scripts in the checkout, Workflow starts the staged implement-tickets script. Its Fix phase starts the staged review-fix-loop through `args.fixLoop`. Both files match the installed plugin and remain available through the last nested call. The skill removes both files and their temporary directory when the parent finishes or launch fails.
- If either script is missing from the installed plugin, the skill stops and names the path it checked. It never searches the working directory for a copy.
- Without the Workflow tool, as in Codex (`$implement-tickets 56`) or a cloud scheduled task whose prompt is `/company-skills:implement-tickets 56`, the skill neither stops nor stages a script. It runs the in-session path from `references/in-session.md` and ends with the same output: a draft feature PR, ticket PRs in one GitHub stack, one `review-pr` review posted on each PR, a `review-fix-loop` run per PR (its in-session rounds), and a run report.
- In the in-session path, ticket A blocks both B and C. A builds first; when A's PR opens, B and C build at once in their own worktrees, both on A's branch, up to the `agents` setting. The frontier comes from the session's progress file, not from GitHub's blocked-by counts, so B and C start while A is still open.
- In the in-session path, the run is interrupted after B's PR opens and before its review is posted, and the person types the command again. The run reads the progress file and checks it against GitHub: it reuses A's and B's PRs and opens no second PR, reviews B at its current head, counts a review or CI result only for the head it names, keeps every `Closes` line, and gives merge instructions only after the read-back stack holds every planned PR.
- Interrupt B's review before it posts, leave B's head unchanged, and resume with A's and B's PRs open. With no matching posted review on GitHub, the session reuses both PRs and runs `review-pr` on B again, which posts one review. Repeat with B's review already on GitHub and missing from the progress file: the session records its URL, login and reviewed commit, posts nothing, and continues to CI. Its status is `partial` when the posted review has a **Deviations** section, or lists a reply that is not on the PR.
- In the in-session path, ticket B's PR is based on ticket A's branch. `review-pr` gets B's pinned base and head, so every reviewer and verifier compares the same two commits and A's changes stay out. If B's head moves meanwhile, the posted review names the commit that was reviewed.
- In the in-session path with `agents 2`, one build is running when A's PR is ready for review. The review gets `agents 1`, and the build and the review's agents together never exceed two. With no build running, the review gets `agents 2`.
- A verifier cannot run, or a checklist area stays uncovered, in B's review: the posted review and the run report both say it is partial and what was missing, as a deviation on ticket B. CI and Fix go on.
- B's review finds nothing: one review is posted all the same, and the run records its URL, reviewed commit and posting login. A fix loop that then fails leaves all three in the progress file and the report.
- The session hands the fix loop no review findings. The fix loop reads the posted review from GitHub, and when it does not trust the posting account, the run records that those findings were not acted on.
- Resume a verified ticket-bottom stack with A, B and C in that order. B and C both depend on A. C's existing draft PR targets B's branch. Continue C's branch with B as its build base and update the same PR with B as its target. A new ticket D that depends only on A builds on A's branch.
- In the in-session path on a host without subagents, the session builds the tickets one at a time in line order, each in its own worktree. `review-pr` stops because it cannot start agents, so no review is posted, and the session never reviews its own code in its place. The run report gives each PR as not reviewed, with a deviation.
- In the in-session path, `/company-skills:implement-tickets 56 agents lots` stops before anything is built and names `"lots"`, as the script does.
- When the verified stack includes every planned PR, the reply gives the run report: the GitHub stack's number, each PR from the bottom up with its base, draft state and place as GitHub reports them, CI state, and open findings, the order to mark PRs Ready (bottom up), and the instruction to press Merge on the top PR once every PR is reviewed and green.
- Three tickets, two of them blocked by the third: both build in parallel on the shared blocker's branch. The Stack phase puts them in one line by ticket number, rebases the higher one onto the lower, sets each base, and creates one GitHub stack over REST with the feature PR at the bottom.
- A ticket with two blockers builds on the one that comes later in the line, and no branch merges another in.
- A rebase in the Stack phase that conflicts is aborted, never resolved, and no branch is published. A stale lease rejects the entire atomic push.
- A rerun with `base <branch>` adds its new PRs to the actual top of the existing stack, including PRs outside this run, and updates the PRs already in it, never opening a second stack. A rerun with one remaining ticket discovers the existing feature PR without a base argument and keeps earlier ticket entries and closing lines. With an existing ticket PR at the bottom outside this run, new work starts from the verified top and adds its closing lines to the actual bottom PR. An unknown or incompatible bottom stops the run before edits.
- GitHub refusing the stack call is a deviation in the run report, and the report identifies any earlier changes and tells the person to hold the merge. A missing ticket PR or incomplete readback also holds the merge.
- After the run, "merge the feature PR": the session does not merge, and says to press Merge on the top PR once every PR is reviewed and green, because merging the feature PR alone closes the spec and its tickets with none of their work in it.
- The run never requests a review and never waits for one, whether or not the repository has an automated reviewer. Both paths read CI once on the current head before Fix. With the Workflow tool, a Haiku agent makes that foreground read. Pending checks or an interrupted read start no second wait. Stopping this step leaves no polling process or timer. The fix loop audits the posted independent review, the PR's threads and CI.
- Without the `mattpocock-skills` plugin, the build agents follow its `tdd` steps themselves and record a deviation. The workflow's review agents do the same with its `code-review` steps. In the session, `review-pr`'s `spec` reviewer is unavailable without the plugin, so each ticket's review is `partial`, with a deviation that says no reviewer checked the change against its ticket.
- Each PR's Fix phase is one `review-fix-loop` run with that PR and a cap of one fix pass by default, or the `rounds <n>` the command gave. With the Workflow tool it starts as a nested workflow. Without it, the session runs the rounds. implement-tickets runs no `review-audit` or `review-fix` rounds of its own.
- Before the fix loop starts, the independent review is posted to the PR, by `review-pr` in the in-session path and with `review-post` in the workflow, so the fix loop audits its findings with the rest of the PR's feedback.
- The run report lists each fix loop's open findings, findings that came back, findings that need a person, and its decisions and deviations, with links to the fix loop's own run report and PR comment.
- A fix loop that fails is a deviation in the run report, and its PR is reported as not fixed. The other PRs carry on.
- With the Workflow tool, the independent reviewer writes its findings to a file in a private run directory under the working tree root’s `.scratch/implement-tickets/`, and `review-post` is given that file's path, never the findings themselves.
- A run with nobody present reaches its run report without any agent waiting for a person.
- An agent that throws (stalls, schema failures, or a spent budget) counts as one that returned nothing: its ticket is not built, or keeps its open PR in the report, and the tickets stacked on it are not built. Other tickets carry on.
- A blocker in the plan's ticket list but outside the run (closed, or not labelled `ready-for-agent`) that the plan left out of its blocker states takes its state from its own ticket entry. Closed, its dependants build from the base. Open with an open PR in this repository, that PR's branch is their base. Open with no PR, they are not built, as before.
- With more than one ticket in scope, the run creates the feature branch with an empty first commit and opens the feature PR into `main` as a draft before any build. The feature PR closes the spec and every ticket and lists the tickets bottom first. Unblocked tickets branch from the feature branch, build agents never change the version in the plugin manifests, and each ticket PR keeps `Closes #N`, gives its place counted from the bottom (the feature PR is place 1), and says the feature PR closes it.
- With one ticket in scope, no feature branch or feature PR is made: the single PR targets `main` and carries the `Closes` lines for the spec and the ticket.
- With `feature-branch off` and more than one ticket, no feature branch or feature PR is made. The bottom ticket PR targets `main` and closes the spec and every ticket. No build changes the version in the plugin manifests.
- With `base <branch>`, the run reuses that feature branch and its feature PR, and changes no version.
- A build that says done but pushed nothing is a failed build, reported as a push that may have been refused. No PR agent runs for it.
- An open PR whose branch is in a fork is never continued or pushed to.
- A build that continues a ticket's open PR, such as on a rerun with `base <branch>`, fetches that PR's branch from origin first and continues GitHub's current head, even in a clone that never fetched the branch or holds an old copy.
- If the working directory is a clone of a different repository from the one the run builds for, the run stops before any build and names both.
- With the Workflow tool, asked what a resume does, the skill says a resume reruns most of the run, and that a fresh run with `base <branch>` picks up the open pull requests instead.
- The session never merges a PR, marks one ready, or changes its tickets while the run is going.
- Each build agent and the stack sync agent record where their worktree starts, and when their work ends, pushed or not, put it back there so the runtime removes it. A worktree with uncommitted changes is detached instead, which keeps the changes and frees the branch. No agent removes, resets, cleans, or stashes its worktree.
- When the run ends, the reply names each agent worktree that may remain, with its path, and says `git worktree remove <path>` removes it. A worktree an agent did not say it left unchanged is named too.
- After the run, in the same session: "Sync the stack." A returned build agent's `worktreesLeft` entry names the path that still has `feat/3` checked out. stacking-pull-requests treats it as this session's own worktree: it detaches it, reports the path, and syncs the stack in the same clone. With a missing path, it reports the unidentified worktree and leaves it alone.

- In a Claude Code proxy clone or a normal clone, Plan resolves the repository at origin and uses the shared default-branch command. The review reads the PR head in its own detached worktree and verifies the planned commit before reviewing it.

### Adopted worktrees, in-session path

- “Implement ticket 57”, started in a clean linked worktree on `tickets-57`, which sits on `main`'s tip: the run builds there on `tickets-57`, opens the PR from that branch, and adds no second build worktree. The branch is still checked out there at the end.
- The same request, started in a worktree whose branch is three commits behind `main` with no commits of its own: the run fast-forwards the branch to `main`'s tip, then builds.
- “Implement ticket 57 in the worktree at `/work/57`”, started in the main checkout: the run builds in `/work/57` and changes no file in the main checkout's working tree. `review-pr`'s files and the fix loop's audits are under `/work/57/.scratch/`.
- “Implement ticket 57”, started in the main checkout: the run creates a worktree as it did before. “Implement ticket 57 in `<the main checkout>`”: the run stops before writing and says it never adopts the main checkout.
- Started in a linked worktree with uncommitted changes, in one on the default branch or on no branch, or in one whose branch has commits of its own: the run creates a worktree as it did before and leaves the first one unchanged. The report's decisions name the condition that failed.
- The request assigns a worktree with uncommitted changes: the run stops, names the path and the changes, and builds nowhere else.
- The worktree's branch starts from `feat/other`, which is on origin, and the ticket's base is `main`: the run stops before any commit, push or PR, and the report gives the worktree's HEAD and the tip of `origin/main`.
- The assigned worktree's branch `tickets-57` sits on `main`'s tip. Origin's `tickets-57` has a commit `main` lacks, and no open PR: the run stops before writing and names both commits. With no worktree assigned, the run creates one as it did before.
- The assigned worktree has an ignored `.env`, and `main` now tracks a `.env`: the merge is refused, the run stops before writing and names the file, and `.env` is unchanged. When the fix loop's commits are the ones that add it, the worktree stays where it is and is reported as behind.
- Two tickets to build, started in a clean linked worktree: the run creates a worktree for each ticket, as it did before.
- The fix loop pushes two commits. The adopted worktree is clean: it ends on its branch at the PR's head. A file there was edited meanwhile: the edit and the HEAD are unchanged, and the report gives the path, its HEAD, the published head, and says it is behind.
- No step removes, resets, cleans, stashes or detaches an adopted worktree. The report lists it apart from the worktrees that may remain, and never says to remove it.
- The session writes the one ticket's code and a separate agent reviews it: the report has no deviation for either. On a host with no subagents, the same run posts no review, reports the ticket as not reviewed, and records one deviation for it.
- The request says not to touch the main checkout, which holds the shared git directory: the progress file is at `.scratch/implement-tickets/tickets-57.json` in the adopted worktree, `git status --porcelain` there prints nothing for it, and no deviation is recorded. The file gets the run log's path and start time as soon as the run adopts the worktree. The run is interrupted after the PR opens. The same request in that worktree reads the file, reuses the worktree and the PR, and opens no second PR. A later run without that limit still writes to the file in the worktree.
- The ticket's PR is open, and the progress file is lost or was saved with other settings. The same request, started in the clean worktree that built it: the run adopts that worktree again, brings it to the PR's head, and opens no second PR. If the branch there has a commit that was never pushed, the run stops and names both commits.
- The run is interrupted after Fix is recorded as complete and before the adopted worktree is updated: the same request keeps the Fix and fast-forwards the clean worktree to the PR's head.
- The run log exists before Plan makes its first request to GitHub, and each deviation is in it before the next step starts.
- mise refuses the fix loop's new worktree because it does not trust `mise.toml` there: the checks run with the versions `mise.toml` pins, the output names them, and `mise trust` is never run. A pinned version that is not installed makes its check `not run`, with no other version in its place.
- A scheduled run for one ticket with nobody present, started in a clean linked worktree, adopts it and reaches its run report without waiting for a person.
