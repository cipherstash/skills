# Restructure or re-sign a stack

## Re-sign a branch in a stack

Record every starting tip as [step 2](../SKILL.md#2-check-before-every-rebase-or-push) says. Start at the lowest branch needing new signatures. Apply using-github's signature checks and authoring-pull-requests' ownership rule before rewriting. If `commit.gpgsign` is disabled, stop before the rebase.

For the lowest branch, find its original fork from the recorded branch below. Re-sign its own commits with `git rebase --force-rebase --gpg-sign --onto <fork> <fork>`. Move branches above it onto their new parents in order, using each branch's fork from the original recorded tip below. Follow [Push rebased branches](rest.md#push-rebased-branches) after checking the signatures and comparing the branch diffs.

## Reorder, rename, or remove a branch

Read the complete stack first. An unstack request can leave merged or queued pull requests behind. Check state and membership before any writes. Prepare the new line in Git and verify the replayed commits and each pull request's intended base. A rename needs a replacement pull request when GitHub will not change its head branch. On a conflict, abort the run's rebase and stop before modifying GitHub.

After the new line is prepared, use [Unstack](rest.md#unstack) and read back what remains. If any pull request that needs to move remains in the old stack, stop and report it. Publish the prepared branches with their original leases, then [Create a stack](rest.md#create-a-stack) from the selected pull requests. Verify the new membership before reporting it. Branches and pull requests removed from a stack stay on GitHub unless the person asks to remove them.
