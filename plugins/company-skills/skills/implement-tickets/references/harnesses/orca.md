# Orca worktree handoff

Use the version-matched guide from `orca skills get orca-cli` for workspace selectors and launch options. Apply [the coordinator’s adoption checks](../in-session.md#adopting-a-worktree) before dispatch.

When Orca launches the coordinator, use its trusted launch context only when it explicitly links the requested GitHub issue to the current checkout. A workspace name or branch that resembles the issue number is insufficient.

For a fresh Build, run `orca worktree create --name <workspace> --branch <ticket-branch> --base-branch <pinned-base-commit> --json` in the target repository. Choose `--no-parent` for an independent workspace or `--parent-worktree <selector>` for a requested parent. Parentage controls Orca lineage independently of the Git base. For an existing assigned workspace, use its ID and checkout directly.

Save the create response’s workspace ID, path, branch and head in the [hosted Build record](../hosted-build.md) before verifying the actual checkout. Orca can suffix a taken branch name. Report a mismatch before launching a worker and leave the workspace intact.

Use the coordinator’s [run scratch directory](../in-session.md#run-scratch). Before writing the brief, check that the skill-level ignore file contains `*`. Write the brief and verified assignment as literal text to `build-<ticket>.md` in that directory. Keep the file for resume while dispatch or collection is incomplete. Remove it after recording the terminal Build result. With its path in `brief_file`, the verified ID in `workspace_id` and the selected agent in `agent`, launch the worker:

```sh
build_prompt=$(cat "$brief_file")
orca agent launch --worktree "id:$workspace_id" --agent "$agent" --prompt "$build_prompt" --json
```

Save the launch response’s `result.operationId` and worker handle. A structured chat returns `result.outcome.sessionId`. For a terminal launch, use the returned handle to match the agent in `orca agent list --json` and save its Orca session ID. If a launch receipt was lost and Orca supplied an operation ID, replay the same launch with `--retry-launch <operationId>`. On an uncertain match, stop before relaunching.

Read the original worker with `orca agent read orca_session_id:<id> --json`. While its turn is working, retain the slot and check again in the foreground. On resume, read that same session. For an unknown or conflicting state, check `orca agent show` and preserve the assignment if completion remains uncertain. When done, collect the Build result from the worker’s final reply, including status, branch and published headSha for a successful build. Follow the coordinator’s result checks before opening the PR.
