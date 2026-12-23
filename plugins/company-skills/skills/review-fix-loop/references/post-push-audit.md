# Audit the pushed head while checks run

Read this for steps 6 and 7 of [Running the rounds in this session](../SKILL.md#running-the-rounds-in-this-session).

As soon as publication confirms the remote SHA, start the read-only part of step 1 against that SHA while GitHub runs CI. Use the ordinary full review-audit with its trust checks, prior finding ids and report. Record the merge base used to assess which findings are in scope and the merge base of the PR base and default branch used for workflow trust. Count its workers against the shared agent budget. When slots are occupied, queue the work under that budget. The audit can run in the foreground while the remote checks progress.

Treat the audit as provisional. It consumes no fix round and authorizes no resolution. Keep the push-time deadline for CI and the due review. Cancel outstanding work when the run stops. Without a cancellable wait, do the read-only work and take one foreground status snapshot at reconciliation. Report pending work without polling.

Before handing threads to the resolver or deciding completion, check the current PR head, both merge bases and feedback, including replies. If the head changed, discard the provisional audit and its check results, retire its checkout under [the worktree handoff](worktree-handoff.md) once its readers finish, and audit the current head. If the scope merge base changed, reassess scope against the new diff, including findings previously classed as pre-existing. If the workflow-trust base changed, re-evaluate reviewer trust, the due review and applicable checks against that base and reassess the audit under the refreshed policy. Audit new feedback using the existing finding ids. After any reassessment or audit, recheck the head, both merge bases and feedback for changes.

With a cancellable wait, refresh the review attestation and applicable checks during reconciliation, within the original deadline. Without one, use the attestation and checks from the single foreground snapshot throughout reconciliation, even when that snapshot reveals a new review to audit. If the snapshot is stale or insufficient to verify completion, or the audit or freshness checks are incomplete, leave affected threads open and report partial.

Use step 2's filtered handoff and the resolver's final head and reply checks. A fix this run pushed needs all applicable CI passing on that commit. Failed, cancelled or pending checks leave it unverified. Apply the ordinary stop rules to the refreshed state, including at the round cap.
