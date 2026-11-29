# CipherStash company skills

The language shared by the company skills, especially the Vanta remediation and triage workstreams and the run reports that unattended runs publish.

## CipherStash services

**CipherStash service**:
A service that CipherStash builds and runs for customers, such as CTS or ZeroKMS. A Lambda function that supports a CipherStash service is not a CipherStash service.
_Avoid_: Service (alone, when an AWS service could be meant)

**CipherStash Token Service (CTS)**:
The CipherStash service that authenticates clients and issues the service tokens that other CipherStash services accept.

**Service token issued by CTS**:
The bearer token a client sends with each request to a CipherStash service, such as ZeroKMS. It lists the permissions that CTS granted to the client.
_Avoid_: CipherStash Service Token, CST, CTS token (each is too close to "CTS")

**Token exchange**:
The step where a client gives CTS an access key or a token from another identity provider, and CTS returns a service token.

**Feature permission**:
A permission that CTS adds to a service token at token exchange. It lets the client use one feature, such as the MCP interface. The service that offers the feature checks for it in the token.
_Avoid_: Feature flag, allow list

**Control plane endpoint**:
The part of a CipherStash service's API that creates, reads, updates, or deletes the service's resources, such as workspaces or keysets. Each service has its own. If the control plane is ever split from the rest of the API, the split stays inside that service.
_Avoid_: Control plane service (no separate service exists or is planned)

## Pull requests

**Stack**:
Two or more pull requests that GitHub links as one stack, created with GitHub's gh-stack extension. GitHub shows a stack map on each one, merges a pull request together with every one below it, and rebases the rest after a merge. The stacking-pull-requests skill builds stacks.
_Avoid_: Chain (for a stack)

**Chain**:
Two or more pull requests where each one's base branch is the branch of the one below, without a GitHub stack. GitHub treats each pull request in a chain on its own. The implement-tickets workflow builds chains.
_Avoid_: Stack, stacked PRs (for a chain)

## Vanta tracking issues

**Tracking issue**:
A Linear issue in the AppSec project that stands for one group of Vanta findings: one package in one repo, or one OS package across the images built from one repo.
_Avoid_: Ticket, Vanta issue (ambiguous with the finding itself)

**Remediate issue**:
A tracking issue for a vulnerable dependency that has a fix version, titled `[Vanta] Remediate {package} to {versions} ({repo})`.
_Avoid_: Vuln issue, Dependabot issue

**AWS configuration issue**:
A Linear issue for a failing Vanta infrastructure test, such as database monitoring, titled `[Vanta] Remediate "{test name}"`. It is not a Remediate issue, even though its title starts the same way.
_Avoid_: Remediate issue

**Assess issue**:
A tracking issue for OS-package findings in container images, which needs a judgement on whether a fix exists and applies.
_Avoid_: Container issue

**Track-upstream issue**:
A tracking issue for a vulnerability with no fix available yet, waiting on the upstream project.

**Remediate queue**:
The Todo Remediate issues in the AppSec project that a scheduled remediation run works through, ordered by priority and then due date. A run asked to include assessments adds Todo Assess issues to it, in the same order.
_Avoid_: Backlog, Todo list

## Triage actions

**Refresh**:
Rewriting a tracking issue's generated section because the set of advisories Vanta reports for it has changed, or because a new image is affected. An image dropping out of Vanta's report is not a refresh.
_Avoid_: Update, sync

**Retarget**:
Changing a Remediate issue's fix version because Vanta raised it.

**Realign**:
Making a tracking issue's priority or due date stricter because it is less urgent than Vanta's severity or SLA. A realign never relaxes a value.
_Avoid_: Reprioritise, sync

**Resolve**:
Closing a tracking issue because Vanta no longer reports any of its findings.
_Avoid_: Close (too general)

**Reopen**:
Moving a recently resolved or Done tracking issue back to Todo because Vanta reports its findings again, instead of filing a new issue. A cancelled tracking issue is never reopened: cancelling is a human decision to accept the risk.
_Avoid_: Refile, recreate

## Fix loop

**Fix loop**:
A workflow that takes the review feedback already on a pull request through audit and fix, then waits for the automated review of each new commit, round after round. It starts no review of its own. It never approves or merges a pull request, and never changes whether it is a draft (ADR 0014).
_Avoid_: Review loop, autofix

