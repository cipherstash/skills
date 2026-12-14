<!-- Generated from templates/skills/implement-tickets/references/in-session.md in cipherstash/skills by scripts/build_guides.py. Edit the template, then run python3 scripts/build_guides.py. -->

# Running implement-tickets in this session

Read this before the first step. This session coordinates the run. It builds one GitHub stack of draft PRs, each reviewed independently and worked through with `review-fix-loop`, and a run report.

[agent-briefs.md](agent-briefs.md) holds what each step does. `scripts/ticket_line.py` in this skill's directory works out the line, the bases and the merge instruction from the progress file. Use its answer, and never work one out by hand.

The tickets are a task graph. A frontier of ready tickets builds at once, and agents get pointers, not pasted summaries. Builds can run without Matt Pocock's skills plugin. Each review needs it for `review-pr`'s `spec` reviewer: without it, no reviewer checks the change against its ticket, and the review is `partial`.

## Contents

- [Settings](#settings)
- [The progress file](#the-progress-file)
- [Steps](#steps)
  - [The agent budget](#the-agent-budget)
- [Agents](#agents)
- [Resuming](#resuming)

## Settings

Take the settings from the request or the typed command:

| Setting | Meaning | Default |
| --- | --- | --- |
| an issue number or URL, or “spec 56” | `spec`, the target issue. A URL gives its own repository. A bare number means the repository at the clone's `origin` | none |
| `tickets 12,13` | build these tickets, whatever their labels | the target's open `ready-for-agent` sub-issues, or the target itself when it has no sub-issues |
| `worktree <ticket> <path>` | build this ticket on the branch already checked out in that linked worktree. Repeat for other tickets | create a worktree for each unassigned ticket |
| `plan` | give the plan and stop | off |
| `base <branch>` | reuse this feature branch and its feature PR | none |
| `feature-branch off` | no feature PR: the bottom ticket PR carries every `Closes` line | a feature PR for a spec with more than one ticket |
| `feature-branch first` | merge tickets onto the feature branch first, then merge its separate PR into the default branch. Save `settings.featureBranch` as `"first"` | reuse the verified existing shape, otherwise use the default above |
| `rounds <n>` | the round cap of each PR's fix loop | 1 |
| `agents <n>` | how many agents run at once, over the whole run | 4 |

Settings are in any order, and keywords in any case. Issue numbers, `rounds` and `agents` are whole numbers of at least 1. Check them before anything else. Stop, and name the value, when:

- there is no spec and no ticket: the run needs an issue number or URL;
- a number is not a whole number of at least 1, such as `agents lots`. Never correct it;
- `feature-branch` has a value other than `off` or `first`, or both modes are requested;
- a keyword has no value, as when another keyword follows it;
- a word is none of these settings;
- the request gives both `base <branch>` and `feature-branch off`. Name both.

For `plan`, go straight to Plan, give the plan and stop without opening a log or publishing a run report. For every other valid request, load `company-skills:run-report` now. Before Plan, read the progress file and choose the log:

- For unfinished work with matching settings, use the saved absolute path and start time to identify the existing log and append to it, including after context compaction. If the log is missing or cannot be identified, open a new one with run-report step 1 and record the loss as its first deviation.
- For a fresh run or one whose previous report was published or delivered as a fallback Markdown file, open a new log with step 1. Completed delivery needs no loss entry.

Immediately save the current log’s absolute path and start time in the progress file and mark report delivery as pending.

## The progress file

The progress file is saved state for resuming from any worktree. Use `git rev-parse --path-format=absolute --git-common-dir` for the shared git directory. Pass the resulting absolute progress file path to every agent. Store a spec run at `<git common dir>/implement-tickets/spec-<number>.json`. For a tickets-only run, sort the unique ticket numbers numerically and join them with hyphens. For example, `tickets 13,12` uses `tickets-12-13.json` and `tickets 12,14` uses `tickets-12-14.json` in the same directory. Write the file after every step that changes GitHub or a branch. It holds:

- the absolute log path, start time and the report’s delivery status (pending, published, or delivered as a fallback file);
- the repository, spec number, sorted explicit ticket list and effective command settings, including the base and layout options;
- `settings`, `plan`, `layout`, `feature`, `tickets` and `stack`, the keys `ticket_line.py` reads. Its header gives their shape;
- for each ticket, under `tickets`: its `branch`, `pr`, `base` and `status` (`building`, `open` or `not built`); the head each step saw (`built`, `reviewed`, `posted`, `ciRead`, `fixed`, and `verified` after a Stack push); the review's URL, posting login, status, areas not covered in full and run report link; the build's acceptance criteria that are still open; whether Fix started, and the fix loop's result;
- `worktreesLeft`: each agent worktree that may remain, with its path;
- the ledger: every decision and deviation, with its ticket and step.

The file is a working record for this session and for a resume. It never outranks GitHub: before acting on an entry, read the branch or PR it names.

Follow run-report step 2 throughout the run. Append each deviation when it happens, including during read-only steps. Agents return their deviations to this session. Only this session writes the log, and it appends each agent’s deviations as soon as the agent returns, before acting on its result.

The file sits in the shared git directory, not under `.scratch/`, so a resume from another worktree finds it.

## Steps

Run the script as `python3 <this skill's directory>/scripts/ticket_line.py <command> <progress file>`. On exit 1, stop the run and give its reason. On exit 2, fix the progress file from the step's result and run it again. Save every `decision` it prints in the ledger.

1. **Plan.** Run the [Plan brief](agent-briefs.md#plan) and save its return as `plan`. A request for the plan alone writes the same keys to a new file under `.scratch/implement-tickets/<run>/` instead, with `*` in that directory's `.gitignore`, and removes the directory at the end. It never touches the progress file, which an interrupted run may need. Then run `ticket_line.py layout` and save its output as `layout`. It skips closed and unlabelled tickets, orders the line (blockers first, then ticket number), and refuses a dependency cycle, a clone of another repository, and an existing stack that is unverified or does not match the request. Stop before `layout` when Plan could not read the target's sub-issues completely. For a target that is its own ticket, the progress file keeps the target's number in its name.
   Before the first build, preflight **all** assigned worktrees, including later frontiers. Resolve paths relative to the request's checkout and persist absolute paths. Save `adoptedWorktrees` separately from `worktreesLeft`, as a list of `{ticket, path, branch, expected}`. Take the branch from the assigned checkout. An existing ticket PR requires its own head branch and fetched commit. Otherwise check the starting commit against the planned base on origin. For a feature or blocker branch still to be built, pin its nearest available planned ancestor now and fast-forward to the actual base when the ticket becomes ready. Refuse a default, feature, blocker or unrelated published branch as the ticket branch. A repeated ticket or path is an error, even if the two assignments agree.

   Run `python3 "<skill dir>/scripts/adopted_worktrees.py" check "<progress file>"` from the target clone. It checks each path against Git's registered linked worktrees, rejects the main checkout and checks every assigned branch, tip and working tree before any build starts. A failed check stops all builds and names the path. Save the canonical paths it returns. For a plan-only run use the temporary plan file. With `plan`, report the line, the layout, each skipped ticket and the checks, and stop. With an empty `line`, build nothing and report why each ticket was skipped.

2. **Feature PR.** When `featurePr` is true, run the [Feature PR brief](agent-briefs.md#feature-pr) before any build, and save `feature`. If it returns no PR, build nothing and report the phase that failed.
3. **Build the frontier.** Run `ticket_line.py frontier`. Never use GitHub's blocked-by counts, which drop only when a blocker closes. Start a build for each `ready` ticket, on the `base` it gives, with the [Build brief](agent-briefs.md#build), up to `agents` at once. Save its status as `building`. Record each `notBuilt` ticket with its reason. For an assigned build, save the returned pushed head as its new `expected` after readback. When a build returns `done` with a pushed `headSha`, run the [Pull request brief](agent-briefs.md#pull-request) on the same base, save the ticket as `open` with the acceptance criteria it has not met, and run `frontier` again. A build that is blocked, failed, or pushed nothing gets no PR. Save it as `not built`, and `frontier` then rules out the tickets that need it.
4. **Review, check CI, fix.** For each PR, once it opens:
   1. **Review and post.** Read the PR's `base.sha` and `head.sha` over REST. Then run `company-skills:review-pr` in this session on the PR's URL with `base <base.sha> head <head.sha> agents <slots>`, where `<slots>` comes from [The agent budget](#the-agent-budget). This session coordinates the review itself, because a subagent may have no way to start the reviewers. `review-pr` picks the reviewers, verifies their findings, sends a checklist area they missed to another reviewer, and posts one review, even with no findings. Add no reviewer, brief, finding or posting step of your own, and post nothing when it stops. When it returns:
      - Save the result in the progress file before anything else: the reviewed commit, the review's URL, the posting login, the status, each area not covered in full, and the link to its run report or its fallback file. A later step that fails never removes it.
      - Log the outcome with that link in the ticket run's log. `review-pr` keeps its own entries in its own log.
      - The status is `complete` or `partial`, as `review-pr` gives it, or `not reviewed` when it stopped before any review was completed. For the last two, record a deviation on this ticket that names what was missing, such as no agent to verify the findings independently.
      - Go on to CI and Fix, whatever the status.
   2. Read CI once on the current head with foreground requests. Record the head and check results and proceed to Fix even if CI is pending. Start no polling process or timer. Request no review.
   3. Before every call, mark Fix as started and clear its previous stop reason and `fixed` head. Run `company-skills:review-fix-loop` on the PR's URL, with `rounds` set to the run's round cap and `agents` to the number from [The agent budget](#the-agent-budget). It runs its rounds in this session and starts a fresh fixer for each, which gets only the audited findings the loop trusts. Hand it no review findings: it reads the posted review from GitHub and applies its own trust rules. Run one fix loop at a time: the loops share the clone's refs. Each loop keeps its own run-report log. Record its outcome in the ticket run’s log with the published report link or the absolute path to the fallback Markdown file it returned. Include that link or path with the outcome in the parent report. Keep the loop’s individual entries in its own log. When the loop returns, save its stop reason, the head it finished on as `fixed`, the commits it audited and pushed, `complete` or `partial` with why, its feedback, CI and review outcomes apart, and the ids of its findings still open, needing a person, below the severity or outside the scope, or from untrusted sources. When the review's posting account is not one the loop trusts, record a deviation: the loop did not act on that review's findings.

   Reviews and CI reads for one PR can run while other tickets build. Start the fix loops after every build and review has returned: this session runs each fix loop itself, and must stay free to start builds as the frontier opens.
5. **Stack.** Wait until every ticket's fix loop has returned or failed and every ticket without a PR has a recorded outcome. Run `ticket_line.py entries`.
   - When `complete` is false, skip Stack and record the deviation: “A planned ticket has no pull request. The Stack phase cannot publish the complete line.”
   - With one entry, skip the rebase and publication. Bring its assigned checkout forward as step 2 of the Stack brief says. Still do step 7 of the [Stack brief](agent-briefs.md#stack), and save its `bottomClosuresVerified` and any `separateFeature` under `stack`.
   - Otherwise run the [Stack brief](agent-briefs.md#stack) on `entries`: one atomic leased push, the bases, then one GitHub stack, read back. Save the old and prepared tips before the push. Check each published tip against GitHub, and save the brief's return as `stack`.
6. **Verify the changed heads.** A rebase after Fix leaves a commit that nobody has checked. Run `ticket_line.py changed`. For each PR it lists:
   1. Run `git range-diff <fork>..<oldSha> <ontoSha>..<headSha>` with the rebase's saved commits, to see whether the rebase changed the PR's own patch. When a commit is missing, as after a resume, record that the patch could not be compared and treat it as changed.
   2. Run `company-skills:review-audit` on the PR's URL against the new head, read-only, with an agent limit of `agents` minus one, since this session leads it. Keep the findings it reports open. If it cannot run, leave `verified` unset, record the deviation and report the PR as not verified.
   3. Read CI on the new head. All the PRs share one wait of at most 15 minutes. Wait only with a tool the host stops when this session is interrupted. Without one, read CI once. Report any check still running as pending.
   4. Compare the current PR head from `gh api repos/<owner>/<repo>/pulls/<number> --hostname <host> --jq .head.sha` with the published `headSha` that the audit and CI covered. If the PR moved or either result covers a different head, leave `verified` unset and report the discrepancy.
      Save the matching head as the ticket's `verified`, or under `stack.verified` for a PR that belongs to no ticket of the run. Record the head, the commit the review covered, whether the patch changed, the open findings, and CI.

   Make no fix here: a fix would move the head again. A changed patch has no independent review, so say that and never call the PR clean.
7. **Report.** After verifying the final heads, clear `stack.bottomClosuresVerified` and reconcile each ticket’s issue lines and those on the PR into the default branch with the final acceptance evidence, including when Stack was skipped. Preserve unrelated entries. Read the final issue lines back from GitHub before saving `stack.bottomClosuresVerified: true`. Leave it false after any failed or unverified update. Record unmet or unexercised criteria and failed updates. Run `ticket_line.py merge`, and give the merge instruction it allows. Finish run-report steps 2 through 6 from the current log. During reconciliation, check it against the progress ledger and per-ticket results, and account for any missing entries. Record publication in the progress file when the report is published. If publication fails, give the person the fallback Markdown file’s absolute path and record delivery as complete once the path is handed over. Then give the person what SKILL.md's [The result](../SKILL.md#the-result) lists. Leave the progress file in place and name its path. In the run report, give each ticket's review: its status, the reviewed commit, the review's URL and posting login, each area not covered in full, and what was missing. Say plainly that a ticket was not reviewed or only partly reviewed. Name each directory under `.scratch/implement-tickets/` that the run leaves.

Give each ticket one status, from the first row that fits:

| Status | When |
| --- | --- |
| `not built` | It has no PR. Give the reason. |
| `not fixed` | Its fix loop did not start or did not return. |
| `stopped: <reason>` | The loop stopped for anything but `nothing open`. |
| `open findings` | The loop or the last step left a finding open, or the patch changed after the review. |
| `not verified` | The stack changed the head and the last step could not audit it. |
| `partial: <reason>` | The fix loop ended `partial` for another reason. |
| `ci <state>` | CI failed, is pending or could not be read on the PR's head now. |
| `not reviewed` or `partly reviewed` | Nothing is open, but the review did not run or was `partial`. Give what was missing. |
| `clean` | None of the above. |

### The agent budget

`agents` caps every agent active at once, over every phase of the run. The agents that a review or a fix loop starts count too. This session holds no slot while it coordinates.

- A Plan, Feature PR, Pull request or Stack agent takes one slot, as a build does. This session can run those steps itself instead.
- `<slots>` is `agents` less the agents that are running when the review starts, at least 1. With no free slot, the review waits for one.
- Hold those slots until `review-pr` returns. Its scope agent, reviewers, verifiers and cross-check delegates all run in them, so start no other agent there. A build that becomes ready meanwhile waits unless another slot is free.
- Run one review at a time. Start a ready build before a waiting review, since other tickets can be waiting for that build.
- With `agents 2` and one build running, the review gets `agents 1`, and its reviewers and verifiers run one after another. Each is still a separate agent, so the review stays independent.
- A fix loop starts once every build and review has returned, so it gets the whole `agents` number. It runs alone until it returns.
- The audits of the last check run one at a time, after Stack returns, each within `agents` minus one: this session does an agent's work while it leads an audit.
- When an agent that a step must have cannot run, record a deviation that names the phase and the PR, or the ticket when it has no PR. Report the run as partial. Never do that agent's independent work in this session in its place.
- A built-in review skill or command can start agents of its own, which no cap reaches. `review-pr` reports them. Copy that into this ticket's results.

## Agents

Start each agent with the brief for its step, as [agent-briefs.md](agent-briefs.md) says. When the host lets you choose the model, use the strongest for builds, reviews and Stack, a mid-size one for Plan, Feature PR and Pull request, and the smallest for status reads. When the tickets need exploring first, one exploration agent may write notes to a new run directory under `.scratch/implement-tickets/` at the root of this working tree, with `*` in that run directory’s `.gitignore`, and the build agents read them by path.

- **With subagents that run in the background**, start each build in the background in its own git worktree, so builds run at once.
- **With subagents that run one at a time**, run the frontier in line order, and give each review `agents 1`.
- **Without subagents**, this session runs each step itself, one ticket at a time in line order, each build in its own `git worktree add` worktree, never in the person's checkout. No independent review is then possible. `review-pr` stops before it reviews or posts, and this session never reviews its own code in its place. Record each ticket as `not reviewed`, with a deviation that this host cannot start agents, and go on to CI and Fix.

For an assigned ticket, dispatch the builder into the assigned path with automatic worktree isolation disabled. In every host mode create a build checkout only for an unassigned ticket. Record each session-created worktree an agent may leave in `worktreesLeft`, with its path. Count one as left unless the agent returned `worktreeLeft: false`.

The run starts no background process of its own. When it is interrupted, nothing keeps polling, and the progress file holds what was done.

## Resuming

A run that stops partway, from an interruption, a context limit, or a session that ended, continues when the person repeats the request or command. Reuse the ledger only when the saved settings match the requested run, including its repository, spec and explicit tickets. With missing or different settings, start a fresh ledger and use Plan to rediscover existing PRs and branches on GitHub. An unfinished run keeps its saved ticket-to-path assignments when the request omits them. An explicit conflicting assignment stops the resume and names both paths. Recheck the saved branch and expected head before dispatch. Never infer ownership from the current directory or discard the mapping when clearing a ticket's build status. After an interrupted publication, compare the complete set of old and prepared tips with GitHub. If all match the prepared tips, retry restoration from the saved pre-rebase heads; if all match the old tips, rerun preflight. Mixed or unrelated heads stop the run. For a matching run, check each entry against GitHub before using it. If the saved layout has `closes` instead of `issueNumbers`, rerun Plan and `ticket_line.py layout` before any write. Replace the old layout, clear `stack.bottomClosuresVerified`, and retain the ticket results and log. A saved closing line is never acceptance evidence.

- A ticket whose branch or PR exists on GitHub is continued, never rebuilt or opened again. The Plan step finds its open PR, and the Build and Pull request steps reuse it. A ticket saved as `building` with no agent running for it goes back on the frontier, and so does one saved as `not built`: remove its entry.
- Before Fix starts, reuse each review, post and CI result only on its recorded head.
  Compare the current PR head from `gh api repos/<owner>/<repo>/pulls/<number> --hostname <host> --jq .head.sha` with the head recorded for that step. Repeat a missing or stale step on the current head.
- Before repeating a review, check GitHub for this run's posted review of the current head first, with the calls and the script in step 9.1 of `review-pr`. If it is there, save its URL, login and reviewed commit, and continue to CI. When the progress file has no status for it, the status is `partial` when the review has a **Deviations** section or the script's `unposted_replies` is not empty, with the reasons from both, and `complete` otherwise. If no such review is there, run `review-pr` on the current head. A saved result with no posted review is no review.
- Once Fix has started, keep Review, Post and the CI read complete. Keep their original SHAs so the report shows which commits they cover. Apply the first matching row below. Use a Stack checkpoint only when its pre-rebase head equals this Fix run's `fixed` head. If interrupted between the atomic push and its readback, compare the saved old and prepared tips with GitHub before recording the published heads. Clear that ticket's Stack checkpoint before restarting Fix on an external push.

| State on resume | Action |
| --- | --- |
| Fix has no stop reason | Resume Fix |
| Current head equals `fixed` | Keep the completed Fix |
| Current head equals the verified head published by this run's Stack | Keep the completed Fix and report the rebase |
| Any other head | Run Fix on the current head |

- The Feature PR and Stack steps already preserve existing tickets, closing lines and stack membership, so they run again as written. When Stack runs again, carry over `stack.verified` and each earlier `rebased` entry whose `headSha` is still its branch's head. Verify the changed heads again for each PR `ticket_line.py changed` still lists.

With `base <branch>`, a fresh run reuses that branch's feature PR and continues each ticket's open PR on it.
