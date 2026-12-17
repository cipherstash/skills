# Audit the pushed head while checks run

As soon as publication confirms the remote SHA, start the read-only part of step 1 against that SHA while GitHub runs CI. Use the ordinary full review-audit with its trust checks, prior finding ids and report, even when incremental verification is unavailable. Count its workers against the shared agent budget. When slots are occupied, queue the work under that budget. The audit can run in the foreground while the remote checks progress.

Treat the audit as provisional. It consumes no fix round and authorizes no resolution. Keep the push-time deadline for CI and the due review. Cancel outstanding work when the run stops. Without a cancellable wait, do the read-only work and take one foreground status snapshot at reconciliation. Report pending work without polling.

Before handing threads to the resolver or deciding completion, reread the PR head, feedback (including replies), review attestation and applicable checks. If the head changed, discard the provisional report and old check results and audit the current head. If feedback changed on the same head, audit it with the existing finding ids, then refresh again. Keep the original deadline. If the audit or refresh is incomplete, leave affected threads open and report partial.

Use step 2's filtered handoff and the resolver's final head and reply checks. A fix this run pushed needs all applicable CI passing on that commit. Failed, cancelled or pending checks leave it unverified. Apply the ordinary stop rules to the refreshed state, including at the round cap.