**Round**:
One pass of a fix loop: audit the feedback on the pull request's head, fix what is confirmed, push the fixes, ask the repository's automated reviewer to review the new commit, then wait for that review and for CI. A fix loop runs at most three rounds unless the request names another number.
_Avoid_: Iteration, pass, cycle

**Trusted feedback**:
Review feedback that a fix loop acts on: comments from members of the team that `AGENTS.md` or `CLAUDE.md` at the base commit names as trusted to direct an agent, comments from the repository's automated reviewers, and failing CI. With no team named, only the automated reviewers and CI are trusted. A fix loop lists all other feedback in its report and does not act on it.
_Avoid_: Authorised comments, valid feedback

**Pre-existing finding**:
A finding about code the pull request did not change. A fix loop reports it and never fixes it, whatever its severity.
_Avoid_: Legacy issue, out-of-scope finding

## Run reports

**Deviation**:
Any point where an unattended run did not do what its prompt or a skill said, as written.
_Avoid_: Issue, problem (as a defined term), error

**Misstatement**:
A claim in a run's output that the run's own deviation log contradicts.

**Run date**:
The calendar date a run started, in the timezone its prompt names, or labelled as UTC when the prompt names none.

## Language skills

**Language skills**:
The set CipherStash ships for one programming language: a `<lang>-practices` skill, a `<lang>-review` skill, and the language's check suite. Say "the Python skills" or "the TypeScript skills".
_Avoid_: Pair, language pair, skill pair

**Check suite**:
The canonical set of checks that CI runs as a hard gate on every pull request, in every repository in one programming language. Each language has its own, such as the Go check suite. Every language's skills define one.
_Avoid_: Toolchain, the language's checks

**Untrusted input**:
Bytes that come from outside the process, such as a request body, a file, or a message. A function that parses or decodes untrusted input must have a fuzz target or a property test, whichever the language's check suite names, unless that suite says why neither fits. Go's is a Fuzz target.
_Avoid_: User input, external data

**In place**:
A check is in place when it is a GitHub Actions step that runs on `pull_request`, blocks when it fails, covers every module except fixtures with planted defects, and pins its version. Nothing may ignore its exit status: no `continue-on-error`, even when a later step enforces its result; no `|| true`; and no other way, such as a shell without `-e` or a pipe without `pipefail`. A path-filtered trigger counts only alongside a changes job that fails closed. A version is pinned when it is exact, or fixed by a committed lockfile that CI installs frozen or locked. The language runtime floats.
_Avoid_: Enabled, configured, present

**Execution surface**:
The files and flags through which a change runs its own code when a tool builds, lints, or tests it, such as Python's `conftest.py`, Rust's `build.rs`, or Go's `-toolexec`. Each language's skills list theirs. When a change touches its execution surface, an agent runs no tool that would run the change's code until the user says yes.
_Avoid_: Attack surface, hooks

**Grill**:
A session of questions that takes open decisions to the person, one question at a time, each with a recommended answer. The grill asks nothing that CONTRIBUTING.md or an architecture decision record (ADR) already settles. It drafts only GLOSSARY entries, ADRs, and any CONTRIBUTING.md change it settles, and writes no code. The grill ends when the person confirms shared understanding. A "yes" in a grill is not a go-ahead to build: building waits for tickets labelled `ready-for-agent`.
_Avoid_: Interview, design review

**Shared decision**:
An open decision that every language must answer, such as how a check suite pins versions. ADR 0001 settled that one. A shared decision is settled once, in its own ticket or in one grill for every language, before any language's grill starts. A language's grill never decides it again.
_Avoid_: Common decision, cross-language decision

**Language-only decision**:
An open decision that only one language must answer, such as which tools its check suite uses. That language's grill settles it.
_Avoid_: Local decision, language decision

**Shared ticket**:
A ticket for work that every language shares: one shared decision, or a change to shared text. A shared-text ticket is one kind of shared ticket.

**Shared-text ticket**:
A ticket that changes shared text, such as CONTRIBUTING.md, GLOSSARY.md, the ADRs, or the process skill. A language's own PRs never change shared text, so a gap found in shared text during design or build gets a shared-text ticket. A language's grill writes its drafts in the body of one shared-text ticket. The files change when that ticket is built. That ticket blocks the first ticket in the language's ticket breakdown.
_Avoid_: Docs ticket
